"""The Dynamic Dashboard as the page is given it: every app with what is shown
for it, where that came from, and the section it is in in each view."""

from collections import Counter
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from dynamic import alike
from dynamic import sections as placing
from dynamic.sections import BIN, VIEWS

SAID = ("name", "href", "icon", "description", "category")
NO_WORD = {"up": None, "text": ""}


@dataclass
class Told:
    """What a round left behind, and what has been chosen."""

    known: dict
    overrides: dict
    looked: dict
    views: dict  # view -> its sections
    machines: dict  # id -> machine
    live: dict = field(default_factory=dict)
    heard: dict = field(default_factory=dict)
    answers: dict = field(default_factory=dict)
    library: object = lambda slugs: ""
    # Whether what is only in Homepage's files goes to a section by itself, or
    # waits to be put in one.
    homepage_sorted: bool = True
    # What each app is alike in, and per view the apps put somewhere by hand,
    # which those that nothing takes follow.
    traits: dict = field(default_factory=dict)
    examples: dict = field(default_factory=dict)


def _placed(app: dict, told: Told, put: dict, by_itself: bool) -> dict:
    """{view: section} for an app, with put: {view: where it was put by hand}."""
    found = {}
    for view in VIEWS:
        here = placing.place(app, view, told.views[view], put.get(view, ""), by_itself)
        if here == BIN and by_itself and not put.get(view) and app["key"] in told.traits:
            here = alike.likeliest(told.traits[app["key"]], told.examples.get(view, []))
        found[view] = here
    return found


def _state(app: dict, entry: dict, told: Told) -> dict:
    key = app["key"]
    if app["source"] == "device":
        return (
            {"up": True, "text": "On the network"}
            if app.get("up", True)
            else {"up": False, "text": "Not seen"}
        )
    if not key.startswith("c:"):
        return told.answers.get(key, NO_WORD) if app["source"] == "services" else NO_WORD
    if "gone" in entry:
        return {"up": False, "text": "Missing"}
    heard = told.heard.get(app["machine"])
    if not heard or not heard["ok"]:
        # Not asked yet since Tiles started, or asked and silent.
        return {"up": None, "text": "No word" if heard else ""}
    now = told.live.get(key)
    return {"up": now["up"], "text": now["text"]} if now else NO_WORD


def shown(app: dict, told: Told) -> dict:
    """One app. auto: what it would be with nothing said about it; pinned: what
    was said."""
    key = app["key"]
    entry = told.known.get(key, {})
    pinned = told.overrides.get(key, {})
    found = app["icon"] or told.library(app.get("slugs", [])) or told.looked.get(key, {}).get("icon", "")
    auto = {**{each: app.get(each, "") for each in SAID}, "icon": found}
    said = {**auto, **{each: pinned[each] for each in SAID if pinned.get(each)}}
    put = pinned.get("place", {})
    by_itself = told.homepage_sorted or app["source"] == "container"
    auto["place"] = _placed({**app, **said}, told, {}, by_itself)
    auto["hidden"] = bool(app.get("background", False))
    static = app.get("static") or (
        None
        if app["source"] in ("container", "device")
        else {"kind": app["source"], "group": app["group"], "name": app["name"]}
    )
    return {
        "key": key,
        "source": app["source"],
        **said,
        "abbr": app.get("abbr", ""),
        "machine": app.get("machine", ""),
        "where": told.machines.get(app.get("machine"), {}).get("name", ""),
        "container": app.get("container", "") if key.startswith("c:") else "",
        "image": app.get("image", ""),
        # A device on the network, or an entry that is one: its address and how much of the network it is.
        **({"ip": app["ip"], "mac": app["mac"], "level": app["level"]} if app.get("level") else {}),
        # How its type was told: by a label, the catalog or its address it is sure.
        "typed": app.get("typed", ""),
        "place": _placed({**app, **said}, told, put, by_itself),
        "hidden": bool(pinned.get("hidden", auto["hidden"])),
        "held": bool(entry.get("held")),
        "missing": "gone" in entry,
        "state": _state(app, entry, told),
        "static": static,
        "auto": auto,
        "pinned": pinned,
    }


def told_apart(apps: list[dict]) -> list[dict]:
    """Apps of the same name, such as one app on two machines, each with where it
    is: "Ghost on nas", or, off any machine, "at" its address. What someone named
    an app is left as they wrote it."""
    names = Counter(app["name"].lower() for app in apps if not app["hidden"])
    for app in apps:
        if names[app["name"].lower()] < 2 or app["pinned"].get("name"):
            continue
        where = app["where"] if app["where"] != "This machine" else "this machine"
        host = urlsplit(app["href"]).hostname if app["href"] else ""
        if where:
            app["name"] = f"{app['name']} on {where}"
        elif host:
            app["name"] = f"{app['name']} at {host}"
    return apps


def on(app: dict) -> bool:
    """Whether it can be on the dashboard: not hidden, and not waiting to be added."""
    return not app["hidden"] and not app["held"]


def laid_out(apps: list[dict], sections: list[dict], view: str) -> list[dict]:
    """A view's sections in their order, each with its apps on the dashboard."""
    shown_now = sorted((app for app in apps if on(app)), key=lambda app: app["name"].lower())
    return [
        {
            "id": each["id"],
            "name": each["name"],
            "apps": [app for app in shown_now if app["place"][view] == each["id"]],
        }
        for each in sections
    ]


def binned(apps: list[dict]) -> set[str]:
    """The apps that could be on the dashboard but are in the bin of a view."""
    return {app["key"] for app in apps if on(app) and BIN in app["place"].values()}


def machines_shown(machines: list[dict], heard: dict, around: dict | None = None) -> list[dict]:
    """The machines without their tokens, how each last answered, and whether it
    looks around its network and how that went."""
    return [
        {
            **{key: machine.get(key, "") for key in ("id", "name", "url", "address")},
            **{"ok": None, "error": "", "count": 0, **heard.get(machine["id"], {})},
            "discover": bool(machine.get("discover")),
            "around": (around or {}).get(machine["id"]),
        }
        for machine in machines
    ]
