"""What kind of app each is, when what it is known by doesn't say: what its own
page and its image say of it, whether it is one of its owner's own projects,
and what the apps it belongs with are, as found or as their owner said. Each
app also says how it was told, in "typed": a "label", the "catalog" or an
"address" are sure; "page", "own", "words" and "family" are guesses."""

import ipaddress
import re
from collections import Counter
from urllib.parse import urlsplit

from dynamic import catalog
from dynamic.advice import signature

OWN = "projects"
SURE = ("label", "catalog", "address", "device")
# Words that say nothing of which app it is, in a name or a page's title.
PLAIN = {
    *("the", "my", "on", "at", "get", "new", "old", "dev", "test", "demo", "prod", "staging", "beta"),
    *("web", "app", "home", "open", "simple", "docker", "server", "login", "sign", "in", "welcome"),
    *("dashboard", "index", "untitled", "page", "site"),
}
_WORD = re.compile(r"[a-z0-9]+")


def _words(text: str) -> list[str]:
    return _WORD.findall(str(text or "").lower())


def stem(name: str) -> str:
    """What a family of apps is named for: "TS Pro Backup" and "Tspro Test" -> tspro."""
    words = [word for word in _words(name) if word not in PLAIN]
    if not words:
        return ""
    found = words[0] if len(words[0]) >= 4 or len(words) == 1 else words[0] + words[1]
    return found if len(found) >= 4 else ""


def _same_name(app: dict) -> str:
    return "".join(_words(app["name"]))


def domain(href: str) -> str:
    """example.com, of https://plex.example.com: where apps are served by a name of
    their own. Nothing for an address in numbers, a name only on a network of
    one's own, or a port, which is a machine's name and not the app's."""
    try:
        found = urlsplit(str(href))
        host, port = (found.hostname or "").lower(), found.port
        ipaddress.ip_address(host)
        return ""
    except ValueError:
        if port or catalog.LOCAL_NAMES.fullmatch(host):
            return ""
        return ".".join(host.split(".")[-2:])


def _domain(app: dict) -> str:
    return domain(app.get("href", ""))


def _image(image: str) -> tuple[str, str]:
    """(whose, what) of an image: "ghcr.io/hyprlab/tiles:2" -> ("hyprlab", "tiles")."""
    parts = str(image).split("@")[0].split("/")
    parts[-1] = parts[-1].split(":")[0]
    if len(parts) > 1 and ("." in parts[0] or ":" in parts[0] or parts[0] == "localhost"):
        parts = parts[1:]
    return (parts[0] if len(parts) > 1 else "", parts[-1])


def _owned(apps: list[dict]) -> set[str]:
    """Who publishes images that nothing knows, two or more of them, and none that
    is known: someone's own, most likely the owner's."""
    mine, known = {}, set()
    for app in apps:
        if app["source"] != "container" or not app["image"]:
            continue
        whose, what = _image(app["image"])
        if app.get("typed") == "catalog":
            known.add(whose)
        elif whose:
            mine.setdefault(whose, set()).add(what)
    return {whose for whose, what in mine.items() if len(what) > 1 and whose not in known}


def _own(app: dict, owned: set[str]) -> str:
    """Built here, by Compose or by hand, or published by someone who publishes
    nothing known."""
    if app["source"] != "container" or re.fullmatch(r"(sha256:)?[0-9a-f]{12,64}", app["image"]):
        return ""
    whose, what = _image(app["image"])
    stack = app.get("stack") or ""
    built = bool(stack) and (what == stack or what.startswith((f"{stack}-", f"{stack}_")))
    return OWN if built or whose in owned or "/" not in app["image"] else ""


def _said(app: dict, looked: dict) -> dict:
    return (looked.get(app["key"]) or {}).get("page") or {}


def _by_page(app: dict, looked: dict) -> str:
    """An app the catalog knows, by the name its page or its image gives it."""
    for text in (app.get("about", {}).get("title"), _said(app, looked).get("name")):
        slugs = [each for each in catalog.entry_slugs(text or "", "") if each not in PLAIN]
        found = catalog.known(slugs)
        if found and found["category"] != catalog.BACKGROUND:
            return found["category"]
    return ""


def _strong(app: dict, looked: dict) -> str:
    return " ".join([app["name"], app.get("about", {}).get("title", ""), _said(app, looked).get("name", "")])


def _weak(app: dict, looked: dict) -> str:
    about = app.get("about", {}).get("description", "")
    return " ".join([app.get("description", ""), about, _said(app, looked).get("description", "")])


def _family(app: dict, apps: list[dict], key, said: dict) -> str:
    """The kind most of the others of its family are, as their owner said if so."""
    mine = key(app)
    if not mine:
        return ""
    kinds = Counter(
        said.get(each["key"]) or each["category"]
        for each in apps
        if each is not app and not each.get("background") and key(each) == mine
    )
    kinds.pop("", None)
    return kinds.most_common(1)[0][0] if kinds else ""


def _advised(app: dict, advised: dict) -> str:
    """What a language model said it is, when it was asked about the app as it is now."""
    said = advised.get(app["key"]) or {}
    return said.get("kind", "") if said.get("sig") == signature(app) else ""


def typed(apps: list[dict], looked: dict, said: dict, advised: dict | None = None) -> list[dict]:
    """Every app with the kind it is found to be, or "" when nothing says. said:
    {key: the kind its owner chose}, which its family goes by. Changes apps, and
    returns them."""
    for app in apps:
        # What was kept before apps said how they were typed came from the catalog.
        if app.get("typed", "catalog" if app.get("category") else "") not in SURE:
            app["category"], app["typed"] = "", ""
    owned = _owned(apps)
    steps = (
        ("page", lambda app: _by_page(app, looked)),
        ("own", lambda app: _own(app, owned)),
        ("family", lambda app: _family(app, apps, _same_name, said)),
        ("words", lambda app: catalog.kind_by_words(_strong(app, looked))),
        ("family", lambda app: _family(app, apps, lambda each: stem(each["name"]), said)),
        ("family", lambda app: _family(app, apps, _domain, said)),
        ("ai", lambda app: _advised(app, advised or {})),
        ("words", lambda app: catalog.kind_by_words(_weak(app, looked))),
    )
    for how, step in steps:
        for app in [each for each in apps if not each["category"] and not each.get("background")]:
            # Its family would only say back what its owner said of it.
            if how == "family" and said.get(app["key"]):
                continue
            kind = step(app)
            if kind:
                app["category"], app["typed"] = kind, how
    return apps
