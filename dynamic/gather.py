"""What a round asks of the network: each machine what it has, and each app not
yet looked at what it looks like. It takes as long as the slowest machine, so
nothing that is kept is held while it goes on; service.py settles what it brings
back."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from dynamic import apps, machines

LOOKS_A_ROUND = 12
# An app that has just started may not answer yet: it is looked at this often
# before what was found is taken as all there is.
TRIES = 6


@dataclass
class Gathered:
    machines: dict  # id -> machine, as they were when asked
    records: dict  # id -> what it has, for those that answered
    heard: dict  # id -> how each answered
    looked: dict  # key -> what was found looking at the app
    first: set  # the machines heard from for the first time
    answers: dict | None = None  # key -> whether a service answered, if they were asked
    devices: dict | None = None  # machine id -> what it found on its network, if asked
    pulses: dict | None = None  # device key -> whether it answered just now (pulse.py)


def survey(wanted: list[dict], docker, before: dict) -> tuple[dict, dict]:
    """({id: what the machine has} for those that answered, {id: how each answered})."""

    def one(machine):
        try:
            found = machines.scan(machine, docker)
            said = {"ok": True, "error": "", "count": len(found["containers"])}
            # The machine Tiles is on is asked through its own socket, never the network.
            return found, {**said, "encrypted": found.get("encrypted", True)}
        except machines.Unreachable as err:
            return None, {
                "ok": False,
                "error": str(err),
                "count": before.get(machine["id"], {}).get("count", 0),
            }

    with ThreadPoolExecutor(max_workers=8) as pool:
        answers = list(pool.map(one, wanted))
    heard = {machine["id"]: said for machine, (_, said) in zip(wanted, answers, strict=True)}
    return {machine["id"]: found for machine, (found, _) in zip(wanted, answers, strict=True) if found}, heard


LOOKING = 2  # how it is looked at: raised when more is read, so each is read again


def signature(app: dict) -> str:
    """What an app was when it was looked at: it is looked at again when this changes."""
    return f"{LOOKING}|{app['image']}|{app['ports']}"


def _due(app: dict, before: dict | None) -> bool:
    if not before or before.get("sig") != signature(app):
        return True
    return not before.get("web") and before.get("tries", TRIES) < TRIES


def look(by_id: dict, records: dict, looked: dict, docker, icons, everything: bool) -> dict:
    """Look at each running app that hasn't been looked at as it is now. looked is
    brought up to date and returned."""

    def one(app, ident):
        before = looked.get(app["key"], {})
        try:
            found = machines.look(by_id[app["machine"]], docker, ident, app["port"])
        except machines.Unreachable:
            return None
        icon = icons.keep(app["key"], *found["icon"]) if found["icon"] else ""
        if before.get("icon") and before["icon"] != icon:
            icons.forget(before["icon"])
        same = before.get("sig") == signature(app)
        return {
            "sig": signature(app),
            "web": found["web"],
            "icon": icon,
            "page": found.get("page"),
            "tries": before.get("tries", 0) + 1 if same else 1,
        }

    wanted = []
    for ident, record in records.items():
        found, now = apps.from_machine(by_id[ident], record["containers"], {})
        running = [
            (app, now[app["key"]]["id"]) for app in found if now[app["key"]]["running"] and app["ports"]
        ]
        wanted += [(app, ident) for app, ident in running if _due(app, looked.get(app["key"]))]
    wanted = wanted if everything else wanted[:LOOKS_A_ROUND]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for (app, _), found in zip(wanted, pool.map(lambda each: one(*each), wanted), strict=True):
            if found:
                looked[app["key"]] = found
    return looked


def pulse(by_id: dict, wanted: dict) -> dict:
    """{device key: whether it answered}, asked of the machine whose look last saw
    each (pulse.wanted). A machine that can't be asked, or no longer looks around,
    says nothing of its devices."""

    def one(item):
        ident, devices = item
        try:
            said = machines.pulse(by_id[ident], [(ip, ports) for _, ip, ports in devices])
        except machines.Unreachable:
            return {}
        return {key: said[ip] for key, ip, _ in devices if ip in said}

    asked = [(ident, devices) for ident, devices in wanted.items() if by_id.get(ident, {}).get("discover")]
    with ThreadPoolExecutor(max_workers=4) as pool:
        return {key: up for part in pool.map(one, asked) for key, up in part.items()}
