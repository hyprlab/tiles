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
    answers: dict = field(default_factory=dict)
    unchecked: set = field(default_factory=set)
    checking: bool = False  # whether the addresses of entries that are nothing found are visited
    visited: bool = False  # whether they have been, so one not asked is one that isn't on the network
    library: object = lambda slugs: ""


def answered(answer: dict) -> dict:
    """An entry's address, visited: running when it answered, like a container,
    with how it answered kept for a closer look."""
    if not answer["up"]:
        return {**answer, "detail": answer["text"]}
    return {"up": True, "text": "Running", "detail": f"Answered in {answer['text']}"}


def checked(row: dict, told: Told) -> bool | None:
    """Whether Tiles visits the entry's address, if it is one that may be: on the
    network here, which is known once the addresses have been visited."""
    key = row["entry"]["key"]
    if row["found"] or not row["entry"]["href"] or not told.checking:
        return None
    if key in told.unchecked:
        return False
    return True if key in told.answers or not told.visited else None


def state(found: dict | None, told: Told, entry_key: str = "") -> dict:
    """{"up", "text"}: running or stopped, on the network or not seen, or for an
    entry that is nothing found, whether its address answers."""
    if found is None:
        return answered(told.answers[entry_key]) if entry_key in told.answers else NO_WORD
    if found["source"] == "device":
        return (
            {"up": True, "text": "On the network"}
            if found.get("up", True)
            else {"up": False, "text": "Not seen"}
        )
    if "gone" in told.known.get(found["key"], {}):
        return {"up": False, "text": "Missing"}
    heard = told.heard.get(found["machine"])
    if not heard or not heard["ok"]:
        return {"up": None, "text": "No word" if heard else ""}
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
        "checked": checked(row, told),
        "state": state(found, told, entry["key"]),
    }


def machines_shown(machines: list[dict], heard: dict, around: dict | None = None) -> list[dict]:
    """The machines without their tokens, how each last answered, and whether it
    looks around its network and how that went."""
    return [
        {
            **{key: machine.get(key, "") for key in ("id", "name", "url", "address")},
            **{"ok": None, "error": "", "count": 0, **heard.get(machine["id"], {})},
            "discover": bool(machine.get("discover")),
            "around": (around or {}).get(machine["id"]),
        }
        for machine in machines
    ]
