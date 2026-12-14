"""Each entry of services.yaml with the container or device it is, if any, and
everything found that no entry is: what the setup lists beside the file, and
what the bin tells of when it is new. Nothing is placed here: an entry is only
ever made by someone putting a found thing in a group.

    links   {found key: {"entry": the entry key it was put in as, "keep": bool,
                         "seen": what it was when the entry last followed it,
                         "not": [entry keys someone said it isn't]}}
"""

from dataclasses import dataclass

from dynamic import apps, matching


@dataclass
class Paired:
    rows: list  # [{"entry": entry, "found": the container or device it is, or None, "how": str}]
    unplaced: list  # what was found that no entry is


def _refused(links: dict) -> set:
    return {(entry, key) for key, link in links.items() for entry in link.get("not", [])}


def pair(
    entries: list[dict], containers: list[dict], devices: list[tuple], links: dict, machines: dict
) -> Paired:
    """containers: each as apps.from_container() made it; devices: (app, known)
    as devices.found() gives them. What was put in an entry by hand is that
    entry first; then containers by their name, address or label, then devices
    by their address and names (matching.py)."""
    found = {app["key"]: app for app in containers} | {app["key"]: app for app, _ in devices}
    by_entry = {entry["key"]: entry for entry in entries}
    taken = {}  # entry key -> (found key, how)
    for key, link in links.items():
        if link.get("entry") in by_entry and key in found and link["entry"] not in taken:
            taken[link["entry"]] = (key, "linked")
    refused = _refused(links)

    def used() -> set:
        return {key for key, _ in taken.values()}

    left = [entry for entry in entries if entry["key"] not in taken]
    free = [app for app in containers if app["key"] not in used()]
    taken.update(
        {entry: (key, "container") for entry, key in apps.pairs(left, free, machines, refused).items()}
    )
    left = [entry for entry in left if entry["key"] not in taken]
    near = [known for app, known in devices if app["key"] not in used()]
    taken.update({entry: (key, "device") for entry, key in matching.pairs(left, near, refused).items()})
    rows = [
        {
            "entry": entry,
            "found": found.get(taken[entry["key"]][0]) if entry["key"] in taken else None,
            "how": taken.get(entry["key"], ("", ""))[1],
        }
        for entry in entries
    ]
    paired = used()
    return Paired(rows, [app for key, app in found.items() if key not in paired])
