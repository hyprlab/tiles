"""The tank's items in words: what each says, and what can be done about it."""

from datetime import UTC, datetime

LABELS = {"name": "Name", "href": "Address"}
# action -> (what the button says, whether it is the one that removes)
BUTTONS = {
    "new": (("add", "Add", False), ("hide", "Hide", False)),
    "changed": (("use", "Use the new one", False), ("keep", "Keep the old one", False)),
    "missing": (("remove", "Remove", True), ("keep", "Keep", False)),
    "stopped": (("remove", "Remove", True), ("keep", "Keep", False)),
    "fix": (("fix", "Update the file", False), ("keep", "Leave it", False)),
    "quiet": (("remove", "Remove", True), ("keep", "Keep", False)),
    "machine": (("dismiss", "OK", False),),
}
# Removing one of these that is in a file takes it out of the file.
REMOVED_FROM_FILE = ("quiet", "missing", "stopped")
OUTCOMES = {
    "added": "Added",
    "updated": "Updated",
    "back": "Sorted itself out",
    "add": "Added",
    "hide": "Hidden",
    "use": "Updated",
    "keep": "Kept as it was",
    "remove": "Removed",
    "fix": "File updated",
    "dismiss": "Noted",
}


def _file(item: dict) -> str:
    return f"{(item.get('static') or {}).get('kind', 'services')}.yaml"


def _differences(item: dict) -> str:
    was, now = item.get("was"), item.get("now")
    if not isinstance(now, dict):
        return f"{was} is now {now}" if was and now else ""
    return ". ".join(
        f"{LABELS[field]}: {was.get(field) or 'none'} is now {now[field] or 'none'}" for field in now
    )


def _title(item: dict) -> tuple[str, str]:
    name, where, kind = item["name"], item.get("where") or "its machine", item["kind"]
    days = item.get("days")
    return {
        "new": (f"{name} was found on {where}", "It isn't on the dashboard until you add it."),
        "added": (f"{name} was found on {where}", "It is on the dashboard now."),
        "changed": (f"{name} has changed on {where}", _differences(item)),
        "missing": (
            f"{name} is gone from {where}",
            "Its container is no longer there. It stays on the dashboard until you remove it.",
        ),
        "stopped": (
            f"{name} has been stopped for {days} days",
            f"Its container on {where} is still there, and not running.",
        ),
        "fix": (
            f"{name} has moved",
            f"{_file(item)} says {item.get('was')}, and it now answers at {item.get('now')}.",
        ),
        "quiet": (
            f"{name} hasn't answered for {days} days",
            f"{item.get('now')} is in {_file(item)}, and nothing is there. Removing it takes it out of the file.",
        ),
        "machine": (
            f"{where} isn't answering",
            "Its apps are shown as they last were. Check that its connector is running.",
        ),
    }[kind]


def described(item: dict) -> dict:
    """An item as the page shows it."""
    title, text = _title(item)
    waiting = item["status"] == "waiting"
    removes_from = _file(item) if item.get("static") and item["kind"] in REMOVED_FROM_FILE else ""
    if removes_from and waiting and item["kind"] != "quiet":
        text += f" Removing it takes it out of {removes_from} too."
    return {
        "id": item["id"],
        "kind": item["kind"],
        "key": item["key"],
        "name": item["name"],
        "title": title,
        "text": text,
        "at": datetime.fromtimestamp(item.get("done_at") or item["at"], UTC).isoformat(),
        "waiting": waiting,
        "outcome": "" if waiting else OUTCOMES.get(item.get("outcome"), ""),
        "actions": [
            {"id": a, "label": label, "danger": danger} for a, label, danger in BUTTONS.get(item["kind"], ())
        ]
        if waiting
        else [],
        "static": item.get("static"),
        "file": removes_from,
        "now": item.get("now") if item["kind"] == "fix" else None,
    }
