"""What can be chosen about looking after the machines and the network, checked
before it is kept."""

import re

# Option: what it may be, the first being what it is until someone says.
CHOICES = {"notify_format": ("json", "text")}
# How much of what is found on the network is offered: devices.DETAIL, the usual first.
CHOICES["detail"] = ("infrastructure", "apps", "everything")
# Option: from, to, and what it is until someone says.
NUMBERS = {"missing_minutes": (1, 1440, 10), "stopped_days": (1, 90, 7), "quiet_days": (1, 90, 3)}
SWITCHES = {"links": True}
DEFAULTS = {
    **{key: allowed[0] for key, allowed in CHOICES.items()},
    **{key: initial for key, (_, _, initial) in NUMBERS.items()},
    **SWITCHES,
    "notify_url": "",
}
_WEB = re.compile(r"https?://\S+")


def _option(key: str, value):
    if key in SWITCHES:
        return bool(value)
    if key in NUMBERS:
        low, high, _ = NUMBERS[key]
        return min(max(round(float(value)), low), high)
    if key in CHOICES and value in CHOICES[key]:
        return value
    if key == "notify_url" and (
        value == "" or (isinstance(value, str) and _WEB.fullmatch(value) and len(value) < 2000)
    ):
        return value
    raise ValueError(f"It can't have {str(value)[:40]!r} as its {key.replace('_', ' ')}.")


def options(choice) -> dict:
    """Raises ValueError."""
    if not isinstance(choice, dict):
        raise ValueError("The options have to be named one by one.")
    try:
        return {key: _option(key, value) for key, value in choice.items()}
    except TypeError as err:
        raise ValueError("One of those can't be read.") from err
