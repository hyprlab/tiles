"""Which entry of services.yaml or bookmarks.yaml a device found on the network
is, if any, so that it is shown once: as the entry, by the name and icon its
owner gave it, with what the device adds. Every pair is weighed by what the two
share (an address and a port, a name, a word no other has, a logo) and the
heaviest are paired first, each entry and each device once."""

import ipaddress
import re
from collections import Counter
from urllib.parse import urlsplit

from dynamic import catalog

SURE = 3  # what a pair must weigh to be one thing
DEFAULT_PORTS = {"http": 80, "https": 443}
# "Portainer on Saginaw", "dev @ Houston": what follows says where it runs, not what it is.
WHERE = re.compile(r"\s+(@|on|at)\s+.*$", re.I)


def address(href: str) -> tuple[str, int | None]:
    try:
        parts = urlsplit(str(href or ""))
        return (parts.hostname or "").lower(), parts.port or DEFAULT_PORTS.get(parts.scheme)
    except ValueError:
        return "", None


def numbered(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def words(slugs) -> set[str]:
    """The words of names, as slugs, long enough to tell one thing from another."""
    return {word for each in slugs for word in each.split("-") if len(word) >= 3}


def _entry(entry: dict) -> dict:
    host, port = address(entry.get("href", ""))
    called = catalog.slug(WHERE.sub("", entry["name"]))
    return {
        "host": host,
        "port": port,
        "called": called,
        "words": words([called]),
        "logos": set(catalog.entry_slugs(entry["name"], entry.get("icon", ""))),
    }


def _at(entry: dict, device: dict) -> int:
    """What its address says: its own page (3), another of its ports (1), or not it."""
    if entry["host"] not in device["hosts"]:
        return 0
    ports = device["ports"] or {80, 443}
    return 3 if entry["port"] in ports else 1


def _elsewhere(entry: dict, device: dict) -> bool:
    """Whether the entry's address is of something else."""
    return numbered(entry["host"]) and entry["host"] != device["ip"]


def _likely(entry: dict, device: dict) -> bool:
    """Whether a model's pairing can be taken: a small model sometimes pairs what
    has nothing in common. One with no address of its own may be anything; one
    with an address must share a word of its name with the device."""
    if _elsewhere(entry, device):
        return False
    return not entry["host"] or bool(entry["words"] & device["words"])


def weigh(entry: dict, device: dict, unique: set[str]) -> int:
    """entry: _entry(); device: devices.known_as(); unique: the words that are
    in one entry's name and one device's only."""
    if _elsewhere(entry, device):
        return 0
    weight = _at(entry, device)
    if entry["called"] in device["names"]:
        weight += 3
    elif entry["called"] in device["titles"]:
        weight += 2
    elif entry["words"] & device["words"] & unique:
        weight += 2 if entry["host"] else 3  # nothing else says where it is
    return weight + bool(entry["logos"] & device["logos"])


def _unique(entries: list[dict], devices: list[dict]) -> set[str]:
    named = Counter(word for each in entries for word in each["words"])
    said = Counter(word for each in devices for word in each["words"])
    return {word for word, n in named.items() if n == 1 and said[word] == 1}


def pairs(entries: list[dict], devices: list[dict], told: dict | None = None) -> dict[int, dict]:
    """{index in devices: the entry it is}. devices: devices.known_as() of each.
    told: {device key: entry key} a language model paired, for the devices the
    rest leaves unpaired."""
    seen = [_entry(each) for each in entries]
    unique = _unique(seen, devices)
    weighed = [
        (weigh(entry, device, unique), n, m)
        for n, device in enumerate(devices)
        for m, entry in enumerate(seen)
    ]
    paired, taken = {}, set()
    for weight, n, m in sorted(weighed, key=lambda each: (-each[0], each[1], each[2])):
        if weight < SURE:
            break
        if n not in paired and m not in taken:
            paired[n] = entries[m]
            taken.add(m)
    by_key = {entry["key"]: m for m, entry in enumerate(entries)}
    for n, device in enumerate(devices):
        m = by_key.get((told or {}).get(device["key"]))
        if n not in paired and m is not None and m not in taken and _likely(seen[m], device):
            paired[n] = entries[m]
            taken.add(m)
    return paired
