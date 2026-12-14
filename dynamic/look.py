"""What an app looks like from beside it: whether a port answers a browser, and
the icon it shows there or carries in its files.

Asked once for each app, by the connector on its machine or by Tiles for its own.
It only reads, and it only ever calls on the container it was asked about: a page
that sends it elsewhere is not followed.
"""

import io
import os
import tarfile
import warnings
from urllib.parse import quote, urljoin, urlsplit

import requests
from urllib3.exceptions import InsecureRequestWarning

from dashboard_style import KINDS
from discovery import Docker, DockerError
from dynamic import page_icons

WAIT = (2, 4)
PAGE_MAX = 512 * 1024
ICON_MAX = 512 * 1024
SECURE = (443, 8443, 9443)
MOVED = (301, 302, 303, 307, 308)
# Where a web app's own files usually are, and what its icon is usually called.
ROOTS = (
    *("/usr/share/nginx/html", "/var/www/html", "/usr/share/caddy", "/srv", "/public"),
    *(f"/app/{name}" for name in ("public", "dist", "static", "build", "www", "web", "client/dist")),
)
NAMES = (
    "apple-touch-icon.png",
    "favicon.svg",
    "logo.svg",
    "favicon.png",
    "logo.png",
    "icon.png",
    "favicon.ico",
)


def kind_of(data: bytes) -> str | None:
    """What sort of picture this is, by how it begins. None if it is none."""
    if len(data) < 60:
        return None
    if data.startswith(b"\x00\x00\x01\x00"):
        return "ico"
    found = next((kind for kind, fits in KINDS.items() if fits(data[:16])), None)
    start = data[:2000].lstrip().lower()
    return found or ("svg" if start.startswith((b"<svg", b"<?xml")) and b"<svg" in start else None)


def fetch(url: str, limit: int):
    """(status, where it ended, body), following only what stays on the same
    host and port. None if nothing there speaks HTTP."""
    origin = urlsplit(url).netloc
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", InsecureRequestWarning)
        for _ in range(4):
            try:
                with requests.get(
                    url, timeout=WAIT, verify=False, allow_redirects=False, stream=True
                ) as resp:
                    if resp.status_code not in MOVED:
                        return resp.status_code, url, resp.raw.read(limit, decode_content=True)
                    url = urljoin(url, resp.headers.get("Location") or "")
            except (requests.RequestException, OSError, ValueError):
                return None
            if urlsplit(url).netloc != origin:
                return 302, "", b""
    return None


def _gateway() -> str | None:
    """The machine, as a container on a network of its own reaches it."""
    if os.path.exists("/sys/class/net/docker0"):
        return None  # already on the machine's network
    try:
        with open("/proc/net/route", encoding="ascii") as fh:
            routes = [line.split() for line in fh.readlines()[1:]]
    except OSError:
        return None
    found = next((route[2] for route in routes if len(route) > 2 and route[1] == "00000000"), None)
    return ".".join(str(int(found[i : i + 2], 16)) for i in (6, 4, 2, 0)) if found else None


def addresses(inspected: dict, private: int) -> list[tuple[str, int]]:
    """Where a container's port may be reached from here, likeliest first."""
    settings = inspected.get("NetworkSettings") or {}
    machine = ["127.0.0.1", *filter(None, [_gateway()])]
    if (inspected.get("HostConfig") or {}).get("NetworkMode") == "host":
        return [(host, private) for host in machine]
    published = [
        int(each.get("HostPort") or 0) for each in (settings.get("Ports") or {}).get(f"{private}/tcp") or []
    ]
    inside = [net.get("IPAddress") for net in (settings.get("Networks") or {}).values()]
    found = [(host, port) for port in published if port for host in machine]
    found += [(address, private) for address in inside if address]
    return list(dict.fromkeys(found))


def _ports(inspected: dict, first: int | None) -> list[int]:
    """The ports to try: the one asked about, those published, then the rest."""
    bound = (inspected.get("NetworkSettings") or {}).get("Ports") or {}
    known = {**((inspected.get("Config") or {}).get("ExposedPorts") or {}), **bound}
    ports = sorted((not bound.get(port), int(port.split("/")[0])) for port in known if port.endswith("/tcp"))
    return list(dict.fromkeys([*([first] if first else []), *(port for _, port in ports)]))[:4]


def _answers(host: str, port: int, private: int):
    """(scheme, where the page is, the page, its status) if a web server is there."""
    schemes = ("https", "http") if private in SECURE else ("http", "https")
    for scheme in schemes:
        found = fetch(f"{scheme}://{host}:{port}/", PAGE_MAX)
        # A server that speaks TLS answers plain HTTP with a 400.
        if found and not (found[0] == 400 and scheme == "http" and fetch(f"https://{host}:{port}/", 1)):
            return scheme, found[1] or f"{scheme}://{host}:{port}/", found[2], found[0]
    return None


def _beside(base: str, href: str) -> str | None:
    """Where a page's address leads, if that is on the page's own host and port."""
    url = urljoin(base, href)
    return url if urlsplit(url).netloc == urlsplit(base).netloc else None


def _shown(base: str, page: bytes) -> dict:
    """{"icon": the best icon the page names that is a picture, (kind, data), or
    None; "page": what it calls itself and says it is for}. Nothing is read from
    anywhere but the app, whatever its page points to."""

    def read(href, limit):
        url = _beside(base, href)
        return fetch(url, limit) if url else None

    said = page_icons.read(page.decode("utf-8", "replace"), lambda href: read(href, PAGE_MAX))
    told = {"name": said["name"], "description": said["description"]}
    for href in [*said["icons"], "/apple-touch-icon.png", "/favicon.ico"][:8]:
        found = read(href, ICON_MAX)
        kind = found and found[0] == 200 and kind_of(found[2])
        if kind:
            return {"icon": (kind, found[2]), "page": told}
    return {"icon": None, "page": told}


def on_the_web(inspected: dict, first: int | None) -> dict:
    """{"web": {"private", "scheme"} or None, "icon": (kind, data) or None,
    "page": what the page says of itself}. A
    port that shows a page is taken before one that only answers with an error:
    many apps keep a second port for other programs."""
    second = None
    for private in _ports(inspected, first):
        found = next(
            filter(None, (_answers(host, port, private) for host, port in addresses(inspected, private))),
            None,
        )
        if found and found[3] < 400:
            return {"web": {"private": private, "scheme": found[0]}, **_shown(found[1], found[2])}
        second = second or (found and (private, found))
    if not second:
        return {"web": None, "icon": None}
    private, (scheme, base, page, _) = second
    return {"web": {"private": private, "scheme": scheme}, **_shown(base, page)}


def _file(docker: Docker, ident: str, path: str) -> bytes | None:
    """A file out of the container, which need not be running."""
    status, body = docker.request("GET", f"/containers/{ident}/archive?path={quote(path, safe='')}")
    if status != 200:
        return None
    try:
        with tarfile.open(fileobj=io.BytesIO(body)) as tar:
            member = next((each for each in tar if each.isfile() and each.size <= ICON_MAX), None)
            return tar.extractfile(member).read() if member else None
    except (tarfile.TarError, OSError):
        return None


def _there(docker: Docker, ident: str, path: str) -> bool:
    return docker.request("HEAD", f"/containers/{ident}/archive?path={quote(path, safe='')}")[0] == 200


def in_the_files(docker: Docker, ident: str):
    """(kind, data) for an icon among the container's files, or None."""
    for root in (root for root in ROOTS if _there(docker, ident, root)):
        for name in NAMES:
            data = _there(docker, ident, f"{root}/{name}") and _file(docker, ident, f"{root}/{name}")
            kind = data and kind_of(data)
            if kind:
                return kind, data
    return None


def look(docker: Docker, ident: str, port: int | None = None) -> dict:
    """What can be told about one container. Raises DockerError if it is gone."""
    inspected = docker.inspect(ident)
    running = (inspected.get("State") or {}).get("Running")
    found = on_the_web(inspected, port) if running else {"web": None, "icon": None}
    if not found["icon"]:
        try:
            found["icon"] = in_the_files(docker, ident)
        except DockerError:
            pass
    return found
