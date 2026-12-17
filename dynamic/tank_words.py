"""The bin's items in words: what each says, and what can be done about it."""

import re
from datetime import UTC, datetime

LABELS = {"href": "Address", "icon": "Icon", "ping": "Ping"}
# kind -> (action, what its button says, whether it is the one that removes)
BUTTONS = {
    "found": (("ignore", "Ignore", False),),
    "fix": (("fix", "Update the entry", False), ("keep", "Leave it", False)),
    "missing": (("remove", "Remove the entry", True), ("keep", "Keep it", False)),
    "stopped": (("remove", "Remove the entry", True), ("keep", "Keep it", False)),
    "quiet": (("remove", "Remove the entry", True), ("keep", "Keep it", False)),
    "unseen": (("remove", "Remove the entry", True), ("keep", "Keep it", False)),
    "machine": (("dismiss", "OK", False),),
}
OUTCOMES = {
    "back": "Sorted itself out",
    "placed": "Placed",
    "ignore": "Ignored",
    "fix": "Entry updated",
    "updated": "Kept up to date",
    "undone": "Put back",
    "keep": "Kept as it was",
    "remove": "Removed from services.yaml",
    "dismiss": "Noted",
}


def _differences(item: dict) -> str:
    was, now = item.get("was") or {}, item.get("now") or {}
    if not isinstance(now, dict):
        return f"{was} is now {now}" if was and now else ""
    return ". ".join(
        f"{LABELS.get(field, field)}: {was.get(field) or 'none'} is now {now[field]}" for field in now
    )


def _found(item: dict) -> tuple[str, str]:
    if item.get("device"):
        return (
            f"{item['name']} was found on {item.get('where') or 'your network'}",
            "It isn't in services.yaml. Put it in a group, match it to a service, or ignore it.",
        )
    return (
        f"{item['name']} was found on {item['where'] or 'a machine'}",
        "It isn't in services.yaml. Put it in a group, match it to a service, or ignore it.",
    )


def _hours(hours) -> str:
    return "an hour" if hours == 1 else f"{hours} hours"


def _title(item: dict) -> tuple[str, str]:
    name, where, kind = item["name"], item.get("where") or "its machine", item["kind"]
    days = item.get("days")
    if kind == "found":
        return _found(item)
    if kind == "fix":
        verb = "was updated" if item.get("outcome") in ("updated", "undone") else "has changed"
        return f"{name} {verb}", _differences(item)
    return {
        "missing": (
            f"{name} is gone from {where}",
            "Its container is no longer there. Its entry stays in services.yaml until you remove it.",
        ),
        "stopped": (
            f"{name} has been stopped for {days} days",
            f"Its container on {where} is still there, and not running.",
        ),
        "quiet": (
            f"{name} hasn't answered for {days} days",
            f"Nothing answers at {item.get('now')}. Its entry stays in services.yaml until you remove it.",
        ),
        "unseen": (
            f"{name} hasn't been seen for {_hours(item.get('hours'))}",
            f"It wasn't on {item.get('where') or 'your network'} when Tiles last looked. "
            "Its entry stays in services.yaml until you remove it.",
        ),
        "machine": (
            f"{where} isn't answering",
            "Its containers are shown as they last were. Check that its connector is running.",
        ),
    }[kind]


def _actions(item: dict) -> list[dict]:
    if item["status"] == "waiting":
        return [
            {"id": a, "label": label, "danger": danger} for a, label, danger in BUTTONS.get(item["kind"], ())
        ]
    if item.get("outcome") == "updated":
        return [{"id": "undo", "label": "Put it back", "danger": False}]
    return []


def _facts(found: dict | None) -> list[str]:
    """What tells something found apart: a device's addresses; a container's own
    name, its image and its address."""
    if not found:
        return []
    page = re.sub(r"^https?://", "", str(found.get("href") or "")).rstrip("/")
    if found.get("source") == "device":
        facts = [found.get("ip"), found.get("mac"), page if page != found.get("ip") else ""]
    else:
        own = str(found.get("container") or "")
        facts = [own if own.lower() != str(found.get("name", "")).lower() else "", found.get("image"), page]
    return [str(fact) for fact in facts if fact]


def described(item: dict, found: dict | None = None) -> dict:
    """An item as the page shows it. found: what it is about, while it is something
    found that no entry is."""
    title, text = _title(item)
    waiting = item["status"] == "waiting"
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
        "actions": _actions(item),
        "device": bool(item.get("device")),
        "static": item.get("static"),
        "facts": _facts(found) if waiting and item["kind"] == "found" else [],
    }
