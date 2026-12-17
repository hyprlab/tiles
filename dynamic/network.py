"""The devices found on the networks of the machines that may look around them,
kept between rounds: asked every ten minutes, since a look takes a while and
devices come and go slowly, and forgotten a week after they were last seen."""

from concurrent.futures import ThreadPoolExecutor

from dynamic import machines

EVERY = 600  # seconds
FORGET = 7 * 86400


def wanted(listed: list[dict]) -> list[dict]:
    return [machine for machine in listed if machine.get("discover")]


def ask(listed: list[dict], docker) -> dict:
    """{machine id: {"ok", "error", "found"}} for each that may look around."""

    def one(machine):
        try:
            return {"ok": True, "error": "", "found": machines.discover(machine, docker)}
        except machines.Unreachable as err:
            return {"ok": False, "error": str(err), "found": None}

    with ThreadPoolExecutor(max_workers=4) as pool:
        return dict(zip((each["id"] for each in listed), pool.map(one, listed), strict=True))


def key_of(device: dict) -> str:
    return "d:" + (device.get("mac") or device["ip"])


def kept(before: dict, asked: dict, now: float) -> dict:
    """{key: {"device", "router", "network", "by", "seen", "up"}}: what was kept, with what
    was found just now. A device a machine no longer sees is not up."""
    result = {key: dict(each) for key, each in before.items()}
    for ident, said in asked.items():
        if not said["ok"]:
            continue
        found = said["found"]
        here = set()
        for device in found.get("devices", []):
            key = key_of(device)
            result[key] = {
                # When it last answered between looks (pulse.py) stays.
                **({"answered": result[key]["answered"]} if "answered" in result.get(key, {}) else {}),
                "device": device,
                "router": found.get("gateway", ""),
                # A connector from before it said so names none: what another said stays.
                "network": str(found.get("network") or "") or result.get(key, {}).get("network", ""),
                "by": ident,
                "seen": now,
                "up": True,
            }
            here.add(key)
        for key, each in result.items():
            if each["by"] == ident and key not in here:
                each["up"] = False
    return {key: each for key, each in result.items() if now - each["seen"] < FORGET}


def heard(asked: dict) -> dict:
    """{machine id: {"ok", "error", "count"}}: how each look around went."""
    return {
        ident: {
            "ok": said["ok"],
            "error": said["error"],
            "count": len((said["found"] or {}).get("devices", [])),
        }
        for ident, said in asked.items()
    }
