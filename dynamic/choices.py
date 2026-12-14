"""What can be chosen about the Dynamic Dashboard, checked before it is kept: how
much it does by itself, and what someone says an app is."""

import re

from dynamic import catalog, sections

# Option: what it may be, the first being what it is until someone says.
CHOICES = {"additions": ("auto", "ask"), "changes": ("auto", "ask"), "notify_format": ("json", "text")}
# How much of what is found on the network is shown: devices.DETAIL, the usual first.
CHOICES["detail"] = ("infrastructure", "apps", "everything")
# Which language model is asked about what nothing else can place (advice.py).
CHOICES["ai_provider"] = ("off", "ollama", "openai", "anthropic")
WORDS = {"ai_model": 120}  # a short text, with no spaces
# Option: from, to, and what it is until someone says.
NUMBERS = {"missing_minutes": (1, 1440, 10), "stopped_days": (1, 90, 7), "quiet_days": (1, 90, 3)}
SWITCHES = {"links": True}
DEFAULTS = {
    **{key: allowed[0] for key, allowed in CHOICES.items()},
    **{key: initial for key, (_, _, initial) in NUMBERS.items()},
    **SWITCHES,
    "notify_url": "",
    "ai_url": "",
    "ai_model": "",
}
TEXTS = {"name": 80, "href": 2000, "icon": 500, "description": 300}
_WEB = re.compile(r"https?://\S+")


def _option(key: str, value):
    if key in SWITCHES:
        return bool(value)
    if key in NUMBERS:
        low, high, _ = NUMBERS[key]
        return min(max(round(float(value)), low), high)
    if key in CHOICES and value in CHOICES[key]:
        return value
    if key in WORDS and isinstance(value, str) and len(value) <= WORDS[key] and not re.search(r"\s", value):
        return value
    if key in ("notify_url", "ai_url") and (
        value == "" or (isinstance(value, str) and _WEB.fullmatch(value) and len(value) < 2000)
    ):
        return value
    raise ValueError(f"The Dynamic Dashboard can't have {str(value)[:40]!r} as its {key.replace('_', ' ')}.")


def options(choice) -> dict:
    """Raises ValueError."""
    if not isinstance(choice, dict):
        raise ValueError("The options have to be named one by one.")
    try:
        return {key: _option(key, value) for key, value in choice.items()}
    except TypeError as err:
        raise ValueError("One of those can't be read.") from err


def _placed(asked, before: dict, views: dict) -> dict:
    """Where an app was put, in each view: a section of that view, or the bin."""
    if not isinstance(asked, dict):
        raise ValueError("Where an app goes is said view by view.")
    result = dict(before)
    for view, ident in asked.items():
        ids = [each["id"] for each in views.get(view, [])]
        if view not in views or (ident and ident != sections.BIN and ident not in ids):
            raise ValueError("That section is no longer there. Reload the page.")
        result[view] = ident
    return {view: ident for view, ident in result.items() if ident}


def override(choice: dict, before: dict, views: dict) -> dict:
    """What someone says an app is, over what was found. A value of "" or None
    takes back what was said. views: each view's sections. Raises ValueError."""
    said = dict(before)
    for key, limit in TEXTS.items():
        if key in choice:
            said[key] = str(choice[key] or "").strip()[:limit]
    if said.get("href") and not _WEB.fullmatch(said["href"]):
        raise ValueError("An address starts with http:// or https://.")
    if "category" in choice:
        said["category"] = choice["category"] if catalog.category_name(str(choice["category"])) else ""
    if "place" in choice:
        said["place"] = _placed(choice["place"], before.get("place", {}), views)
    if "hidden" in choice:
        said["hidden"] = None if choice["hidden"] is None else bool(choice["hidden"])
    return {key: value for key, value in said.items() if value not in ("", None, {})}
