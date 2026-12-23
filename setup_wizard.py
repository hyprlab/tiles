"""First-run setup wizard.

Shown exactly once: while the instance has zero users, every request is
steered to /setup. The wizard creates the admin account in one POST and signs
it in, then hands over to the connection step, which finds the user's
services.yaml for them (see discovery.py) and records the one they pick.

Detection is exposed here as well as on /api/connection/detect, because the
wizard starts the scan while the user is still filling in the account form —
before there is any account to authenticate with. The route refuses to answer
once the instance has a user, so it is only ever reachable in the same window
as the wizard itself.

(Named setup_wizard.py rather than setup.py so it can't be mistaken for a
packaging script at the repo root.)
"""

import threading

from flask import (
    Blueprint,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import login_user

from account import clean_name, password_problem, username_problem
from models import User, db

bp = Blueprint("setup", __name__)

# Once we've seen a user, skip the DB check on every request (per process).
_completed = {"done": False}
# Held while the admin is created, so only one request can finish the setup.
_creating = threading.Lock()


def needs_setup() -> bool:
    if _completed["done"]:
        return False
    if db.session.query(User.id).first() is not None:
        _completed["done"] = True
        return False
    return True


@bp.route("/setup")
def wizard():
    if not needs_setup():
        return redirect(url_for("auth.login"))
    return render_template("setup.html")


@bp.route("/setup/detect")
def detect():
    """Pre-warm the services.yaml hunt while the account form is being filled in."""
    if not needs_setup():
        return jsonify(error="This instance is already set up."), 409
    run = current_app.config.get("DETECT_CONNECTION")
    if not run:
        return jsonify(error="Detection is unavailable."), 503
    return jsonify(run(request.args.get("refresh") == "1"))


@bp.route("/setup", methods=["POST"])
def submit():
    if not needs_setup():
        return jsonify(error="This instance is already set up."), 409
    data = request.get_json(silent=True) or {}

    username = (data.get("username") or "").strip()
    password = data.get("password") or ""
    if problem := username_problem(username) or password_problem(password, data.get("confirm") or ""):
        return jsonify(error=problem), 400

    admin = User(
        username=username,
        is_admin=True,
        name=clean_name(data.get("name")),
    )
    admin.set_password(password)
    # The check at the top is stale by now: other requests ran while this one
    # sent its body, which a client can delay for as long as it likes.
    with _creating:
        db.session.rollback()  # look again, not at what that check saw
        if not needs_setup():
            return jsonify(error="This instance is already set up."), 409
        db.session.add(admin)
        db.session.commit()
        _completed["done"] = True

    login_user(admin, remember=True)
    return jsonify(ok=True)
