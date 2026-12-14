"""What can be changed about the Dynamic Dashboard from the page: its machines,
each view's sections, what is said of an app, and what is decided in the tank."""

from dynamic import choices, layouts, machines, sections, view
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
    if machine["discover"] and not (before or {}).get("discover"):
        dyn.found_at = 0.0  # it looks around at once, not in ten minutes
    machine["name"] = machine["name"] or found["host"]["name"] or machine["address"] or "Machine"
    with dyn.lock:
        listed = dyn.get("machines", [])
        at = next((i for i, each in enumerate(listed) if each["id"] == machine["id"]), len(listed))
        dyn.kept.set(machines=[*listed[:at], machine, *listed[at + 1 :]])
        # A Machine view that was changed gets a section for it all the same.
        views = dyn.get("views", {})
        if "machine" in views:
            dyn.kept.set(views={**views, "machine": layouts.with_machine(views["machine"], machine)})
    dyn.round()


def remove_machine(dyn, ident: str):
    with dyn.lock:
        dyn.kept.set(machines=[each for each in dyn.get("machines", []) if each["id"] != ident])
    dyn.round()


def _view(body: dict) -> str:
    if body.get("view") not in sections.VIEWS:
        raise ValueError("That isn't one of the views.")
    return body["view"]


def save_sections(dyn, body: dict):
    """One view's sections as the setup has them; or that view as it starts, with
    nothing put anywhere in it; or with a section for each type in its bin.
    Raises ValueError."""
    which = _view(body)
    with dyn.lock:
        kept = dyn.get("views", {})
        if body.get("reset"):
            kept.pop(which, None)
            overrides = {key: _unplaced(said, which) for key, said in dyn.get("overrides", {}).items()}
            dyn.kept.set(views=kept, overrides={key: said for key, said in overrides.items() if said})
            return
        if body.get("add") == "types":
            apps = dyn.model(everything=True)["apps"]
            kinds = {app["category"] for app in apps if view.on(app) and app["place"][which] == sections.BIN}
            found = layouts.with_types(dyn.views()[which], kinds)
        else:
            found = body.get("sections")
        dyn.kept.set(views={**kept, which: sections.cleaned(found)})


def sort_homepage(dyn, body: dict):
    """Whether what is only in Homepage's files goes to a section by itself. What
    was put somewhere by hand stays there either way."""
    with dyn.lock:
        dyn.kept.set(homepage_sorted=bool(body.get("sorted")))


def _unplaced(said: dict, which: str) -> dict:
    place = {view: ident for view, ident in said.get("place", {}).items() if view != which}
    return {
        **{key: value for key, value in said.items() if key != "place"},
        **({"place": place} if place else {}),
    }


def _put(overrides: dict, key: str, said: dict) -> dict:
    return {**overrides, key: said} if said else {k: v for k, v in overrides.items() if k != key}


def _settled(said: dict, app: dict) -> dict:
    """Without what the app would be anyway: put where it would go by itself, or
    shown or hidden as it would be."""
    place = {
        view: ident for view, ident in said.get("place", {}).items() if ident != app["auto"]["place"][view]
    }
    rest = {key: value for key, value in said.items() if key != "place"}
    if rest.get("hidden") == app["auto"]["hidden"]:
        rest.pop("hidden")
    return {**rest, **({"place": place} if place else {})}


def say(dyn, choice: dict):
    """What someone says an app is, or several: {"apps": [choice, ...]}. A place
    of "" in a view lets an app go where it would by itself. Raises ValueError."""
    with dyn.lock:
        found = {app["key"]: app for app in dyn.model(everything=True)["apps"]}
        overrides, views = dyn.get("overrides", {}), dyn.views()
        for each in choice["apps"] if isinstance(choice.get("apps"), list) else [choice]:
            key = str((each if isinstance(each, dict) else {}).get("key") or "")
            if key not in found:
                raise ValueError("That app is no longer there. Reload the page.")
            said = choices.override(each, overrides.get(key, {}), views)
            overrides = _put(overrides, key, _settled(said, found[key]))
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
    """Raises ValueError. Another language model is asked afresh."""
    with dyn.lock:
        before = dyn.options()
        now = {**dyn.get("options", {}), **choices.options(choice)}
        dyn.kept.set(options=now)
        if any(now.get(key, before[key]) != before[key] for key in ("ai_provider", "ai_url", "ai_model")):
            dyn.kept.set(advised=None, advised_pairs=None)
            dyn.adviser.reset()


def set_ai_key(dyn, body: dict):
    """The key for the language model, kept in DATA_DIR and never shown again. Raises ValueError."""
    key = str(body.get("key") or "").strip()
    if len(key) > 400 or any(ch.isspace() for ch in key):
        raise ValueError("That doesn't look like an API key.")
    with dyn.lock:
        dyn.kept.set(ai_key=key or None, advised=None, advised_pairs=None)
        dyn.adviser.reset()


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
    """Everything the setup shows: the machines, every app, and each view's sections."""
    with dyn.lock:
        return {**dyn.model(everything=True), "docker": dyn.docker.available}
