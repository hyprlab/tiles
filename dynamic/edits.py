"""What can be changed from the page: the machines, the options, which entry is
which container or device and whether it is kept up to date, what is ignored,
and what is decided in Notifications."""

from dynamic import choices, follow, machines
from dynamic.tank import SET_ASIDE, Tank, current
from dynamic.tank_words import described

NO_SOCKET = (
    "Docker's socket isn't mounted into Tiles, so this machine can't be asked. "
    "Add /var/run/docker.sock to its volumes."
)
NOT_IN_FILE = "That entry isn't in services.yaml as it was any more. Reload the page, and change it there."


def save_machine(dyn, choice: dict):
    """Add a machine, or change one, once it has answered. Raises ValueError or
    machines.Unreachable."""
    listed = dyn.get("machines", [])
    before = next((each for each in listed if each["id"] == choice.get("id")), None)
    # Connected again where one is kept: that one, so what was found there stays it.
    before = before or (None if choice.get("id") else machines.again(listed, choice))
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
    dyn.round()


def remove_machine(dyn, ident: str):
    with dyn.lock:
        dyn.kept.set(machines=[each for each in dyn.get("machines", []) if each["id"] != ident])
    dyn.round()


def set_options(dyn, choice: dict):
    """Raises ValueError."""
    with dyn.lock:
        dyn.kept.set(options={**dyn.get("options", {}), **choices.options(choice)})


def _found(dyn, key: str) -> dict:
    """Something found that no entry is. Raises ValueError."""
    found = next((app for app in dyn.paired().unplaced if app["key"] == key), None)
    if found is None:
        raise ValueError("That is in services.yaml already, or no longer there. Reload the page.")
    return found


def place(dyn, body: dict) -> dict:
    """An entry for something found, which the page puts in a group: what it is
    called, where, its icon, and the key it will have in the file. Nothing is kept
    until the page has written it (placed). Raises ValueError."""
    with dyn.lock:
        found = _found(dyn, str(body.get("key") or ""))
        now = follow.now_of(found, dyn.icons.from_library)
        taken = sum(1 for row in dyn.paired().rows if row["entry"]["name"] == found["name"])
        entry = f"s:services:{found['name']}" + (f"#{taken + 1}" if taken else "")
        said = {"href": found["href"], "icon": now["icon"], "description": found.get("description", "")}
        # A device by its address in numbers, for Homepage to say whether it answers.
        said["ping"] = now["ip"]
        config = {key: value for key, value in said.items() if value}
        return {"name": found["name"], "entry": entry, "config": config}


def placed(dyn, body: dict):
    """What place() offered is in the file now: that entry is what was found, and
    is kept up to date from now on. Raises ValueError."""
    entry = str(body.get("entry") or "")
    if not entry.startswith("s:services:"):
        raise ValueError("That isn't an entry of services.yaml. Reload the page.")
    with dyn.lock:
        paired = dyn.paired()
        everything = [*paired.unplaced, *(row["found"] for row in paired.rows if row["found"])]
        found = next((app for app in everything if app["key"] == str(body.get("key") or "")), None)
        if found is None:
            raise ValueError("That is no longer there. Reload the page.")
        now = follow.now_of(found, dyn.icons.from_library)
        dyn.kept.set(
            links={**dyn.get("links", {}), found["key"]: {"entry": entry, "keep": True, "seen": now}}
        )
        tank = Tank(dyn.get("known", {}), dyn.get("tank", []), dyn.options(), dyn.clock())
        tank.settle("found", found["key"], "placed")
        dyn.kept.set(tank=tank.items)


def _row(dyn, entry: str) -> dict:
    """An entry that is something found. Raises ValueError."""
    row = next((row for row in dyn.paired().rows if row["entry"]["key"] == entry), None)
    if row is None or row["found"] is None:
        raise ValueError("That entry isn't linked to anything found. Reload the page.")
    return row


def check(dyn, body: dict):
    """Whether Tiles visits an entry's address to see that it answers. Raises ValueError."""
    key = str(body.get("entry") or "")
    with dyn.lock:
        if not any(row["entry"]["key"] == key for row in dyn.paired().rows):
            raise ValueError("That entry isn't in services.yaml any more. Reload the page.")
        unchecked = dyn.unchecked() - {key} if body.get("check") else dyn.unchecked() | {key}
        dyn.kept.set(unchecked=sorted(unchecked))
        dyn.answers.pop(key, None)
        # Asked again at the next round, rather than in five minutes.
        dyn.asked_at, dyn.visited = float("-inf"), False


def keep(dyn, body: dict):
    """Whether an entry follows what it is. Raises ValueError."""
    with dyn.lock:
        row = _row(dyn, str(body.get("entry") or ""))
        links = dyn.get("links", {})
        link = links.get(row["found"]["key"], {})
        links[row["found"]["key"]] = {**link, "entry": row["entry"]["key"], "keep": bool(body.get("keep"))}
        dyn.kept.set(links=links)


def unlink(dyn, body: dict):
    """An entry isn't what it was taken to be. Raises ValueError."""
    with dyn.lock:
        row = _row(dyn, str(body.get("entry") or ""))
        links = dyn.get("links", {})
        link = links.get(row["found"]["key"], {})
        refused = sorted({*link.get("not", []), row["entry"]["key"]})
        links[row["found"]["key"]] = {"not": refused, **({"seen": link["seen"]} if "seen" in link else {})}
        dyn.kept.set(links=links)


def ignore(dyn, body: dict):
    """Something found is left out of what is offered, or put back."""
    key = str(body.get("key") or "")
    with dyn.lock:
        ignored = set(dyn.get("ignored", []))
        ignored = ignored | {key} if body.get("ignored", True) else ignored - {key}
        dyn.kept.set(ignored=sorted(ignored))


def _to_file(dyn, item: dict, action: str):
    """What a decision does to services.yaml, before it is kept. Raises ValueError."""
    entry = (item.get("static") or {}).get("key", "")
    wanted = {"fix": [(entry, item.get("now"))], "undo": [(entry, item.get("was"))]}.get(action, [])
    removed = (entry,) if action == "remove" and entry else ()
    if (wanted or removed) and not dyn.writer.change(wanted, removed):
        raise ValueError(NOT_IN_FILE)


def _links_after(links: dict, item: dict, action: str) -> dict:
    found = item.get("found")
    if not found:
        return links
    link = links.get(found, {})
    if action in ("fix", "keep") and item.get("seen"):
        link = {**link, "seen": item["seen"]}
    if action == "undo":
        link = {**link, "keep": False}
    return {**links, found: link}


def decide(dyn, ident: str, action: str) -> dict:
    """See to something in the bin. Raises ValueError."""
    with dyn.lock:
        tank = Tank(dyn.get("known", {}), dyn.get("tank", []), dyn.options(), dyn.clock())
        item = tank.decide(ident, action)  # nothing is kept until the file is changed
        _to_file(dyn, item, action)
        ignored = set(dyn.get("ignored", [])) | ({item["key"]} if action == "ignore" else set())
        dyn.kept.set(
            known=tank.known,
            tank=tank.items,
            links=_links_after(dyn.get("links", {}), item, action),
            ignored=sorted(ignored),
        )
        return described(item)


def dismiss(dyn, ident: str):
    """Take something off the list. What still waits is set aside first, so no
    entry is changed or removed (SET_ASIDE). Raises ValueError."""
    with dyn.lock:
        tank = Tank(dyn.get("known", {}), dyn.get("tank", []), dyn.options(), dyn.clock())
        item = next((i for i in tank.items if i["id"] == ident), None)
        if item is None:
            raise ValueError("That is gone already. Reload the list.")
        aside = SET_ASIDE[item["kind"]] if item["status"] == "waiting" else ""
        if aside:
            tank.decide(ident, aside)
        tank.items.remove(item)
        dyn.kept.set(known=tank.known, tank=tank.items, links=_links_after(dyn.get("links", {}), item, aside))


def clear_done(dyn):
    """Everything that was seen to off the list; what waits stays."""
    with dyn.lock:
        dyn.kept.set(tank=[item for item in current(dyn.get("tank", [])) if item["status"] == "waiting"])


def tank_shown(dyn) -> dict:
    """What waits, oldest first, and what was done, newest first."""
    items = [described(item) for item in current(dyn.get("tank", []))]
    return {
        "waiting": [item for item in items if item["waiting"]],
        "done": [item for item in reversed(items) if not item["waiting"]],
    }


def setup(dyn) -> dict:
    """Everything the setup shows: the machines, every entry, and what is not one."""
    with dyn.lock:
        return {**dyn.model(everything=True), "docker": dyn.docker.available}
