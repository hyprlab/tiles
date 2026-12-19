"""Keeping an entry of services.yaml up to date with the container or device it
is. When a container moves to another port, a device to another address, or the
logo either is known by changes, the entry follows: at once if it is kept up to
date and Update matched services automatically is on, else offered in the bin.
Only what the entry had from it changes: an address behind a proxy, or an icon of
one's own choosing, stays as it is."""

import re
from urllib.parse import urlsplit, urlunsplit

DEFAULT_PORTS = {"http": 80, "https": 443}
VARIABLE = "{{"  # {{HOMEPAGE_VAR_HOST}}: only Homepage knows what it says


def follows(link: dict, auto: bool) -> bool:
    """Whether an entry changes by itself: its own switch is on, and so is the
    option that lets any (auto)."""
    return bool(link.get("keep")) and auto


def notifies(link: dict, auto: bool) -> bool:
    """Whether Notifications tells of an entry's container or device: always
    while it follows it, else as its own switch says."""
    return follows(link, auto) or link.get("notify") is not False


def _place(href: str) -> tuple[str, int | None]:
    try:
        parts = urlsplit(str(href or ""))
        return (parts.hostname or "").lower(), parts.port or DEFAULT_PORTS.get(parts.scheme)
    except ValueError:
        return "", None


def _with(href: str, scheme: str, netloc: str) -> str:
    parts = urlsplit(href)
    return urlunsplit((scheme or parts.scheme, netloc, parts.path, parts.query, parts.fragment))


def _renamed(href: str, host: str, ip: str) -> str:
    """The same address at another host, its port and path kept."""
    netloc = re.sub(re.escape(host), ip, urlsplit(href).netloc, count=1, flags=re.I)
    return _with(href, "", netloc)


def now_of(found: dict, library) -> dict:
    """What an entry takes from it: its address, the icon a file can name (a
    label's, or the logo library's), and for a device its address in numbers."""
    icon = found.get("icon", "") if not str(found.get("icon", "")).startswith("/api/") else ""
    return {"href": found["href"], "icon": icon or library(found.get("slugs", [])), "ip": found.get("ip", "")}


def _href(entry: dict, seen: dict, now: dict) -> str:
    host, _ = _place(entry["href"])
    if now["ip"]:
        # A device: only its address in numbers is followed, not which of its pages answered.
        if host and host == seen.get("ip") and now["ip"] != seen.get("ip"):
            return _renamed(entry["href"], host, now["ip"])
        return ""
    if (
        now["href"]
        and now["href"] != seen.get("href")
        and host
        and _place(seen.get("href")) == _place(entry["href"])
    ):
        target = urlsplit(now["href"])
        return _with(entry["href"], target.scheme, target.netloc)
    return ""


def _ping(entry: dict, seen: dict, now: dict) -> str:
    """A device's address in numbers: followed where the entry had it, and given
    to an entry with no way at all to tell whether it answers."""
    ping = entry.get("ping", "")
    if not now["ip"] or (ping and ping != seen.get("ip")):
        return ""
    return now["ip"] if ping or not entry["href"] else ""


def changes(entry: dict, seen: dict | None, now: dict, moved: str = "") -> dict:
    """{"href", "icon", "ping"}: what of the entry follows, of what changed since it was
    seen. moved: for an entry first seen, the container's address, when the
    entry's port on its machine no longer answers (apps.moved)."""
    if not seen:
        return {"href": _with(entry["href"], *_parts(moved))} if moved else {}
    found = {"href": _href(entry, seen, now), "ping": _ping(entry, seen, now)}
    if (
        now["icon"]
        and now["icon"] != seen.get("icon")
        and entry["icon"]
        and entry["icon"] == seen.get("icon")
    ):
        found["icon"] = now["icon"]
    return {key: value for key, value in found.items() if value and value != entry.get(key, "")}


def _elsewhere(entry: dict, href: str, hosts: set, ports: list | None) -> bool:
    place = _place(entry["href"])
    if not place[0] or VARIABLE in entry["href"] or place == _place(href):
        return False
    return place[0] not in hosts or (ports is not None and place[1] not in ports)


def differs(entry: dict, href: str, address: str, hosts: set, ports: list | None = None) -> dict:
    """{"href", "ping"}: what of an entry matched by hand is the address of something
    else, as it would be for what it was matched to. href: the page of that; address:
    its machine's, or a device's own in numbers; hosts: all it goes by; ports: those a
    container publishes, none for a device, whose port in the entry is kept. What the
    entry leaves out, or has in a variable of Homepage's, is no difference."""
    found, ping = {}, entry["ping"]
    if _elsewhere(entry, href, hosts, ports):
        if ports is None:
            found["href"] = _renamed(entry["href"], _place(entry["href"])[0], address)
        elif href:
            found["href"] = _with(entry["href"], *_parts(href))
    if ping and VARIABLE not in ping:
        host = _place(ping)[0] or ping.lower()
        found["ping"] = "" if host in hosts | {_place(href)[0]} else address
    return {key: value for key, value in found.items() if value}


def _parts(href: str) -> tuple[str, str]:
    parts = urlsplit(href)
    return parts.scheme, parts.netloc
