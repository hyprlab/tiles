"""The devices on the network a machine is on: those it has spoken with lately
(its neighbor table), the router, and those that answer over mDNS or SSDP
(announce.py). Each is then knocked on lightly: a few ports an admin page is
usually on, and what that page calls itself. Nothing is swept and nothing is
sent but that. Run by the connector when its machine allows it, or by Tiles
when it is on its machine's own network."""

import ipaddress
import os
import socket
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urlsplit

from dynamic import announce, page_icons
from dynamic.look import fetch

# Where an admin page usually is; and RTSP, which says camera.
KNOCKED = (80, 443, 8080, 8443, 5000, 5001, 8006, 9090, 8123, 554, 22)
WEB = {80: "http", 443: "https", 8080: "http", 8443: "https", 5000: "http", 5001: "https"}
WEB |= {8006: "https", 9090: "https", 8123: "http"}
KNOCK_WAIT = 0.6
PAGE_MAX = 256 * 1024
MOST = 254
# Interfaces that are Docker's, or a virtual machine's: what is beside them is not the network.
INSIDE = ("docker", "br-", "veth", "virbr", "cni", "flannel", "lo", "tailscale", "wg", "zt")
TRUE = ("1", "true", "yes", "on")


def allowed() -> bool:
    """Whether this connector's machine lets it look around the network."""
    return os.environ.get("TILES_DISCOVER", "").strip().lower() in TRUE


def private(ip: str) -> bool:
    try:
        found = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return found.version == 4 and found.is_private and not found.is_loopback and not found.is_link_local


def neighbors(path: str = "/proc/net/arp") -> dict:
    """{ip: mac} of those on the network this machine spoke with lately."""
    try:
        with open(path, encoding="ascii") as fh:
            rows = [line.split() for line in fh.readlines()[1:]]
    except OSError:
        return {}
    return {
        row[0]: row[3].lower()
        for row in rows
        if len(row) >= 6 and row[2] == "0x2" and not row[5].startswith(INSIDE) and private(row[0])
    }


def _routes(path: str) -> list[list[str]]:
    try:
        with open(path, encoding="ascii") as fh:
            return [line.split() for line in fh.readlines()[1:]]
    except OSError:
        return []


def gateway(path: str = "/proc/net/route") -> str:
    """The router this machine reaches the rest of the world through."""
    for row in _routes(path):
        if len(row) > 2 and row[1] == "00000000" and not row[0].startswith(INSIDE):
            return socket.inet_ntoa(int(row[2], 16).to_bytes(4, "little"))
    return ""


def subnet(path: str = "/proc/net/route") -> str:
    """The network the router is on, such as 10.0.1.0/24: the route beside the way out."""
    rows = [row for row in _routes(path) if len(row) > 7 and not row[0].startswith(INSIDE)]
    out = {row[0] for row in rows if row[1] == "00000000"}
    for row in rows:
        if row[0] in out and row[1] != "00000000" and row[7] != "00000000":
            address = socket.inet_ntoa(int(row[1], 16).to_bytes(4, "little"))
            return f"{address}/{bin(int(row[7], 16)).count('1')}"
    return ""


def on_the_network(dev: str = "/proc/net/dev") -> bool:
    """Whether this runs on its machine's own network, not in a bridge of Docker's:
    on a machine with Docker, only there are Docker's own interfaces seen."""
    try:
        with open(dev, encoding="ascii") as fh:
            return "docker0:" in fh.read()
    except OSError:
        return False


def own_ip() -> str:
    """This machine's address on its network; nothing from inside a bridge of
    Docker's, where only the container's own can be seen."""
    router = gateway() if on_the_network() else ""
    if not router:
        return ""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as out:
            out.connect((router, 9))  # chooses the way there, and sends nothing
            return out.getsockname()[0]
    except OSError:
        return ""


def _named(ip: str) -> str:
    try:
        return socket.gethostbyaddr(ip)[0][:120]
    except (OSError, UnicodeError):
        return ""


def _open(ip: str, port: int) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=KNOCK_WAIT):
            return True
    except OSError:
        return False


def _page(ip: str, port: int) -> dict | None:
    """What answers a browser there: {"port", "scheme", "title"}."""
    scheme = WEB[port]
    for each in (scheme, "https" if scheme == "http" else "http"):
        found = fetch(f"{each}://{ip}:{port}/", PAGE_MAX)
        if found and found[0] < 500 and not (found[0] == 400 and each == "http"):
            said = page_icons.read(found[2].decode("utf-8", "replace"), lambda href: None)
            return {"port": port, "scheme": each, "title": said["name"]}
    return None


def knock(ip: str) -> dict:
    """{"open": the ports that answered, "web": the pages among them}."""
    found = [port for port in KNOCKED if _open(ip, port)]
    pages = [page for page in (_page(ip, port) for port in found if port in WEB) if page]
    return {"open": found, "web": pages}


def _described(ip: str, location: str) -> dict:
    """The UPnP description of a device, read only from the device itself."""
    if not location or urlsplit(location).hostname != ip:
        return {}
    found = fetch(location, 64 * 1024)
    return announce.described(found[2]) if found and found[0] == 200 else {}


def find() -> dict:
    """{"gateway", "network", "devices": [{"ip", "mac", "named", "mdns", "ssdp", "open", "web"}]}."""
    router = gateway()
    near = neighbors()
    with ThreadPoolExecutor(max_workers=2) as pool:
        mdns, ssdp = pool.submit(announce.ask_mdns), pool.submit(announce.ask_ssdp)
        mdns, ssdp = mdns.result(), ssdp.result()
    ips = sorted({*near, *mdns, *ssdp, *([router] if router else [])}, key=ipaddress.ip_address)
    ips = [ip for ip in ips if private(ip)][:MOST]
    with ThreadPoolExecutor(max_workers=32) as pool:
        knocked = {ip: pool.submit(knock, ip) for ip in ips}
        names = {ip: pool.submit(_named, ip) for ip in ips}
        about = {ip: pool.submit(_described, ip, ssdp[ip]["location"]) for ip in ips if ip in ssdp}
        wait([*knocked.values(), *names.values(), *about.values()], timeout=60)
    done = lambda job, otherwise: job.result() if job.done() and not job.exception() else otherwise  # noqa: E731
    devices = []
    for ip in ips:
        hit = done(knocked[ip], {"open": [], "web": []})
        ssdp_said = {**ssdp.get(ip, {}), **(done(about[ip], {}) if ip in about else {})}
        devices.append(
            {
                "ip": ip,
                "mac": near.get(ip, ""),
                "named": done(names[ip], ""),
                "mdns": mdns.get(ip, {}),
                "ssdp": {key: value for key, value in ssdp_said.items() if key != "location"},
                **hit,
            }
        )
    return {"gateway": router, "network": subnet(), "devices": devices}
