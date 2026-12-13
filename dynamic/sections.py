"""Which section each app goes in, in each of the dashboard's two views.

The Type view has sections for kinds of app, and the Machine view one for each
machine. A section takes the types, or the machines, ticked in it, and any app
someone put in it; an app goes in the first that takes it, from the top. One that
none takes waits in the bin, off the dashboard, until it is put somewhere. Each
view has its own sections, and where an app was put in one says nothing of the
other. How a view starts, and what is added to it later, is layouts.py.
"""

import secrets

VIEWS = ("type", "machine")
BIN = "bin"
ELSEWHERE = "none"  # what the Machine view takes for an app on no machine
MAX_SECTIONS = 40


def _texts(found, limit=60) -> list[str]:
    return [
        str(each).strip()[:120] for each in (found if isinstance(found, list) else []) if str(each).strip()
    ][:limit]


def cleaned(sections) -> list[dict]:
    """A view's sections as the setup may keep them, checked. Raises ValueError."""
    if not isinstance(sections, list) or len(sections) > MAX_SECTIONS:
        raise ValueError("That is not a list of sections this can keep.")
    result, taken = [], set()
    for each in sections:
        each = each if isinstance(each, dict) else {}
        name = str(each.get("name") or "").strip()[:80]
        ident = str(each.get("id") or "")[:40] or secrets.token_hex(4)
        if not name:
            raise ValueError("Every section needs a name.")
        if ident in taken or ident == BIN:
            raise ValueError("Two sections can't be the same one.")
        taken.add(ident)
        result.append({"id": ident, "name": name, "takes": _texts(each.get("takes"))})
    return result


def section(name: str, takes: list[str], ident: str = "") -> dict:
    return {"id": ident or secrets.token_hex(4), "name": name, "takes": list(takes)}


def taken_by(app: dict, view: str) -> str:
    """What of an app the sections of a view go by: its type, or its machine."""
    if view == "type":
        return app.get("category") or ""
    return app.get("machine") or ELSEWHERE


def place(app: dict, view: str, sections: list[dict], said: str = "", by_itself: bool = True) -> str:
    """The id of the section an app is in, in one view, or BIN: where it was put;
    the section its label names; else the first that takes it. Not by_itself, it
    is only ever where it was put."""
    if said == BIN or said in {each["id"] for each in sections}:
        return said
    if not by_itself:
        return BIN
    hint = str(app.get("hint") or "").lower()
    named = next((each["id"] for each in sections if hint and each["name"].lower() == hint), None)
    value = taken_by(app, view)
    return named or next((each["id"] for each in sections if value and value in each["takes"]), BIN)
