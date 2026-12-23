"""The first run makes one admin, however the requests are timed."""

import io
import json
import threading

import pytest

from .conftest import PASSWORD


@pytest.fixture
def fresh(app):
    """The app before anyone set it up; the other tests' account comes back after."""
    import setup_wizard
    from models import User, db

    def empty():
        with app.app.app_context():
            db.session.query(User).delete()
            db.session.commit()
        setup_wizard._completed["done"] = False

    empty()
    yield app.app
    empty()


def visitor(fresh):
    client = fresh.test_client()
    client.get("/setup")
    with client.session_transaction() as session:
        return client, {"X-CSRF": session["_csrf"]}


def account(name):
    return {"username": name, "password": PASSWORD, "confirm": PASSWORD}


def usernames(fresh):
    from models import User

    with fresh.app_context():
        return [user.username for user in User.query]


class HeldBody(io.BytesIO):
    """A request body that arrives only after something else has happened."""

    def __init__(self, data, first):
        super().__init__(data)
        self.first = first

    def _wait(self):
        if self.first:
            first, self.first = self.first, None
            thread = threading.Thread(target=first)
            thread.start()
            thread.join()

    def read(self, *args):
        self._wait()
        return super().read(*args)

    def readinto(self, buffer):
        self._wait()
        return super().readinto(buffer)


def test_a_request_held_open_during_setup_gets_no_account(fresh):
    """Its headers came before the owner finished the wizard, its body after."""
    (owner, csrf), (late, late_csrf), codes = visitor(fresh), visitor(fresh), []
    data = json.dumps(account("late")).encode()
    body = HeldBody(
        data, lambda: codes.append(owner.post("/setup", json=account("owner"), headers=csrf).status_code)
    )
    held = late.post(
        "/setup",
        input_stream=body,
        content_length=len(data),
        content_type="application/json",
        headers=late_csrf,
    )
    assert codes == [200] and held.status_code == 409
    assert usernames(fresh) == ["owner"]


def test_requests_at_once_make_one_admin(fresh):
    visitors = [visitor(fresh) for _ in range(4)]
    together, codes = threading.Barrier(len(visitors)), []

    def go(n, client, csrf):
        together.wait()
        codes.append(client.post("/setup", json=account(f"user{n}"), headers=csrf).status_code)

    threads = [threading.Thread(target=go, args=(n, *each)) for n, each in enumerate(visitors)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(codes) == [200, 409, 409, 409]
    assert len(usernames(fresh)) == 1
