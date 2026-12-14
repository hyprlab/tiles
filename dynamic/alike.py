"""Where an app goes that no section takes: where its owner put the apps most like
it, by hand. Alike is the same name, the same family of names, the same Compose
stack, the same machine, the same type and the same stage of work (a copy for
trying things, or the one in use), each counting for so much; an app goes only
where enough of them agree."""

import re

from dynamic.kinds import stem
from dynamic.sections import BIN

WEIGHTS = {"name": 3, "stem": 2, "stack": 2, "machine": 1, "category": 1, "stage": 1}
TRYING = re.compile(
    r"(?<![a-z])(dev|develop|development|test|testing|staging|stage|demo|beta|preview|sandbox)(?![a-z])"
)
ENOUGH = 2


def _name(app: dict) -> str:
    return "".join(ch for ch in app["name"].lower() if ch.isalnum())


def _stage(app: dict) -> str:
    """ "trying" for a copy to try things on, by its name, address or image; else ""."""
    said = " ".join([app["name"], app.get("href") or "", app.get("image") or "", app.get("stack") or ""])
    return "trying" if TRYING.search(said.lower()) else ""


def traits(app: dict, category: str) -> dict:
    """What an app is alike in. category: its type, as its owner said if so."""
    return {
        "name": _name(app),
        "stem": stem(app["name"]),
        "stack": app.get("stack") or "",
        "machine": app.get("machine") or "",
        "category": category,
        "stage": _stage(app),
    }


def taught(apps: list[tuple[dict, dict]], ids: set[str], view: str) -> list[tuple[dict, str]]:
    """(traits, section) of every app put in a section of the view by hand.
    apps: (traits, what was said of it)."""
    found = []
    for mine, pinned in apps:
        put = pinned.get("place", {}).get(view, "")
        if put in ids:
            found.append((mine, put))
    return found


def likeliest(mine: dict, examples: list[tuple[dict, str]]) -> str:
    """The section of the example most like it, if it is alike enough; BIN if none.
    Of examples as alike as each other, the section most of them are in."""
    best, votes = 0, {}
    for theirs, section in examples:
        score = sum(
            weight for trait, weight in WEIGHTS.items() if mine[trait] and mine[trait] == theirs[trait]
        )
        if score > best:
            best, votes = score, {}
        if score == best:
            votes[section] = votes.get(section, 0) + 1
    if best < ENOUGH:
        return BIN
    return max(votes, key=votes.get)
