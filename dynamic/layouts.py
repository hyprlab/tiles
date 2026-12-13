"""How each view starts, and the sections added to one afterwards."""

from dynamic import catalog
from dynamic.sections import ELSEWHERE, section


def defaults(view: str, apps: list[dict], machines: list[dict]) -> list[dict]:
    """A view as it is until it is changed. The Type view has a section for each
    type the apps have, in the catalog's order; the Machine view one for each
    machine, and one for what is on none of them. Their ids follow from what they
    take, so they stay the same while they follow what is found."""
    if view == "type":
        used = {app.get("category") for app in apps}
        return [
            section(each["name"], [each["id"]], f"type-{each['id']}")
            for each in catalog.categories()
            if each["id"] in used
        ]
    hosts = [section(each["name"], [each["id"]], f"machine-{each['id']}") for each in machines]
    return [*hosts, section("Elsewhere", [ELSEWHERE], "machine-none")]


def with_types(sections: list[dict], kinds: set[str]) -> list[dict]:
    """A section for each of these types, in the catalog's order. A section
    already of that type's name takes the type too."""
    result = [{**each, "takes": list(each["takes"])} for each in sections]
    for kind in (each for each in catalog.categories() if each["id"] in kinds):
        same = next((each for each in result if each["name"].lower() == kind["name"].lower()), None)
        if same is None:
            result.append(section(kind["name"], [kind["id"]]))
        elif kind["id"] not in same["takes"]:
            same["takes"].append(kind["id"])
    return result


def with_machine(sections: list[dict], machine: dict) -> list[dict]:
    """A section for a machine just added, unless one takes it already; before
    Elsewhere, if that is there."""
    if any(machine["id"] in each["takes"] for each in sections):
        return sections
    at = next((i for i, each in enumerate(sections) if each["takes"] == [ELSEWHERE]), len(sections))
    return [*sections[:at], section(machine["name"], [machine["id"]]), *sections[at:]]
