"""What can be chosen about looking after the machines and the network, checked
before it is kept."""

import re

# Option: what it may be, the first being what it is until someone says.
CHOICES = {"notify_format": ("json", "text"), "smtp_security": ("starttls", "ssl", "none")}
# How much of what is found on the network is offered: devices.DETAIL, the usual first.
CHOICES["detail"] = ("infrastructure", "apps", "everything")
# Option: from, to, and what it is until someone says.
NUMBERS = {
    "missing_minutes": (1, 1440, 10),
    "stopped_days": (1, 90, 7),
    "quiet_days": (1, 90, 3),
    "unseen_hours": (1, 144, 24),
    "smtp_port": (1, 65535, 587),
}
# notify_app and notify_email: whether each new notification is also posted to
# notify_url, and emailed (mail.py). follow: whether an entry that follows what it
# is changes services.yaml by itself; until then each change waits to be agreed
# to. Off until someone turns them on.
SWITCHES = {"notify_app": False, "notify_email": False, "follow": False}
# The mail server notifications are emailed through (mail.py), as typed.
SMTP = ("smtp_host", "smtp_user", "smtp_password", "smtp_from", "smtp_to")
DEFAULTS = {
    **{key: allowed[0] for key, allowed in CHOICES.items()},
    **{key: initial for key, (_, _, initial) in NUMBERS.items()},
    **SWITCHES,
    "notify_url": "",
    **dict.fromkeys(SMTP, ""),
}
_WEB = re.compile(r"https?://\S+")
_HOST = re.compile(r"[A-Za-z0-9.-]{1,253}")
_ADDRESS = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")
# What each typed one may be, besides empty, and what to say when it isn't.
_TYPED = {
    "notify_url": (lambda v: _WEB.fullmatch(v) and len(v) < 2000, "a web address"),
    "smtp_host": (_HOST.fullmatch, "a mail server, such as smtp.example.com"),
    "smtp_user": (lambda v: len(v) <= 320, "a user name"),
    "smtp_password": (lambda v: len(v) <= 500, "a password"),
    "smtp_from": (_ADDRESS.fullmatch, "an email address to send from"),
    "smtp_to": (
        lambda v: len(v) < 2000 and all(_ADDRESS.fullmatch(a) for a in addresses(v)),
        "a list of email addresses to send to",
    ),
}


def addresses(typed: str) -> list[str]:
    """Email addresses typed one after another, by commas or spaces."""
    return [each for each in re.split(r"[,;\s]+", typed) if each]


def _option(key: str, value):
    if key in SWITCHES:
        return bool(value)
    if key in NUMBERS:
        low, high, _ = NUMBERS[key]
        return min(max(round(float(value)), low), high)
    if key in CHOICES and value in CHOICES[key]:
        return value
    if key in _TYPED and isinstance(value, str):
        fits, what = _TYPED[key]
        if value == "" or fits(value.strip()):
            return value if key == "smtp_password" else value.strip()
        raise ValueError(f"That isn't {what}.")
    raise ValueError(f"It can't have {str(value)[:40]!r} as its {key.replace('_', ' ')}.")


def options(choice) -> dict:
    """Raises ValueError."""
    if not isinstance(choice, dict):
        raise ValueError("The options have to be named one by one.")
    try:
        return {key: _option(key, value) for key, value in choice.items()}
    except TypeError as err:
        raise ValueError("One of those can't be read.") from err


def shown(kept: dict) -> dict:
    """The options as the page may have them: the mail server's password stays
    here, and the page is told only whether there is one."""
    password = kept.get("smtp_password", "")
    return {
        **{key: value for key, value in kept.items() if key != "smtp_password"},
        "smtp_password_set": bool(password),
    }
