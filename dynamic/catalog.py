"""What is known about the apps people run: what each is called, what it is
for, where its page usually is, and its icon. The list is catalog.json; an app
that isn't in it is still shown, under its container's name."""

import json
import os
import re
from functools import cache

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


def known(slugs: list[str]) -> dict | None:
    """The first of these the catalog has: {"slug", "name", "category", "port", "icon"}."""
    catalog = _catalog()
    for wanted in slugs:
        key = catalog["aliases"].get(wanted, wanted)
        if key in catalog["apps"]:
            name, category, port, icon = (*catalog["apps"][key], None, None)[:4]
            return {"slug": key, "name": name, "category": category, "port": port, "icon": icon or key}
    return None
