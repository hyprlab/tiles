"""The devices found on the network (discover.py) as apps on the dashboard: what
each is called, what kind of thing it is, and its admin page if it has one. A
device is part of the network ("infrastructure": routers, access points,
servers, printers, cameras) or something people use ("endpoint": phones, TVs,
speakers, computers); how much of that is shown is a choice. One that is a
machine Tiles asks, or is already in services.yaml, is not shown twice."""

import re

from dynamic import catalog

INFRA, ENDPOINT = "infrastructure", "endpoint"
DETAIL = ("apps", INFRA, "everything")  # how much is shown, least first
PRINTS = {"ipp", "ipps", "printer", "pdl-datastream", "scanner", "uscan"}
USED = {"companion-link", "airplay", "raop", "googlecast", "spotify-connect", "kdeconnect", "sonos"}
USED |= {"amzn-wplay", "daap", "nvstream", "rfb", "workstation"}
PART = {"network", "servers", "home", "monitoring"}  # kinds that are part of the network
SECURE = {443, 8443, 8006, 9090, 5001}
# Makers and products Dashboard Icons has a logo for, by the words a device says.
LOGOS = {
    *("pfsense", "opnsense", "proxmox", "truenas", "synology", "qnap", "unraid", "unifi", "ubiquiti"),
    *("tp-link", "asus", "netgear", "linksys", "mikrotik", "openwrt", "canon", "epson", "brother"),
    *("apple", "vizio", "yamaha", "sonos", "roku", "home-assistant", "raspberry-pi", "hp", "dell"),
}
# Names a device made up from an id, not what anyone calls it: "Passim-8774".
ID_LIKE = re.compile(r"[0-9a-f]{12,}|[0-9a-f-]{32,}|.*[+/=].*|n/a|.*@.*|.+-[0-9a-f]{4}", re.I)
# Model names of access points, extenders and routers: TP-Link's, Asus's, Ubiquiti's.
NETWORK_MODELS = re.compile(
    r"\b(c?re\d{3}|eap\d{3}|archer|deco|rt-[a-z]{2}\d+|tl-[a-z]+\d+|uap|usw|udm)", re.I
)
PLAIN_TITLES = {"", "login", "log in", "sign in", "opening...", "loading...", "index", "home", "welcome"}


def _clean(name: str) -> str:
    name = " ".join(str(name or "").replace("_", " ").split())
    return name[:1].upper() + name[1:] if name.islower() else name


def _short(named: str) -> str:
    """ "houston.kepler.lan" -> "Houston"."""
    return _clean(named.split(".")[0]) if named and not named[0].isdigit() else ""


def _title(device: dict) -> str:
    return next(
        (page["title"] for page in device.get("web", []) if page["title"].lower() not in PLAIN_TITLES), ""
    )


def name_of(device: dict) -> str:
    mdns, ssdp = device.get("mdns") or {}, device.get("ssdp") or {}
    said = [mdns.get("txt", {}).get("fn"), ssdp.get("friendlyName"), *mdns.get("names", [])]
    good = [_clean(each) for each in said if each and not ID_LIKE.fullmatch(each.strip())]
    return next(
        (each for each in [*good, _short(device.get("named", "")), _title(device)] if each),
        f"Device at {device['ip']}",
    )


def _words(device: dict) -> str:
    mdns, ssdp = device.get("mdns") or {}, device.get("ssdp") or {}
    txt = mdns.get("txt", {})
    said = [
        _short(device.get("named", "")),
        _title(device),
        *mdns.get("names", []),
        *ssdp.values(),
        *txt.values(),
    ]
    return " ".join(str(each) for each in said if each)


def kind_of(device: dict, router: str) -> tuple[str, str]:
    """(its type, INFRA or ENDPOINT)."""
    services = set((device.get("mdns") or {}).get("services") or [])
    ports = set(device.get("open") or [])
    by_words = catalog.kind_by_words(_words(device))
    if device["ip"] == router or {"airport", "acp-sync"} & services:
        return "network", INFRA
    if services & PRINTS:
        return "devices", INFRA
    if by_words in PART:
        return by_words, INFRA
    if NETWORK_MODELS.search(_words(device)):
        return "network", INFRA
    if 8006 in ports or 9090 in ports or "nut" in services or ("smb" in services and ports & SECURE):
        return "servers", INFRA
    if 554 in ports:
        return "home", INFRA
    if 8123 in ports:
        return "home", INFRA
    if services & USED:
        return "devices", ENDPOINT
    if 22 in ports:
        return "servers", INFRA
    return ("devices", INFRA) if device.get("web") else ("devices", ENDPOINT)


def admin_page(device: dict, level: str = INFRA) -> str:
    """Where its own page is: one that says what it is first, and a secure one
    before a plain one. Something people use has a page only if it says what it
    is: the rest of its ports are for its own apps, such as AirPlay."""
    pages = [page for page in device.get("web") or [] if level == INFRA or page["title"]]
    pages = sorted(pages, key=lambda page: (not page["title"], page["port"] not in SECURE))
    if not pages:
        return ""
    page = pages[0]
    default = (page["scheme"], page["port"]) in (("http", 80), ("https", 443))
    return f"{page['scheme']}://{device['ip']}" + ("" if default else f":{page['port']}")


def _logos(device: dict) -> list[str]:
    said = catalog.slug(_words(device)).split("-")
    found = {*said, *("-".join(pair) for pair in zip(said, said[1:], strict=False))}
    return sorted(found & LOGOS)


def as_app(device: dict, router: str) -> dict:
    kind, level = kind_of(device, router)
    model = (device.get("ssdp") or {}).get("modelName") or (device.get("mdns") or {}).get("txt", {}).get(
        "ty", ""
    )
    name = name_of(device)
    return {
        "key": f"d:{device.get('mac') or device['ip']}",
        "source": "device",
        "name": name,
        "href": admin_page(device, level),
        "icon": "",
        "description": model if model and model.lower() not in name.lower() else "",
        "abbr": "",
        "category": kind,
        "typed": "device",
        "level": level,
        "ip": device["ip"],
        "mac": device.get("mac", ""),
        "machine": "",
        "slugs": [*_logos(device), catalog.slug(name)],
        "names": [catalog.slug(name)],
        "background": False,
    }


def _same(app: dict, device: dict) -> bool:
    """Whether an app already shown is this device: at its address, or, with no
    address, of its name."""
    if app.get("href"):
        return _host(app["href"]) == device["ip"]
    return catalog.slug(app["name"]) == catalog.slug(device["name"])


def shown(found: dict, detail: str, merged: list[dict], hosts: set[str]) -> list[dict]:
    """found: {key: {"device", "router", "up"}} as kept. The devices that are not
    a machine Tiles asks or an app already shown, each hidden at first when the
    detail chosen leaves out its level. An app that is one of them learns from
    it: its admin page, if it had no address, and what kind of thing it is, if
    that was only a guess. Changes merged."""
    apps = []
    for each in found.values():
        device = as_app(each["device"], each.get("router", ""))
        if device["ip"] in hosts:
            continue
        same = next((app for app in merged if app["source"] != "container" and _same(app, device)), None)
        if same is not None:
            same["href"] = same.get("href") or device["href"]
            if same.get("typed") not in ("label", "catalog"):
                same["category"], same["typed"] = device["category"], "device"
            continue
        needed = DETAIL.index(INFRA if device["level"] == INFRA else "everything")
        device["background"] = DETAIL.index(detail) < needed
        device["up"] = each.get("up", True)
        apps.append(device)
    return apps


def _host(href: str) -> str:
    found = re.match(r"[a-z]+://\[?([^/:\]]+)", str(href))
    return found.group(1) if found else ""
