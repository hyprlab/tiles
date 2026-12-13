"""Which section each app goes in.

There are two kinds. An automatic section says what it holds: kinds of app,
machines, the groups of services.yaml and bookmarks.yaml, Compose stacks, or words
in a name; an app goes in the first that fits, from the top, and one that fits
none goes in the last, Other. A manual section holds only the apps someone put in
it, and putting one there takes it out of the automatic ones. Manual sections come
first. The ways to start, and Homepage's groups as manual sections, are layouts.py.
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
    """What the setup may keep, checked, the manual sections first and Other last.
    Raises ValueError."""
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
        manual = bool(each.get("manual")) and ident != OTHER
        match = each.get("match") if isinstance(each.get("match"), dict) and not manual else {}
        # One made for a type of app is called what the type is called.
        kind = str(each.get("type") or "") if not manual else ""
        kind = kind if catalog.category_name(kind) else ""
        result.append(
            {
                "id": ident[:40],
                "name": catalog.category_name(kind) or name,
                "manual": manual,
                "type": kind,
                "match": {rule: _texts(match.get(rule)) for rule in RULES},
            }
        )
    if OTHER not in taken:
        result.append(other())
    return sorted(result, key=lambda each: (not each["manual"], each["id"] == OTHER))


def manual_ids(sections: list[dict]) -> set[str]:
    return {each["id"] for each in sections if each.get("manual")}


def other() -> dict:
    return {"id": OTHER, "name": "Other", "manual": False, "type": "", "match": {rule: [] for rule in RULES}}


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
    """The id of the section an app is shown in: the manual section it was put in;
    the section its label names; else the first automatic one that fits."""
    if pinned in manual_ids(sections):
        return pinned
    hint = str(app.get("hint") or "").lower()
    named = next((section["id"] for section in sections if hint and section["name"].lower() == hint), None)
    rules = [section for section in sections if not section.get("manual")]
    return named or next((section["id"] for section in rules if fits(app, section["match"])), OTHER)


def section(name: str, manual: bool = False, kind: str = "", **match) -> dict:
    """A new section, with what it holds. kind: the type of app it is made for."""
    return {
        "id": secrets.token_hex(4),
        "name": name,
        "manual": manual,
        "type": kind,
        "match": {rule: match.get(rule, []) for rule in RULES},
    }
