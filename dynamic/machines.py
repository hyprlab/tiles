"""The machines whose containers are shown, and asking each what it has.

The machine Tiles is on is asked through the Docker socket it already has. Every
other one runs the connector (connector.py), which is asked over the network with
the token that machine was given, over HTTPS with the certificate that token
makes (tls.py).
"""

import base64
import re
import secrets
from urllib.parse import urlencode, urlsplit

import requests
from requests.adapters import HTTPAdapter

from discovery import DockerError
from dynamic import discover as finding
from dynamic import look as looking
from dynamic import pulse as beating
from dynamic import scan as scanning
from dynamic import tls

LOCAL = "local"
PORT = 5599
WAIT = (4, 20)
MAX = 24
NUMBERED = re.compile(r"\d{1,3}(\.\d{1,3}){3}")


class Unreachable(Exception):
    """A machine that couldn't be asked, with a message for whoever set it up."""


def address_of(url: str) -> str:
    return urlsplit(url).hostname or ""


def ip_of(machine: dict) -> str:
    """A machine's address in numbers, where it is known: the one its apps are
    opened at, else the one it is asked at, or for this machine its own."""
    at = machine.get("address") or ""
    if NUMBERED.fullmatch(at):
        return at
    # Behind a proxy, where it is asked is the proxy's.
    url = "" if machine.get("proxy") else machine.get("url") or ""
    asked = finding.own_ip() if machine["id"] == LOCAL else address_of(url)
    return asked if NUMBERED.fullmatch(asked) else ""


def by_id(listed: list[dict]) -> dict:
    """{id: machine, with its "ip"}."""
    return {machine["id"]: {**machine, "ip": ip_of(machine)} for machine in listed}


def hosts(by_id: dict) -> set[str]:
    """Where the machines are: what is there is asked already, and no device to offer."""
    found = {each.get("address") for each in by_id.values()}
    return (found | {address_of(each.get("url") or "") for each in by_id.values()}) - {None, ""}


def _port(given) -> int:
    """The connector's port as it was typed beside the address. Raises ValueError."""
    try:
        port = PORT if given in (None, "") else int(given)
    except (TypeError, ValueError) as err:
        raise ValueError("The port is a number, such as 5599.") from err
    if not 0 < port < 65536:
        raise ValueError("The port is a number from 1 to 65535.")
    return port


def _url(typed: str, port: int = PORT) -> tuple[str, bool]:
    """ "nas.lan" -> ("https://nas.lan:5599", False): the connector's own HTTPS, with
    the certificate its token makes (tls.py). A whole https:// address is a proxy in
    front of it, with a certificate an authority vouches for (True); http:// is plain."""
    typed = typed.strip().rstrip("/")
    if not typed:
        raise ValueError("Give the machine's address, such as 10.0.0.5 or nas.lan.")
    given = "://" in typed
    parts = urlsplit(typed if given else f"https://{typed}")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("That isn't an address this can call. Use one like 10.0.0.5 or https://nas.lan.")
    proxy = given and parts.scheme == "https"
    try:
        port = parts.port or (443 if proxy else port)
    except ValueError as err:
        raise ValueError("The port in that address isn't a number.") from err
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    return f"{parts.scheme}://{host}:{port}", proxy


def _place(url: str) -> tuple[str, int | None]:
    parts = urlsplit(url)
    return parts.hostname or "", parts.port


def again(listed: list[dict], choice: dict) -> dict | None:
    """The machine a connect is for once more, with a new token or a new connector:
    the one kept at the same address and port."""
    if not choice.get("url"):
        return None
    try:
        url, _ = _url(str(choice["url"]), _port(choice.get("port")))
    except ValueError:
        return None
    return next(
        (each for each in listed if each["id"] != LOCAL and _place(each.get("url", "")) == _place(url)), None
    )


def cleaned(choice: dict, before: dict | None = None) -> dict:
    """A machine as it is kept. Raises ValueError."""
    before = before or {}
    local = (choice.get("id") or before.get("id")) == LOCAL
    name = str(choice.get("name") or before.get("name") or "").strip()[:60]
    address = str(choice.get("address") or before.get("address") or "").strip()[:200]
    if re.search(r"[\s/]", address):
        raise ValueError("The address apps are opened at is a name or a number, such as 10.0.0.5.")
    discover = bool(choice.get("discover", before.get("discover", False)))
    if local:
        return {"id": LOCAL, "name": name or "This machine", "address": address, "discover": discover}
    if choice.get("url") or not before.get("url"):
        url, proxy = _url(str(choice.get("url") or ""), _port(choice.get("port")))
    else:
        url, proxy = before["url"], bool(before.get("proxy"))
    token = str(choice.get("token") or before.get("token") or "").strip()
    if len(token) < 24:
        raise ValueError("The token is missing. Copy the command again and run it on the machine.")
    ident = before.get("id") or secrets.token_hex(4)
    found = {"id": ident, "name": name, "url": url, "token": token, "address": address or address_of(url)}
    return {**found, "proxy": proxy, "discover": discover}


class _Pinned(HTTPAdapter):
    """Talks only to a server showing this certificate, before anything is sent."""

    def __init__(self, fingerprint: str):
        self.fingerprint = fingerprint
        super().__init__()

    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, assert_fingerprint=self.fingerprint, **kwargs)


def _get(url: str, token: str, pinned: bool, wait):
    headers = {"Authorization": f"Bearer {token}"}
    if not pinned:
        return requests.get(url, headers=headers, timeout=wait)
    with requests.Session() as session:
        session.mount("https://", _Pinned(tls.fingerprint(token)))
        return session.get(url, headers=headers, timeout=wait, verify=False)


def _ways(machine: dict) -> list[tuple[str, bool]]:
    """(address, pinned) to try in turn. A machine kept from before connectors spoke
    HTTPS is asked that way first, and as it was only if nothing answers so."""
    url = machine["url"]
    if url.startswith("https://"):
        return [(url, not machine.get("proxy"))]
    return [("https://" + url.removeprefix("http://"), True), (url, False)]


def _reply(machine: dict, path: str, wait):
    """The connector's reply, and whether it came encrypted. Raises Unreachable."""
    where, failed = machine["url"], None
    for url, pinned in _ways(machine):
        try:
            return _get(url + path, machine["token"], pinned, wait), url.startswith("https://")
        except requests.RequestException as err:
            # Another certificate is another token: never fall back from that.
            if "Fingerprints did not match" in str(err):
                raise Unreachable(ANOTHER_TOKEN % where) from err
            failed = err
    raise Unreachable(
        f"Nothing answers at {where}. Check that the connector is running on that machine."
    ) from failed


ANOTHER_TOKEN = "The connector at %s has a different token. Run the command from here again."


def _ask(machine: dict, path: str, wait=WAIT) -> dict:
    where = machine["url"]
    resp, encrypted = _reply(machine, path, wait)
    if resp.status_code == 401:
        raise Unreachable(ANOTHER_TOKEN % where)
    try:
        found = resp.json()
    except ValueError as err:
        raise Unreachable(f"What answers at {where} isn't a Tiles connector.") from err
    if not resp.ok or not isinstance(found, dict):
        raise Unreachable(
            str((found or {}).get("error") or f"The connector at {where} answered with an error.")
        )
    return {**found, "encrypted": encrypted}


NOT_ON_THE_NETWORK = (
    "Tiles isn't on this machine's own network, so it can't see the devices on it. "
    "Run Tiles with network_mode: host, or a connector on a machine on that network."
)


def discover(machine: dict, docker) -> dict:
    """The devices on the network a machine is on (discover.py). Raises Unreachable."""
    if machine["id"] == LOCAL:
        if not finding.on_the_network():
            raise Unreachable(NOT_ON_THE_NETWORK)
        return finding.find()
    found = _ask(machine, "/v1/discover", wait=(4, 90))
    if not isinstance(found.get("devices"), list):
        raise Unreachable(f"The connector at {machine['url']} doesn't find devices yet. Update it.")
    return found


def pulse(machine: dict, targets: list[tuple[str, list[int]]]) -> dict:
    """{ip: whether it answered} for devices on a machine's network (pulse.py).
    Raises Unreachable, as for a connector from before it was asked this."""
    if machine["id"] == LOCAL:
        return beating.check(targets)
    query = urlencode([("at", each) for each in beating.said(targets)])
    found = _ask(machine, f"/v1/pulse?{query}")
    answers = found.get("answers")
    return {ip: up for ip, up in answers.items() if isinstance(up, bool)} if isinstance(answers, dict) else {}


def scan(machine: dict, docker) -> dict:
    """What is on a machine (scan.py). Raises Unreachable."""
    if machine["id"] == LOCAL:
        try:
            return scanning.survey(docker)
        except DockerError as err:
            raise Unreachable(
                "Docker on this machine can't be asked. Is its socket mounted into Tiles?"
            ) from err
    found = _ask(machine, "/v1/scan")
    if found.get("version") != scanning.VERSION or not isinstance(found.get("containers"), list):
        raise Unreachable(f"The connector at {machine['url']} is another version. Update it to match Tiles.")
    return found


def look(machine: dict, docker, ident: str, port: int | None) -> dict:
    """{"web", "icon": (kind, data) or None} for one container. Raises Unreachable."""
    if machine["id"] == LOCAL:
        try:
            return looking.look(docker, ident, port)
        except DockerError as err:
            raise Unreachable(str(err)) from err
    found = _ask(machine, f"/v1/look/{ident}" + (f"?port={port}" if port else ""))
    icon = found.get("icon")
    try:
        picture = (str(icon["kind"]), base64.b64decode(icon["data"])) if icon else None
    except (KeyError, TypeError, ValueError):
        picture = None
    return {"web": found.get("web"), "icon": picture, "page": _page(found.get("page"))}


def _page(said) -> dict | None:
    """What a connector says a page says of itself, as plain text of a sane length."""
    if not isinstance(said, dict):
        return None
    return {key: " ".join(str(said.get(key) or "").split())[:200] for key in ("name", "description")}
