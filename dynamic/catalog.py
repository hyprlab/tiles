"""What is known about the apps people run: what each is called, what it is
for, where its page usually is, and its icon. The list is catalog.json; an app
that isn't in it is still shown, under its container's name."""

import ipaddress
import json
import os
import re
from functools import cache
from urllib.parse import urlsplit

BACKGROUND = "infrastructure"
# Parts of an image's name that say nothing about what it is.
VAGUE = {"server", "app", "web", "api", "main", "core", "library", "linuxserver", "latest", "docker"}
_WORD = re.compile(r"[a-z0-9]+")


@cache
def _catalog() -> dict:
    with open(os.path.join(os.path.dirname(__file__), "catalog.json"), encoding="utf-8") as fh:
        return json.load(fh)


def categories() -> list[dict]:
    return [{"id": key, "name": name} for key, name in _catalog()["categories"]]


def category_name(key: str) -> str:
    return dict(_catalog()["categories"]).get(key, "")


def slug(text: str) -> str:
    """ "Home_Assistant.2" -> "home-assistant-2"."""
    return "-".join(_WORD.findall(str(text).lower()))


def image_slugs(image: str) -> list[str]:
    """ "lscr.io/linuxserver/plex:latest" -> ["plex"]; "vaultwarden/server" ->
    ["vaultwarden"]. Nothing for an image known only by its hash."""
    name = image.split("@")[0]
    if re.fullmatch(r"(sha256:)?[0-9a-f]{12,64}", name):
        return []
    parts = name.split("/")
    parts[-1] = parts[-1].split(":")[0]
    if "." in parts[0] or ":" in parts[0]:  # a registry's address
        parts = parts[1:]
    return [found for found in (slug(part) for part in reversed(parts[-2:])) if found and found not in VAGUE]


ICON_NAME = re.compile(r"(?:sh-|si-)?([a-z0-9-]+?)(?:-#[0-9a-f]{3,8})?(?:\.(?:svg|png|webp))?", re.I)


def entry_slugs(name: str, icon: str) -> list[str]:
    """What an entry in services.yaml may be known by, surest first: its whole
    name, the logo its icon names, and the first words of its name
    ("Portainer on Haswell" -> portainer). Icons by URL or path say nothing."""
    words = _WORD.findall(str(name).lower())
    found = [slug(name)]
    icon = str(icon or "").strip()
    picked = ICON_NAME.fullmatch(icon) if icon and not icon.lower().startswith("mdi-") else None
    if picked and "/" not in icon:
        found.append(slug(picked.group(1)))
    found += ["-".join(words[:n]) for n in range(len(words) - 1, 0, -1)]
    return [each for each in dict.fromkeys(found) if each]


# Names that are only ever on a network of one's own.
LOCAL_NAMES = re.compile(r"[^.]+|.+\.(lan|local|home|internal|arpa|localdomain|home\.arpa|test)", re.I)


def kind_by_words(text: str) -> str:
    """The kind of thing some words say it is: "ASUS WiFi AP" -> network. The kind
    with the most of its words in them, the first listed of those that tie."""
    said = _WORD.findall(str(text).lower())
    found = {*said, *("-".join(pair) for pair in zip(said, said[1:], strict=False))}
    counts = [(len(found & set(words)), kind) for kind, words in _catalog()["words"].items()]
    best = max((count for count, _ in counts), default=0)
    return next((kind for count, kind in counts if count == best), "") if best else ""


def kind_by_address(href: str) -> str:
    """ "web" for an address on the internet, by its number or its name; nothing
    is looked up, so it costs nothing to ask."""
    try:
        host = urlsplit(str(href)).hostname or ""
    except ValueError:
        return ""
    if not host:
        return ""
    try:
        return "web" if ipaddress.ip_address(host).is_global else ""
    except ValueError:
        return "" if LOCAL_NAMES.fullmatch(host) else "web"


def known(slugs: list[str]) -> dict | None:
    """The first of these the catalog has: {"slug", "name", "category", "port", "icon"}."""
    catalog = _catalog()
    for wanted in slugs:
        key = catalog["aliases"].get(wanted, wanted)
        if key in catalog["apps"]:
            name, category, port, icon = (*catalog["apps"][key], None, None)[:4]
            return {"slug": key, "name": name, "category": category, "port": port, "icon": icon or key}
    return None
