"""The routes: /api/connect/v1 for the other app, which sends its token and has
no session, and /api/punchdown for Settings > Punchdown."""

from functools import wraps

from flask import Blueprint, jsonify, request

from connect import services
from connect.access import Access
from connect.changes import Changes

VERSION = "/api/connect/v1"
NOT_LET_IN = "This connection link isn't in use any more. Make a new one in Tiles under Settings > Punchdown."
READ_ONLY = "Tiles doesn't let Punchdown change it. That is in Tiles under Settings > Punchdown."
# Reached without a session: each asks for the token instead.
FOR_PROGRAMS = {"connect.hello", "connect.listed", "connect.change", "connect.remove"}


def _sent() -> dict:
    found = request.get_json(silent=True)
    return found if isinstance(found, dict) else {}


def _guarded(access: Access, writes: bool = False):
    def guard(view):
        @wraps(view)
        def guarded(**where):
            if not access.let_in(request.headers.get("Authorization")):
                return jsonify(error=NOT_LET_IN), 401
            if writes and not access.may_change:
                return jsonify(error=READ_ONLY), 403
            return view(**where)

        return guarded

    return guard


def _for_the_app(bp: Blueprint, access: Access, told: services.Services, version: str):
    changes = Changes(told.dyn, told)

    @bp.post(f"{VERSION}/hello")
    @_guarded(access)
    def hello():
        access.met(_sent().get("url"))
        return jsonify(app="tiles", version=version, may_change=access.may_change)

    @bp.get(f"{VERSION}/services")
    @_guarded(access)
    def listed():
        found = {"services": told.all(), "may_change": access.may_change, "version": version}
        answer = jsonify(found)
        answer.set_etag(services.revision(found))
        return answer.make_conditional(request)

    @bp.post(f"{VERSION}/services/<ident>")
    @_guarded(access, writes=True)
    def change(ident):
        sent = _sent()
        return jsonify(changes.change(ident, sent.get("changes"), sent.get("was")))

    @bp.delete(f"{VERSION}/services/<ident>")
    @_guarded(access, writes=True)
    def remove(ident):
        changes.remove(ident)
        return jsonify(ok=True)


def _for_the_page(bp: Blueprint, access: Access):
    @bp.get("/api/punchdown")
    def shown():
        return jsonify(access.shown())

    @bp.post("/api/punchdown/link")
    def link():
        made = access.make(str(_sent().get("origin") or request.host_url))
        return jsonify(link=made, **access.shown())

    @bp.post("/api/punchdown/options")
    def options():
        access.allow(_sent().get("may_change"))
        return jsonify(access.shown())

    @bp.delete("/api/punchdown")
    def end():
        access.end()
        return jsonify(access.shown())


def blueprint(dyn, access: Access, version: str) -> Blueprint:
    bp = Blueprint("connect", __name__)

    @bp.errorhandler(services.Refused)
    def refused(err):
        return jsonify(error=err.message), err.status

    _for_the_app(bp, access, services.Services(dyn, access), version)
    _for_the_page(bp, access)
    return bp
