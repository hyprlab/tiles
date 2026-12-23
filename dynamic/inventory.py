"""Each entry of services.yaml with the container or device it is, if any, and
everything found that no entry is: what the setup lists beside the file, and
what the bin tells of when it is new. Nothing is placed here: an entry is only
ever made by someone putting a found thing in a group.

    links   {found key: {"entry": the entry key it was put in as, "keep": bool,
                         "seen": what it was when the entry last followed it,
                         "at": the entry's address then, which tells it from
                         another of its name,
                         "not": [entry keys someone said it isn't]}}
"""

import re
from dataclasses import dataclass

from dynamic import apps, matching

NTH = re.compile(r"#\d+$")


@dataclass
class Paired:
    rows: list  # [{"entry": entry, "found": the container or device it is, or None, "how": str}]
    unplaced: list  # what was found that no entry is


def _refused(links: dict) -> set:
    return {(entry, key) for key, link in links.items() for entry in link.get("not", [])}


def linked(link: dict, entry: dict) -> dict:
    """The link of what is this entry. Paired once, by whatever test, it stays paired."""
    return {**link, "entry": entry["key"], "at": entry["href"]}


def linked_keys(links: dict, entries: list[dict]) -> set[str]:
    """What was found that is one of these entries by its link."""
    here = {entry["key"] for entry in entries}
    return {key for key, link in links.items() if link.get("entry") in here}


def _is_at(entry: dict, found: dict, machines: dict) -> bool:
    if found["source"] == "device":
        return matching.address(entry["href"])[0] == found["ip"]
    return apps.at(entry, found, machines)


def _meant(link: dict, found: dict, entries: list[dict], machines: dict) -> str:
    """The key of the entry a link is to. Entries of one name are told apart by their
    order in the file ("Ghost", "Ghost#2"), which changes when one is moved, added
    or taken out: then the one still at the address it had is meant. A link from
    before that was kept, whose entry is at another machine's address in numbers,
    goes to the one at the address of what was found."""
    key = link.get("entry", "")
    alike = [each for each in entries if NTH.sub("", each["key"]) == NTH.sub("", key)]
    if "at" in link:
        fitting = [each["key"] for each in alike if each["href"] == link["at"]]
    else:
        now = next((each for each in alike if each["key"] == key), None)
        if now is None or not matching.numbered(matching.address(now["href"])[0]):
            return key
        fitting = [each["key"] for each in alike if _is_at(each, found, machines)]
    return fitting[0] if len(fitting) == 1 else key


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
        meant = _meant(link, found[key], entries, machines) if key in found else ""
        if meant in by_entry and meant not in taken:
            taken[meant] = (key, "linked")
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
