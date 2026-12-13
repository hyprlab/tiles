"""Which section each app goes in.

A section says what it holds: kinds of app, machines, the groups of services.yaml
and bookmarks.yaml, Compose stacks, or words in a name. An app goes in the first
that fits, from the top; one that fits none goes in the last, which takes anything.
Someone may pin an app to a section, and that is the end of it.
"""

import secrets

from dynamic import catalog

OTHER = "other"
RULES = ("categories", "machines", "groups", "stacks", "words")
MAX_SECTIONS = 40


def _texts(found, limit=60) -> list[str]:
    return [
        str(each).strip()[:120] for each in (found if isinstance(found, list) else []) if str(each).strip()
    ][:limit]


def cleaned(sections) -> list[dict]:
    """What the setup may keep, checked. Raises ValueError."""
    if not isinstance(sections, list) or len(sections) > MAX_SECTIONS:
        raise ValueError("That is not a list of sections this can keep.")
    result, taken = [], set()
    for each in sections:
        each = each if isinstance(each, dict) else {}
        name = str(each.get("name") or "").strip()[:80]
        ident = str(each.get("id") or "") or secrets.token_hex(4)
        if not name:
            raise ValueError("Every section needs a name.")
        if ident in taken:
            raise ValueError("Two sections can't be the same one.")
        taken.add(ident)
        match = each.get("match") if isinstance(each.get("match"), dict) else {}
        result.append(
            {"id": ident[:40], "name": name, "match": {rule: _texts(match.get(rule)) for rule in RULES}}
        )
    if OTHER not in taken:
        result.append(other())
    return result


def other() -> dict:
    return {"id": OTHER, "name": "Other", "match": {rule: [] for rule in RULES}}


def _in_group(app: dict, match: dict) -> bool:
    group = (app.get("static") or app).get("group", "")
    return bool(group) and group.lower() in (each.lower() for each in match["groups"])


def fits(app: dict, match: dict) -> bool:
    words = f"{app['name']} {app.get('container', '')} {app.get('image', '')}".lower()
    return (
        app.get("category", "") in match["categories"]
        or app.get("machine") in match["machines"]
        or _in_group(app, match)
        or (bool(app.get("stack")) and app["stack"] in match["stacks"])
        or any(word.lower() in words for word in match["words"])
    )


def place(app: dict, sections: list[dict], pinned: str = "") -> str:
    """The id of the section an app is shown in: where someone put it; the section
    its label names; the one that takes its group from services.yaml or
    bookmarks.yaml, since that was put there by hand; else the first that fits."""
    ids = [section["id"] for section in sections]
    if pinned in ids:
        return pinned
    hint = str(app.get("hint") or "").lower()
    named = next((section["id"] for section in sections if hint and section["name"].lower() == hint), None)
    grouped = next((section["id"] for section in sections if _in_group(app, section["match"])), None)
    return (
        named
        or grouped
        or next((section["id"] for section in sections if fits(app, section["match"])), OTHER)
    )


def by_type(kept: list[dict], apps: list[dict]) -> list[dict]:
    """Automatic sections for what is in Other and has a type. A section already
    of that type's name takes the type too, and holds both what was put in it and
    what comes by itself; otherwise a new one goes in before Other."""
    result = [{**each, "match": {**each["match"]}} for each in kept]
    waiting = {app.get("category") for app in apps if app["section"] == OTHER and not app.get("hidden")}
    for kind in (each for each in catalog.categories() if each["id"] in waiting):
        same = next((each for each in result if each["name"].lower() == kind["name"].lower()), None)
        if same is None:
            at = next((i for i, each in enumerate(result) if each["id"] == OTHER), len(result))
            result.insert(at, _section(kind["name"], categories=[kind["id"]]))
        elif kind["id"] not in same["match"]["categories"]:
            same["match"]["categories"] = [*same["match"]["categories"], kind["id"]]
    return result


# ————— Somewhere to start —————


def _section(name: str, **match) -> dict:
    return {"id": secrets.token_hex(4), "name": name, "match": {rule: match.get(rule, []) for rule in RULES}}


def _groups(apps: list[dict], wanted=lambda app: True) -> list[str]:
    """The files' groups, in their order, that hold one of these apps."""
    return list(
        dict.fromkeys(
            group
            for app in apps
            if wanted(app)
            for group in [(app.get("static") or app).get("group")]
            if group
        )
    )


def _and_groups(sections: list[dict], names: list[str]) -> list[dict]:
    """With a section for each of the files' groups, or the one already of that name."""
    for name in names:
        same = next((each for each in sections if each["name"].lower() == name.lower()), None)
        if same:
            same["match"]["groups"].append(name)
        else:
            sections.append(_section(name, groups=[name]))
    return [*sections, other()]


def presets(apps: list[dict], machines: list[dict]) -> dict:
    """Three ways to lay the apps out, each a list of sections: by type, by the
    machine they are on, and as Homepage has them. apps: as the page is given them
    (view.py). By type, what has no known type stays in its group from
    services.yaml or bookmarks.yaml. By machine, what is on none of them, such as a
    website or a host with no connector, is in the last section, which takes
    whatever fits nowhere. As in Homepage, so is what is in neither file."""
    shown = [app for app in apps if not app.get("hidden")]
    used = {app.get("category") for app in shown}
    running = {app.get("machine") for app in shown}

    def purposes():
        return [
            _section(each["name"], categories=[each["id"]])
            for each in catalog.categories()
            if each["id"] in used
        ]

    hosts = [_section(each["name"], machines=[each["id"]]) for each in machines if each["id"] in running]
    return {
        "purpose": _and_groups(purposes(), _groups(shown, lambda app: not app.get("category"))),
        "machine": [*hosts, other()],
        "homepage": [*(_section(name, groups=[name]) for name in _groups(shown)), other()],
    }
