"""What can be changed about the Dynamic Dashboard from the page: its machines,
its sections, what is said of an app, and what is decided in the tank."""

from dynamic import choices, machines, sections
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
    """The sections as the setup has them, or one of the ways to start. Raises ValueError."""
    with dyn.lock:
        preset = body.get("preset")
        if body.get("add") == "types":
            found = sections.by_type(dyn.sections(), dyn.model(everything=True)["apps"])
        elif preset:
            found = sections.presets(dyn.model(everything=True)["apps"], dyn.get("machines", [])).get(preset)
            if found is None:
                raise ValueError("That isn't one of the ways to lay it out.")
        else:
            found = sections.cleaned(body.get("sections"))
        dyn.kept.set(sections=found)


def _elsewhere(app: dict, kept: list[dict], leaving: str) -> str:
    """The section for an app taken out of one: where it goes by itself, or, if
    that is the one it leaves, the next that fits after it ("" for by itself)."""
    if app["auto"]["section"] != leaving:
        return ""
    return sections.place({**app, **app["auto"]}, [each for each in kept if each["id"] != leaving])


def say(dyn, choice: dict):
    """What someone says an app is. leave: the id of a section to take it out of.
    Raises ValueError."""
    with dyn.lock:
        key = str(choice.get("key") or "")
        found = {app["key"]: app for app in dyn.model(everything=True)["apps"]}
        if key not in found:
            raise ValueError("That app is no longer there. Reload the page.")
        if choice.get("leave"):
            choice = {**choice, "section": _elsewhere(found[key], dyn.sections(), str(choice["leave"]))}
        overrides = dyn.get("overrides", {})
        said = choices.override(choice, overrides.get(key, {}), dyn.sections())
        overrides = {**overrides, key: said} if said else {k: v for k, v in overrides.items() if k != key}
        dyn.kept.set(overrides=overrides)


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
            "presets": sections.presets(found["apps"], dyn.get("machines", [])),
            "docker": dyn.docker.available,
        }
