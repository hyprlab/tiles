"""The ways to start: automatic sections by type or by machine, sections by type
for what is left in Other, and Homepage's groups as manual sections."""

from dynamic import catalog
from dynamic.sections import OTHER, manual_ids, other, section


def _groups(apps: list[dict]) -> list[str]:
    """The files' groups, in their order, that hold one of these apps."""
    found = ((app.get("static") or {}).get("group") for app in apps)
    return list(dict.fromkeys(group for group in found if group))


def presets(apps: list[dict], machines: list[dict], kept: list[dict] = ()) -> dict:
    """Two ways to lay the automatic sections out: by type, and by the machine the
    apps are on. apps: as the page is given them (view.py). Either way, what fits
    none of them, such as an entry of no known type, or a website or a host with no
    connector by machine, is in Unassigned, which takes whatever fits nowhere. What was
    put in one of the manual sections of kept makes no section here."""
    manual = manual_ids(kept)
    shown = [app for app in apps if not app.get("hidden") and app.get("section") not in manual]
    used = {app.get("category") for app in shown}
    running = {app.get("machine") for app in shown}
    types = [
        section(each["name"], kind=each["id"], categories=[each["id"]])
        for each in catalog.categories()
        if each["id"] in used
    ]
    hosts = [section(each["name"], machines=[each["id"]]) for each in machines if each["id"] in running]
    return {
        "purpose": [*types, other()],
        "machine": [*hosts, other()],
    }


def laid_out(kept: list[dict], automatic: list[dict]) -> list[dict]:
    """The manual sections as they are, with these automatic ones in place of the rest."""
    return [*(each for each in kept if each.get("manual")), *automatic]


def by_type(kept: list[dict], apps: list[dict]) -> list[dict]:
    """Automatic sections for what is in Other and has a type. A section already
    of that type's name takes the type too, and holds both what was put in it and
    what comes by itself; otherwise a new one goes in before Other."""
    result = [{**each, "match": {**each["match"]}} for each in kept]
    waiting = {app.get("category") for app in apps if app["section"] == OTHER and not app.get("hidden")}
    for kind in (each for each in catalog.categories() if each["id"] in waiting):
        automatic = (each for each in result if not each.get("manual"))
        same = next((each for each in automatic if each["name"].lower() == kind["name"].lower()), None)
        if same is None:
            at = next((i for i, each in enumerate(result) if each["id"] == OTHER), len(result))
            result.insert(at, section(kind["name"], kind=kind["id"], categories=[kind["id"]]))
        elif kind["id"] not in same["match"]["categories"]:
            same["match"]["categories"] = [*same["match"]["categories"], kind["id"]]
    return result


def from_homepage(kept: list[dict], apps: list[dict]) -> tuple[list[dict], dict]:
    """Homepage's groups as manual sections, and each entry put in its group's:
    (the sections, {app key: section id}). A manual section of a group's name
    already there is used again."""
    result = [dict(each) for each in kept]
    shown = [app for app in apps if not app.get("hidden") and app.get("static")]
    put = {}
    for name in _groups(shown):
        manual = (each for each in result if each.get("manual"))
        same = next((each for each in manual if each["name"].lower() == name.lower()), None)
        if same is None:
            same = section(name, manual=True)
            at = next((i for i, each in enumerate(result) if not each.get("manual")), len(result))
            result.insert(at, same)
        put.update({app["key"]: same["id"] for app in shown if app["static"]["group"] == name})
    return result, put
