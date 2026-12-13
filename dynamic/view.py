"""The Dynamic Dashboard as the page is given it: every app with what is shown
for it, where that came from, and the section it is in."""

from dataclasses import dataclass, field

from dynamic import sections as placing

SAID = ("name", "href", "icon", "description", "category")
NO_WORD = {"up": None, "text": ""}


@dataclass
class Told:
    """What a round left behind, and what has been chosen."""

    known: dict
    overrides: dict
    looked: dict
    sections: list
    machines: dict  # id -> machine
    live: dict = field(default_factory=dict)
    heard: dict = field(default_factory=dict)
    answers: dict = field(default_factory=dict)
    library: object = lambda slugs: ""


def _state(app: dict, entry: dict, told: Told) -> dict:
    key = app["key"]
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
    auto["section"] = placing.place({**app, **said}, told.sections)
    auto["hidden"] = bool(app.get("background", False))
    static = app.get("static") or (
        None if key.startswith("c:") else {"kind": app["source"], "group": app["group"], "name": app["name"]}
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
        "stack": app.get("stack", ""),
        "section": placing.place({**app, **said}, told.sections, pinned.get("section", "")),
        "hidden": bool(pinned.get("hidden", auto["hidden"])),
        "held": bool(entry.get("held")),
        "missing": "gone" in entry,
        "state": _state(app, entry, told),
        "static": static,
        "auto": auto,
        "pinned": pinned,
    }


def laid_out(apps: list[dict], sections: list[dict]) -> list[dict]:
    """The sections in their order, each with the apps that are on the dashboard."""
    on = sorted(
        (app for app in apps if not app["hidden"] and not app["held"]), key=lambda app: app["name"].lower()
    )
    return [
        {
            "id": each["id"],
            "name": each["name"],
            "manual": bool(each.get("manual")),
            "apps": [app for app in on if app["section"] == each["id"]],
        }
        for each in sections
    ]


def machines_shown(machines: list[dict], heard: dict) -> list[dict]:
    """The machines without their tokens, and how each last answered."""
    return [
        {
            **{key: machine.get(key, "") for key in ("id", "name", "url", "address")},
            **{"ok": None, "error": "", "count": 0, **heard.get(machine["id"], {})},
        }
        for machine in machines
    ]
