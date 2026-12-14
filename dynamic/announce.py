"""What devices on the network say of themselves when asked who is there: over
mDNS (Bonjour), the services each offers and the names it goes by; over SSDP
(UPnP), what it is and who made it. Asked once, listened to for a moment. Needs
the machine's own network: inside Docker's bridge nothing answers."""

import re
import socket
import struct
import time
import xml.etree.ElementTree as ElementTree

MDNS = ("224.0.0.251", 5353)
SSDP = ("239.255.255.250", 1900)
LISTEN = 2.5  # seconds
# Service types asked for by name; whatever else a device lists is asked for after.
TYPES = (
    *("_http", "_https", "_workstation", "_device-info", "_ipp", "_ipps", "_printer", "_pdl-datastream"),
    *("_scanner", "_uscan", "_airplay", "_raop", "_googlecast", "_hap", "_smb", "_afpovertls", "_ssh"),
    *(
        "_sftp-ssh",
        "_nut",
        "_airport",
        "_homekit",
        "_hue",
        "_home-assistant",
        "_esphomelib",
        "_spotify-connect",
    ),
    *("_sonos", "_amzn-wplay", "_alexa", "_companion-link", "_rfb", "_adisk", "_daap", "_nvstream"),
)
META = "_services._dns-sd._udp.local"
# What a device's TXT record may tell of it; the rest (ids, keys) is left out.
TXT_KEPT = {
    "model",
    "md",
    "ty",
    "fn",
    "product",
    "usb_mfg",
    "usb_mdl",
    "manufacturer",
    "vendor",
    "am",
    "note",
}
SAYS = 120
SERVICE = re.compile(r"(?:(.+?)\.)?(_[a-z0-9-]+)\._(?:tcp|udp)\.local\.?$", re.I)
PTR, TXT, SRV, A = 12, 16, 33, 1


# ————— mDNS —————


def _question(name: str, unicast: bool = True) -> bytes:
    labels = b"".join(bytes([len(part)]) + part.encode() for part in name.strip(".").split("."))
    return labels + b"\0" + struct.pack(">HH", PTR, 0x8001 if unicast else 1)


def query(names: list[str]) -> bytes:
    """One mDNS question for each name, the answers asked for straight back."""
    return struct.pack(">HHHHHH", 0, 0, len(names), 0, 0, 0) + b"".join(map(_question, names))


def _name(data: bytes, at: int, hops: int = 0) -> tuple[str, int]:
    """A name in a DNS message, and where what follows it begins."""
    labels = []
    while at < len(data):
        size = data[at]
        if size & 0xC0 == 0xC0:
            if hops > 12 or at + 1 >= len(data):
                raise ValueError("a loop of names")
            rest, _ = _name(data, ((size & 0x3F) << 8) | data[at + 1], hops + 1)
            return ".".join([*labels, rest]) if rest else ".".join(labels), at + 2
        if size == 0:
            return ".".join(labels), at + 1
        labels.append(data[at + 1 : at + 1 + size].decode("utf-8", "replace"))
        at += 1 + size
    raise ValueError("a name runs off the end")


def records(data: bytes) -> list[tuple[str, int, object]]:
    """(name, type, what it says) for each record in an mDNS answer; [] for what
    isn't one."""
    try:
        _, _, questions, *counts = struct.unpack(">HHHHHH", data[:12])
        at = 12
        for _ in range(questions):
            at = _name(data, at)[1] + 4
        found = []
        for _ in range(sum(counts)):
            name, at = _name(data, at)
            kind, _, _, size = struct.unpack(">HHIH", data[at : at + 10])
            at += 10
            found.append((name, kind, _rdata(data, at, kind, size)))
            at += size
        return found
    except (ValueError, struct.error, IndexError):
        return []


def _rdata(data: bytes, at: int, kind: int, size: int):
    if kind == PTR:
        return _name(data, at)[0]
    if kind == SRV:
        return struct.unpack(">H", data[at + 4 : at + 6])[0], _name(data, at + 6)[0]
    if kind == A and size == 4:
        return socket.inet_ntoa(data[at : at + 4])
    if kind == TXT:
        said, end = [], at + size
        while at < end:
            said.append(data[at + 1 : at + 1 + data[at]].decode("utf-8", "replace"))
            at += 1 + data[at]
        return said
    return None


def _service(name: str) -> tuple[str, str]:
    """("Canon_MF220", "ipp") of "Canon_MF220._ipp._tcp.local"."""
    found = SERVICE.match(name)
    return (found.group(1) or "", found.group(2)[1:].lower()) if found else ("", "")


def heard(answers: list[tuple[str, bytes]]) -> dict:
    """{ip: {"services", "names", "host", "txt", "ports"}} of what each device said."""
    found = {}
    for ip, data in answers:
        said = found.setdefault(ip, {"services": [], "names": [], "host": "", "txt": {}, "ports": {}})
        for name, kind, value in records(data):
            if kind == PTR and name.lower().rstrip(".") == META:
                _, service = _service(str(value))
            else:
                instance, service = _service(str(value) if kind == PTR else name)
                if instance and not instance.startswith("_") and instance not in said["names"]:
                    said["names"].append(instance[:SAYS])
            if service and service not in said["services"]:
                said["services"].append(service)
            if kind == SRV and service:
                said["ports"][service] = value[0]
                said["host"] = said["host"] or value[1].removesuffix(".local")[:SAYS]
            elif kind == A and value == ip and name.endswith(".local"):
                said["host"] = said["host"] or name.removesuffix(".local")[:SAYS]
            elif kind == TXT:
                said["txt"].update(_txt(value))
    return found


def _txt(value: list[str]) -> dict:
    pairs = (each.split("=", 1) for each in value if "=" in each)
    return {key.lower(): said[:SAYS] for key, said in pairs if key.lower() in TXT_KEPT and said}


def _listen(sock: socket.socket, wait: float) -> list[tuple[str, bytes]]:
    found, end = [], time.monotonic() + wait
    sock.settimeout(0.25)
    while time.monotonic() < end:
        try:
            data, (ip, _) = sock.recvfrom(9000)
        except TimeoutError:
            continue
        except OSError:
            break
        found.append((ip, data))
    return found


def ask_mdns() -> dict:
    """Who answers over mDNS, and what each offers."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as sock:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        sock.bind(("", 0))
        sock.sendto(query([META, *(f"{each}._tcp.local" for each in TYPES[:20])]), MDNS)
        sock.sendto(query([f"{each}._tcp.local" for each in TYPES[20:]]), MDNS)
        answers = _listen(sock, LISTEN)
        listed = {service for _, said in heard(answers).items() for service in said["services"]}
        more = sorted(listed - {each[1:] for each in TYPES})[:20]
        if more:
            sock.sendto(query([f"_{each}._tcp.local" for each in more]), MDNS)
            answers += _listen(sock, 1.0)
    return heard(answers)


# ————— SSDP —————

SEARCH = (
    b"M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\n"
    b'MAN: "ssdp:discover"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n'
)
UPNP = "{urn:schemas-upnp-org:device-1-0}"
DESCRIBED = ("friendlyName", "manufacturer", "modelName", "modelDescription", "deviceType")


def replies(answers: list[tuple[str, bytes]]) -> dict:
    """{ip: {"server", "location"}} of the SSDP answers, one each."""
    found = {}
    for ip, data in answers:
        head = {}
        for line in data.decode("latin-1").split("\r\n")[1:]:
            key, _, value = line.partition(":")
            head[key.strip().lower()] = value.strip()
        said = found.setdefault(ip, {"server": "", "location": ""})
        said["server"] = said["server"] or head.get("server", "")[:SAYS]
        said["location"] = said["location"] or head.get("location", "")
    return found


def described(xml: bytes) -> dict:
    """What a UPnP description says the device is. Nothing that declares its own
    entities is read: they are how such a file is made to blow up."""
    if len(xml) > 64 * 1024 or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
        return {}
    try:
        device = ElementTree.fromstring(xml).find(f"{UPNP}device")
    except ElementTree.ParseError:
        return {}
    if device is None:
        return {}
    return {key: (device.findtext(f"{UPNP}{key}") or "").strip()[:SAYS] for key in DESCRIBED}


def ask_ssdp() -> dict:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as sock:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)
        sock.sendto(SEARCH, SSDP)
        return replies(_listen(sock, LISTEN))
