"""What the page is given: each entry of services.yaml with what it is and how
that is doing, what was found that no entry is, and the machines."""

from dataclasses import dataclass, field

NO_WORD = {"up": None, "text": ""}
NETWORK = "Your network"


@dataclass
class Told:
    """What a round left behind."""

    known: dict
    looked: dict
    machines: dict  # id -> machine
    links: dict
    live: dict = field(default_factory=dict)
    heard: dict = field(default_factory=dict)
    library: object = lambda slugs: ""
    hushed: set = field(
        default_factory=set
    )  # entries that are nothing found, whose site monitor isn't told of


def state(found: dict | None, told: Told) -> dict:
    """{"up", "text"}: running or stopped, online or not seen. An entry that
    is nothing found has no word here: its ping or site monitor says (probes.py)."""
    if found is None:
        return NO_WORD
    if found["source"] == "device":
        return {"up": True, "text": "Online"} if found.get("up", True) else {"up": False, "text": "Not seen"}
    if "gone" in told.known.get(found["key"], {}):
        return {"up": False, "text": "Missing"}
    heard = told.heard.get(found["machine"])
    if not heard or not heard["ok"]:
        return {"up": None, "text": "Not answering" if heard else ""}
    now = told.live.get(found["key"])
    return {"up": now["up"], "text": now["text"]} if now else NO_WORD


def found_shown(found: dict, told: Told) -> dict:
    """A container or device as the page lists it."""
    device = found["source"] == "device"
    machine = told.machines.get(found.get("machine"), {})
    return {
        "key": found["key"],
        "source": found["source"],
        "name": found["name"],
        "href": found["href"],
        # What an entry made from it would name, and what the page shows meanwhile.
        "file_icon": found.get("icon", "") if not str(found.get("icon", "")).startswith("/api/") else "",
        "icon": found.get("icon")
        or told.library(found.get("slugs", []))
        or told.looked.get(found["key"], {}).get("icon", ""),
        "description": found.get("description", ""),
        # A device: the network it is on, such as 10.0.1.0/24, if the machine that found it said.
        "where": (found.get("network") or NETWORK) if device else machine.get("name", ""),
        "machine": found.get("machine", ""),
        "image": found.get("image", ""),
        "container": found.get("container", ""),
        "published": found.get("published"),
        **(
            {
                "ip": found["ip"],
                "mac": found["mac"],
                "level": found["level"],
                "network": found.get("network", ""),
            }
            if device
            else {}
        ),
        "background": bool(found.get("background")),
        "state": state(found, told),
    }


def entry_shown(row: dict, told: Told) -> dict:
    entry, found = row["entry"], row["found"]
    link = told.links.get(found["key"], {}) if found else {}
    return {
        "key": entry["key"],
        "group": entry["group"],
        "name": entry["name"],
        "how": row["how"],
        "found": found_shown(found, told) if found else None,
        "keep": bool(link.get("keep")),
        # Whether the dashboard says how the container or device is doing, and
        # whether Notifications tells you when it stops, goes missing or moves;
        # for one that is nothing found, when its site monitor stops answering.
        "show": bool(link.get("show", True)),
        "notify": bool(link.get("notify", True)) if found else entry["key"] not in told.hushed,
        "state": state(found, told),
    }


def machines_shown(machines: list[dict], heard: dict, around: dict | None = None) -> list[dict]:
    """The machines without their tokens, how each last answered, and whether it
    looks around its network and how that went."""
    return [
        {
            **{key: machine.get(key, "") for key in ("id", "name", "url", "address", "ip")},
            **{"ok": None, "error": "", "count": 0, **heard.get(machine["id"], {})},
            "discover": bool(machine.get("discover")),
            "around": (around or {}).get(machine["id"]),
        }
        for machine in machines
    ]
