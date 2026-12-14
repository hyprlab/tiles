"""Asking a language model which entry of services.yaml or bookmarks.yaml a
device found on the network is, for the devices matching.py leaves unpaired:
"Kepler AirPort" may be the entry "AirPort Extreme", and "pve" the entry
"Houston". Only what tells them apart is sent: each device's name, address, host
name, model and page title, and each entry's name, group and address. A device
is asked about once, and again when it, or the list of entries, changes."""

import hashlib

from dynamic import advice, matching

MOST = 40  # devices in one ask


def _entries(shown: list[dict]) -> list[dict]:
    """The entries a device could be: in either file, not already a device, not
    somewhere on the internet, and not at an address in numbers, which says
    which device it is without asking (matching.py)."""
    return [
        app
        for app in shown
        if app["source"] in ("services", "bookmarks")
        and not app.get("level")
        and app.get("typed") != "address"
        and not matching.numbered(matching.address(app["href"])[0])
    ]


def signature(device: dict, listed: str) -> str:
    return (
        "|".join(str(device.get(key) or "") for key in ("name", "ip", "description", "href")) + "#" + listed
    )


def wanted(shown: list[dict], asked: dict) -> tuple[list[dict], list[dict], str]:
    """(the devices to ask about, the entries they could be, what those entries
    are, for signature()). shown: what Dynamic._merged gives."""
    entries = _entries(shown)
    if not entries:
        return [], [], ""
    listed = "|".join(f"{each['key']}={each['name']}={each['href']}" for each in entries)
    listed = hashlib.sha1(listed.encode()).hexdigest()[:12]
    devices = [
        app
        for app in shown
        if app["source"] == "device"
        and app["name"] != f"Device at {app['ip']}"  # what devices.name_of calls one that says nothing
        and asked.get(app["key"], {}).get("sig") != signature(app, listed)
    ]
    return devices[:MOST], entries, listed


# Only the pairs: most devices are no entry, and a model writes slowly.
SCHEMA = {
    "type": "object",
    "properties": {
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"n": {"type": "integer"}, "entry": {"type": "integer"}},
                "required": ["n", "entry"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["answers"],
    "additionalProperties": False,
}


def prompt(devices: list[dict], entries: list[dict]) -> str:
    found = "\n".join(
        f"{n}. " + " | ".join(device[each] for each in ("name", "ip", "description", "href") if device[each])
        for n, device in enumerate(devices)
    )
    listed = "\n".join(
        f"E{m}. " + " | ".join(each for each in (entry["name"], entry.get("group"), entry["href"]) if each)
        for m, entry in enumerate(entries)
    )
    return (
        "These devices were found on a home network, by number: name, address, model and admin page.\n"
        f"{found}\n\nThese are entries the owner wrote on their dashboard, E and a number: name, group and link.\n"
        f"{listed}\n\n"
        "Which devices are one of the entries, under whatever name the owner gave it? An entry for an app that "
        "runs on a device is not the device. List only those you are sure of, each device and entry once, "
        'as JSON: {"answers": [{"n": 3, "entry": 12}]} for device 3 being entry E12. Most devices are no entry: '
        'then answer {"answers": []}.'
    )


def ask(chosen: dict, key: str, devices: list[dict], entries: list[dict], listed: str) -> dict:
    """{device key: {"entry": the key of the entry it is, or "", "sig"}}. Raises
    advice.Unanswered."""
    answer = advice.said(chosen, key, prompt(devices, entries), SCHEMA)
    if not answer:
        return {}
    found = {device["key"]: "" for device in devices}
    for n, each in advice.answers(answer, len(devices)):
        m = each.get("entry")
        if isinstance(m, int) and 0 <= m < len(entries) and entries[m]["key"] not in found.values():
            found[devices[n]["key"]] = entries[m]["key"]
    return {
        device["key"]: {"entry": found[device["key"]], "sig": signature(device, listed)} for device in devices
    }
