"""An id for each service that stays its own. services.yaml has none, and an
entry's key is its name, so the ids are kept here, each with what its service
was when last seen: one that was renamed is known by its address, one whose
address changed by its name. One changed in both ways at once is a new one."""

import secrets

FORGET = 30 * 86400  # one taken out may come back: Undo, a restored backup
SEEN = ("key", "name", "group", "href", "container", "ping")


def seen(entry: dict) -> dict:
    """What an entry is known by."""
    return {part: entry[part] for part in SEEN}


def _at(each: dict) -> str:
    return each["href"] or each["ping"]


# By the surest first: (what two must share, whether it may be shared by more
# than one pair, which are then taken in the order of the file).
TESTS = (
    (lambda e: (e["name"], e["group"], e["href"], e["container"], e["ping"]), True),
    (lambda e: (e["name"], e["href"], e["container"]), True),
    (lambda e: (e["name"], e["group"]), False),
    (lambda e: e["name"], False),
    (lambda e: e["container"], False),
    (_at, False),
)


def _grouped(items: dict, test) -> dict:
    found = {}
    for key, each in items.items():
        if value := test(each):
            found.setdefault(value, []).append(key)
    return found


def settle(kept: dict, entries: list[dict], now: float) -> tuple[dict, dict]:
    """({entry key: id}, what to keep). kept: {id: {what it was, "gone": since}}."""
    left = {ident: each for ident, each in kept.items() if now - each.get("gone", now) < FORGET}
    free = {entry["key"]: entry for entry in entries}
    ids = {}
    for test, alike in TESTS:
        known, here = _grouped(left, test), _grouped(free, test)
        for value in known.keys() & here.keys():
            if alike or len(known[value]) == len(here[value]) == 1:
                for ident, key in zip(known[value], here[value], strict=False):
                    ids[key] = ident
                    del left[ident], free[key]
    ids.update({key: secrets.token_hex(6) for key in free})
    result = {ident: {"gone": now, **each} for ident, each in left.items()}
    result.update({ids[entry["key"]]: seen(entry) for entry in entries})
    return ids, result
