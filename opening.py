"""Which view the app opens on, for everyone who signs in: one of those in the
bar, or wherever each browser was last. Chosen in Settings > Appearance, and
only for an address that doesn't name a view itself."""

from flask import Blueprint, jsonify, request

# The first is what it is until someone says: where this browser left off.
VIEWS = ("last", "dynamic", "dashboard", "tiles", "list")


def chosen(settings) -> str:
    found = settings.get("opens_on")
    return found if found in VIEWS else VIEWS[0]


def blueprint(settings) -> Blueprint:
    bp = Blueprint("opening", __name__)

    @bp.post("/api/opening")
    def choose():
        view = (request.get_json(silent=True) or {}).get("view")
        if view not in VIEWS:
            return jsonify(error="Choose one of the views in the list."), 400
        try:
            settings.set(opens_on=None if view == VIEWS[0] else view)
        except OSError as err:
            return jsonify(error=f"Couldn't save the setting: {err}"), 500
        return jsonify(view=view)

    return bp
