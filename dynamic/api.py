"""The Dynamic Dashboard's routes."""

from flask import Blueprint, jsonify, request

from dynamic import edits, machines


def _sent() -> dict:
    found = request.get_json(silent=True)
    return found if isinstance(found, dict) else {}


def _for_the_page(bp: Blueprint, dyn):
    @bp.get("/api/dynamic")
    def model():
        return jsonify(dyn.model())

    @bp.post("/api/dynamic/ready")
    def ready():
        dyn.kept.set(ready=bool(_sent().get("ready", True)))
        dyn.seen()
        return jsonify(dyn.model())

    @bp.post("/api/dynamic/options")
    def options():
        edits.set_options(dyn, _sent())
        return jsonify(dyn.model())

    @bp.post("/api/dynamic/ai-key")
    def ai_key():
        edits.set_ai_key(dyn, _sent())
        return jsonify(dyn.model())

    @bp.get("/api/dynamic/tank")
    def tank():
        return jsonify(edits.tank_shown(dyn))

    @bp.post("/api/dynamic/tank/<ident>")
    def decide(ident):
        item = edits.decide(dyn, ident, str(_sent().get("action") or ""))
        return jsonify(item=item, **edits.tank_shown(dyn))

    @bp.post("/api/dynamic/seen")
    def seen():
        dyn.seen()
        return jsonify(dyn.model())

    @bp.get("/api/dynamic/icon/<name>")
    def icon(name):
        return dyn.icons.serve(name)


def _for_the_setup(bp: Blueprint, dyn):
    """Each answers with everything the setup shows, as it is afterwards."""

    def then_show(change):
        def view(**where):
            change(**where)
            return jsonify(edits.setup(dyn))

        return view

    routes = (
        ("GET", "/api/dynamic/setup", "setup", lambda: None),
        ("POST", "/api/dynamic/scan", "scan", dyn.round),
        ("POST", "/api/dynamic/machines", "save_machine", lambda: edits.save_machine(dyn, _sent())),
        (
            "DELETE",
            "/api/dynamic/machines/<ident>",
            "remove_machine",
            lambda ident: edits.remove_machine(dyn, ident),
        ),
        ("POST", "/api/dynamic/sections", "save_sections", lambda: edits.save_sections(dyn, _sent())),
        ("POST", "/api/dynamic/apps", "say", lambda: edits.say(dyn, _sent())),
        ("POST", "/api/dynamic/homepage", "sort_homepage", lambda: edits.sort_homepage(dyn, _sent())),
    )
    for method, rule, name, change in routes:
        bp.add_url_rule(rule, name, then_show(change), methods=[method])


def blueprint(dyn) -> Blueprint:
    bp = Blueprint("dynamic", __name__)

    @bp.errorhandler(ValueError)
    @bp.errorhandler(machines.Unreachable)
    def refused(err):
        return jsonify(error=str(err)), 400

    @bp.errorhandler(OSError)
    def not_kept(err):
        return jsonify(error=f"Couldn't keep that: {err}"), 500

    _for_the_page(bp, dyn)
    _for_the_setup(bp, dyn)
    return bp
