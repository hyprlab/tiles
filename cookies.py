"""The sign-in cookies: their names, and what a browser may do with them.

A browser keeps cookies by host and ignores the port. With Flask's own names,
"session" and "remember_token", every other app at the same address signed
Tiles out when it set its own, and Tiles signed it out. Named after the secret
key, each install has its own pair, a second Tiles included.

An update signs nobody out. So the names never change; and those of a browser
last signed in under Flask's names, by 2.21.2 or older, are moved to these.
"""

import hashlib

from flask import current_app, g, request, session
from flask_login import decode_cookie
from itsdangerous import BadSignature

OLD_SESSION, OLD_REMEMBER = "session", "remember_token"


def _suffix(secret_key: str) -> str:
    """The same for as long as the key is, so a restart signs nobody out."""
    return hashlib.blake2b(secret_key.encode(), digest_size=4).hexdigest()


def settings(secret_key: str) -> dict:
    """The app's configuration for both cookies."""
    suffix = _suffix(secret_key)
    return {
        "SESSION_COOKIE_NAME": f"tiles_session_{suffix}",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "REMEMBER_COOKIE_NAME": f"tiles_remember_{suffix}",
        "REMEMBER_COOKIE_HTTPONLY": True,
        "REMEMBER_COOKIE_SAMESITE": "Lax",
    }


def remembered() -> bool:
    """Whether this browser was asked to stay signed in."""
    return bool(request.cookies.get(current_app.config["REMEMBER_COOKIE_NAME"]))


def _old_session() -> dict | None:
    """What this install wrote under Flask's name; None for another app's."""
    signer = current_app.session_interface.get_signing_serializer(current_app)
    lasts = int(current_app.permanent_session_lifetime.total_seconds())
    try:
        return dict(signer.loads(request.cookies.get(OLD_SESSION, ""), max_age=lasts))
    except (BadSignature, TypeError, ValueError):
        return None


def carry_over():
    """Before anything asks who is signed in: take over a sign-in under the old
    names, unless there is one under the new. Whose it is, and that the password
    is still the same, is checked as for any other (User.from_session)."""
    old = _old_session()
    remembers = decode_cookie(request.cookies.get(OLD_REMEMBER, ""))
    g.old_cookies = [
        name for name, ours in ((OLD_SESSION, old), (OLD_REMEMBER, remembers)) if ours is not None
    ]
    names = (current_app.config["SESSION_COOKIE_NAME"], current_app.config["REMEMBER_COOKIE_NAME"])
    if not g.old_cookies or any(name in request.cookies for name in names):
        return
    session.update(old or {})
    if remembers:
        session.setdefault("_user_id", remembers)
        session["_remember"] = "set"  # Flask-Login writes the new one


def drop_old(resp):
    """The old ones go at once, or signing out would leave a sign-in behind. Only
    this install's: another app's of the same name are its own."""
    for name in g.get("old_cookies", []):
        resp.delete_cookie(name, httponly=True, samesite="Lax")
    return resp
