"""The signed-in account: its name, username and email, and its password.

The rules for a username and a password are here once, for this and for the
first-run wizard (setup_wizard.py).
"""

import re

from flask import Blueprint, jsonify, request, session
from flask_login import current_user, login_user

from models import User, db

bp = Blueprint("account", __name__)

MIN_PASSWORD = 8
MAX_USERNAME = 80
MAX_NAME = 120
MAX_EMAIL = 254
EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


def username_problem(username: str) -> str | None:
    if not username or len(username) > MAX_USERNAME or " " in username:
        return "Pick a username with no spaces."
    return None


def password_problem(password: str, confirm: str) -> str | None:
    if len(password) < MIN_PASSWORD:
        return "Passwords need at least %d characters." % MIN_PASSWORD
    if password != confirm:
        return "Passwords don't match."
    return None


def clean_name(name) -> str | None:
    return (name or "").strip()[:MAX_NAME] or None


def taken(login: str) -> bool:
    """Another account already signs in with this, as its username or email."""
    found = User.find(login)
    return found is not None and found.id != current_user.id


def profile_problem(username: str, email: str) -> str | None:
    if problem := username_problem(username):
        return problem
    if email and (len(email) > MAX_EMAIL or not EMAIL.fullmatch(email)):
        return "That doesn't look like an email address."
    if taken(username):
        return "Another account already signs in with that username."
    if email and taken(email):
        return "Another account already signs in with that email."
    return None


def described(user: User) -> dict:
    return {
        "name": user.name or "",
        "username": user.username,
        "email": user.email or "",
        "display_name": user.display_name,
    }


@bp.post("/api/account")
def profile():
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip()
    email = (data.get("email") or "").strip()
    if problem := profile_problem(username, email):
        return jsonify(error=problem), 400
    user = current_user._get_current_object()
    user.username, user.email, user.name = username, email or None, clean_name(data.get("name"))
    db.session.commit()
    return jsonify(described(user))


@bp.post("/api/account/password")
def change_password():
    data = request.get_json(silent=True) or {}
    if not current_user.check_password(data.get("current") or ""):
        return jsonify(error="Your current password is wrong."), 403
    new = data.get("new") or ""
    if problem := password_problem(new, data.get("confirm") or ""):
        return jsonify(error=problem), 400
    user = current_user._get_current_object()
    user.set_password(new)
    db.session.commit()
    # Every other session of the account ends with the old password (see
    # User.get_id); this one carries on under the new one.
    csrf = session.get("_csrf")
    login_user(user, remember=bool(request.cookies.get("remember_token")))
    if csrf:
        session["_csrf"] = csrf
    return jsonify(ok=True)
