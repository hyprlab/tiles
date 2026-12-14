"""The machines whose containers are shown, and asking each what it has.

The machine Tiles is on is asked through the Docker socket it already has. Every
other one runs the connector (connector.py), which is asked over the network with
the token that machine was given.
"""

import base64
import re
import secrets
from urllib.parse import urlsplit

import requests

from discovery import DockerError
from dynamic import discover as finding
from dynamic import look as looking
from dynamic import scan as scanning

LOCAL = "local"
PORT = 5599
WAIT = (4, 20)
MAX = 24


class Unreachable(Exception):
    """A machine that couldn't be asked, with a message for whoever set it up."""


def address_of(url: str) -> str:
    return urlsplit(url).hostname or ""


def _port(given) -> int:
    """The connector's port as it was typed beside the address. Raises ValueError."""
    try:
        port = PORT if given in (None, "") else int(given)
    except (TypeError, ValueError) as err:
        raise ValueError("The port is a number, such as 5599.") from err
    if not 0 < port < 65536:
        raise ValueError("The port is a number from 1 to 65535.")
    return port


def _url(typed: str, port: int = PORT) -> str:
    """ "nas.lan" -> "http://nas.lan:5599"."""
    typed = typed.strip().rstrip("/")
    if not typed:
        raise ValueError("Give the machine's address, such as 10.0.0.5 or nas.lan.")
    parts = urlsplit(typed if "://" in typed else f"http://{typed}")
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("That isn't an address this can call. Use one like 10.0.0.5 or https://nas.lan.")
    try:
        port = parts.port or (443 if parts.scheme == "https" else port)
    except ValueError as err:
        raise ValueError("The port in that address isn't a number.") from err
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    return f"{parts.scheme}://{host}:{port}"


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
    url = _url(str(choice.get("url") or before.get("url") or ""), _port(choice.get("port")))
    token = str(choice.get("token") or before.get("token") or "").strip()
    if len(token) < 24:
        raise ValueError("The token is missing. Copy the command again and run it on the machine.")
    ident = before.get("id") or secrets.token_hex(4)
    found = {"id": ident, "name": name, "url": url, "token": token, "address": address or address_of(url)}
    return {**found, "discover": discover}


def _ask(machine: dict, path: str, wait=WAIT) -> dict:
    where = machine["url"]
    try:
        resp = requests.get(
            where + path, headers={"Authorization": f"Bearer {machine['token']}"}, timeout=wait
        )
    except requests.RequestException as err:
        raise Unreachable(
            f"Nothing answers at {where}. Check that the connector is running on that machine."
        ) from err
    if resp.status_code == 401:
        raise Unreachable(f"The connector at {where} has a different token. Run the command from here again.")
    try:
        found = resp.json()
    except ValueError as err:
        raise Unreachable(f"What answers at {where} isn't a Tiles connector.") from err
    if not resp.ok or not isinstance(found, dict):
        raise Unreachable(
            str((found or {}).get("error") or f"The connector at {where} answered with an error.")
        )
    return found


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
