"""The sign-in cookies: their names, and what a browser may do with them.

A browser keeps cookies by host and ignores the port. With Flask's own names,
"session" and "remember_token", every other app at the same address signed
Tiles out when it set its own, and Tiles signed it out. Named after the secret
key, each install has its own pair, a second Tiles included.
"""

import hashlib

from flask import current_app, request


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
