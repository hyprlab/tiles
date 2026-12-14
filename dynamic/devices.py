"""The devices found on the network (discover.py) as apps on the dashboard: what
each is called, what kind of thing it is, and its admin page if it has one. A
device is part of the network ("infrastructure": routers, access points,
servers, printers, cameras) or something people use ("endpoint": phones, TVs,
speakers, computers); how much of that is shown is a choice. One that is a
machine Tiles asks, or is already in services.yaml, is not shown twice."""

import re

from dynamic import catalog, matching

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
    r"\b(c?re\d{3}|eap\d{3}|ax\d{3,4}|archer|deco|rt-[a-z]{2}\d+|tl-[a-z]+\d+|uap|usw|udm)", re.I
)
HOMEKIT = {"hap", "homekit", "matter", "matterc", "esphomelib", "hue"}  # smart-home accessories
# What a name or a title says that isn't what the thing is: "Gateway", "pfSense - Login".
GENERIC = {"gateway", "router", "localhost", "host", "device", "unknown"}
SIGN_IN = re.compile(
    r"\s*[-|:\u00b7]\s*(log ?in|sign ?in|login page|remote ui)\b.*$|^(log ?in|sign ?in|remote ui)\s*[-|:]\s*",
    re.I,
)
PLAIN_TITLES = {"", "login", "log in", "sign in", "opening...", "loading...", "index", "home", "welcome"}


def _clean(name: str) -> str:
    name = " ".join(str(name or "").replace("_", " ").split())
    return name[:1].upper() + name[1:] if name.islower() else name


def _short(named: str) -> str:
    """ "houston.kepler.lan" -> "Houston"; nothing for "gateway.lan"."""
    first = named.split(".")[0] if named and not named[0].isdigit() else ""
    # "_gateway" is a name systemd's resolver makes up for the router.
    return "" if first.startswith("_") or first.lower() in GENERIC else _clean(first)


def _title(device: dict) -> str:
    """What its page calls it, without asking to sign in: "pfSense - Login" -> "pfSense"."""
    titles = (SIGN_IN.sub("", SIGN_IN.sub("", page["title"])).strip() for page in device.get("web", []))
    return next((title for title in titles if title.lower() not in PLAIN_TITLES), "")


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


# What it is, by what it says and what answers, the first that fits: (test, type, level).
# A test is given (its services, its open ports, the type its words say, whether it is the router).
RULES = (
    (lambda s, p, w, gw: gw or bool({"airport", "acp-sync"} & s), "network", INFRA),
    (lambda s, p, w, gw: bool(s & PRINTS), "devices", INFRA),
    (lambda s, p, w, gw: w in PART, None, INFRA),  # the type its words say
    (lambda s, p, w, gw: w == "model", "network", INFRA),
    (
        lambda s, p, w, gw: bool({8006, 9090} & p) or "nut" in s or ("smb" in s and bool(p & SECURE)),
        "servers",
        INFRA,
    ),
    (lambda s, p, w, gw: bool({554, 8123} & p), "home", INFRA),
    (lambda s, p, w, gw: bool(s & USED), "devices", ENDPOINT),
    (lambda s, p, w, gw: bool(s & HOMEKIT), "home", ENDPOINT),
    (lambda s, p, w, gw: 22 in p, "servers", INFRA),
)


def kind_of(device: dict, router: str) -> tuple[str, str]:
    """(its type, INFRA or ENDPOINT)."""
    services = set((device.get("mdns") or {}).get("services") or [])
    ports = set(device.get("open") or [])
    said = _words(device)
    words = catalog.kind_by_words(said)
    if words not in PART and NETWORK_MODELS.search(said):
        words = "model"
    for test, kind, level in RULES:
        if test(services, ports, words, device["ip"] == router):
            return kind or words, level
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


def known_as(device: dict, app: dict) -> dict:
    """What a device can be told by, for matching.py: where it is, what it is
    called, what its pages say, and the logos its words name. app: as_app()."""
    mdns, ssdp = device.get("mdns") or {}, device.get("ssdp") or {}
    said = [
        mdns.get("txt", {}).get("fn"),
        ssdp.get("friendlyName"),
        ssdp.get("modelName"),
        *mdns.get("names", []),
    ]
    called = [each for each in said if each and not ID_LIKE.fullmatch(each.strip())]
    names = {catalog.slug(each) for each in [*called, _short(device.get("named", ""))] if each}
    named = str(device.get("named") or "").lower()
    return {
        "key": app["key"],
        "ip": device["ip"],
        "hosts": {device["ip"], named, named.split(".")[0]} - {""},
        "ports": {page["port"] for page in device.get("web", [])},
        "names": names,
        "titles": {catalog.slug(_title(device))} - {""},
        "words": matching.words(names),
        "logos": set(_logos(device)),
    }


def _teach(entry: dict, device: dict):
    """An entry that is this device learns from it: its admin page, if it had no
    address, what kind of thing it is, if that was only a guess, and a logo."""
    entry["href"] = entry.get("href") or device["href"]
    if entry.get("typed") not in ("label", "catalog"):
        entry["category"], entry["typed"] = device["category"], "device"
    entry.update(ip=device["ip"], mac=device["mac"], level=device["level"])
    entry["slugs"] = [*entry.get("slugs", []), *(each for each in device["slugs"] if each in LOGOS)]


def shown(
    found: dict, detail: str, merged: list[dict], hosts: set[str], told: dict | None = None
) -> list[dict]:
    """found: {key: {"device", "router", "up"}} as kept. The devices that are not
    a machine Tiles asks or an entry already shown, each hidden at first when the
    detail chosen leaves out its level. told: {device key: entry key} a language
    model paired. Changes the entries that are devices (_teach)."""
    near = [each for each in found.values() if each["device"]["ip"] not in hosts]
    made = [as_app(each["device"], each.get("router", "")) for each in near]
    entries = [app for app in merged if app["source"] in ("services", "bookmarks")]
    both = list(zip(near, made, strict=True))
    paired = matching.pairs(entries, [known_as(each["device"], app) for each, app in both], told)
    apps = []
    for n, (each, device) in enumerate(both):
        if n in paired:
            _teach(paired[n], device)
            continue
        needed = DETAIL.index(INFRA if device["level"] == INFRA else "everything")
        device["background"] = DETAIL.index(detail) < needed
        device["up"] = each.get("up", True)
        apps.append(device)
    return apps
