"""What can be changed about the Dynamic Dashboard from the page: its machines,
its sections, what is said of an app, and what is decided in the tank."""

from dynamic import choices, layouts, machines, sections
from dynamic.tank import Tank
from dynamic.tank_words import described

NO_SOCKET = (
    "Docker's socket isn't mounted into Tiles, so this machine can't be asked. "
    "Add /var/run/docker.sock to its volumes."
)


def save_machine(dyn, choice: dict):
    """Add a machine, or change one, once it has answered. Raises ValueError or
    machines.Unreachable."""
    before = next((each for each in dyn.get("machines", []) if each["id"] == choice.get("id")), None)
    machine = machines.cleaned(choice, before)
    if machine["id"] == machines.LOCAL and not dyn.docker.available:
        raise ValueError(NO_SOCKET)
    found = machines.scan(machine, dyn.docker)
    machine["name"] = machine["name"] or found["host"]["name"] or machine["address"] or "Machine"
    with dyn.lock:
        listed = dyn.get("machines", [])
        at = next((i for i, each in enumerate(listed) if each["id"] == machine["id"]), len(listed))
        dyn.kept.set(machines=[*listed[:at], machine, *listed[at + 1 :]])
    dyn.round()


def remove_machine(dyn, ident: str):
    with dyn.lock:
        dyn.kept.set(machines=[each for each in dyn.get("machines", []) if each["id"] != ident])
    dyn.round()


def save_sections(dyn, body: dict):
    """The sections as the setup has them; or the automatic ones laid out a way
    to start; or sections by type added for what is in Other. Raises ValueError."""
    with dyn.lock:
        preset, kept = body.get("preset"), dyn.sections()
        if body.get("add") == "types":
            found = layouts.by_type(kept, dyn.model(everything=True)["apps"])
        elif preset:
            ways = layouts.presets(dyn.model(everything=True)["apps"], dyn.get("machines", []), kept)
            automatic = ways.get(preset)
            if automatic is None:
                raise ValueError("That isn't one of the ways to lay it out.")
            found = layouts.laid_out(kept, automatic)
        else:
            found = sections.cleaned(body.get("sections"))
        dyn.kept.set(sections=sections.cleaned(found))


def _put(overrides: dict, key: str, said: dict) -> dict:
    return {**overrides, key: said} if said else {k: v for k, v in overrides.items() if k != key}


def say(dyn, choice: dict):
    """What someone says an app is, or several: {"apps": [choice, ...]}. A section
    of "" sends an app back to the automatic ones. Raises ValueError."""
    with dyn.lock:
        known = {app["key"] for app in dyn.model(everything=True)["apps"]}
        overrides, kept = dyn.get("overrides", {}), dyn.sections()
        for each in choice["apps"] if isinstance(choice.get("apps"), list) else [choice]:
            key = str((each if isinstance(each, dict) else {}).get("key") or "")
            if key not in known:
                raise ValueError("That app is no longer there. Reload the page.")
            overrides = _put(overrides, key, choices.override(each, overrides.get(key, {}), kept))
        dyn.kept.set(overrides=overrides)


def import_homepage(dyn) -> dict:
    """Homepage's groups as manual sections, each entry moved into its own. Returns
    what puts it back as it was: {"sections", "apps": [{"key", "section"}]}."""
    with dyn.lock:
        kept, overrides = dyn.sections(), dyn.get("overrides", {})
        found, put = layouts.from_homepage(kept, dyn.model(everything=True)["apps"])
        before = [{"key": key, "section": overrides.get(key, {}).get("section", "")} for key in put]
        found = sections.cleaned(found)
        dyn.kept.set(sections=found)
        for key, ident in put.items():
            overrides = _put(
                overrides, key, choices.override({"section": ident}, overrides.get(key, {}), found)
            )
        dyn.kept.set(overrides=overrides)
        return {"sections": kept, "apps": before, "moved": len(put)}


def decide(dyn, ident: str, action: str) -> dict:
    """Settle something that waits in the tank. Raises ValueError."""
    with dyn.lock:
        tank = Tank(dyn.get("known", {}), dyn.get("tank", []), dyn.options(), dyn.clock())
        item = tank.decide(ident, action)
        overrides, looked = dyn.get("overrides", {}), dyn.get("looked", {})
        key = item["key"]
        if item["effect"] == "hide":
            overrides[key] = {**overrides.get(key, {}), "hidden": True}
        elif item["effect"] == "forget":
            overrides.pop(key, None)
            dyn.icons.forget(looked.pop(key, {}).get("icon", ""))
        dyn.kept.set(known=tank.known, tank=tank.items, overrides=overrides, looked=looked)
        return described(item)


def set_options(dyn, choice: dict):
    """Raises ValueError."""
    with dyn.lock:
        dyn.kept.set(options={**dyn.get("options", {}), **choices.options(choice)})


def tank_shown(dyn) -> dict:
    """What waits, oldest first, and what was done, newest first."""
    # What waits goes by the name its app has on the dashboard now.
    names = {app["key"]: app["name"] for app in dyn.model(everything=True)["apps"]}
    waits = lambda item: item["status"] == "waiting"  # noqa: E731
    found = dyn.get("tank", [])
    items = [
        described({**item, "name": names.get(item["key"], item["name"])} if waits(item) else item)
        for item in found
    ]
    return {
        "waiting": [item for item in items if item["waiting"]],
        "done": [item for item in reversed(items) if not item["waiting"]],
    }


def setup(dyn) -> dict:
    """Everything the setup shows: the machines, every app, and where to start."""
    with dyn.lock:
        found = dyn.model(everything=True)
        return {
            **found,
            "kept": dyn.sections(),
            "presets": layouts.presets(found["apps"], dyn.get("machines", []), dyn.sections()),
            "docker": dyn.docker.available,
        }
