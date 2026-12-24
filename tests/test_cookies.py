"""Tiles keeps its sign-in beside other apps at the same address: a browser
shares cookies between a host's ports, so each app needs names of its own."""

import pytest

import cookies
from tests.conftest import PASSWORD


def test_each_install_has_names_of_its_own():
    one, other = cookies.settings("one key"), cookies.settings("another key")
    assert one == cookies.settings("one key")
    for name in ("SESSION_COOKIE_NAME", "REMEMBER_COOKIE_NAME"):
        assert one[name].startswith("tiles_") and one[name] != other[name]


def test_another_apps_cookies_sign_nobody_out(app, client):
    client.set_cookie("session", "another-app")
    client.set_cookie("remember_token", "another-app")
    assert client.get("/").status_code == 200
    assert client.get_cookie("session").value == "another-app"
    assert client.get_cookie("remember_token").value == "another-app"


def test_the_names_stay_the_same_from_version_to_version():
    """Another name signs everyone out at the next update."""
    names = cookies.settings("one key")
    assert names["SESSION_COOKIE_NAME"] == "tiles_session_46806aaa"
    assert names["REMEMBER_COOKIE_NAME"] == "tiles_remember_46806aaa"


@pytest.fixture
def older(app, client):
    """A browser as 2.21.2 left it: signed in, under Flask's own names."""
    client.post("/logout")
    client.get("/login")
    with client.session_transaction() as held:
        token = held["_csrf"]
    form = {"username": "admin", "password": PASSWORD, "remember": "on", "_csrf": token}
    assert client.post("/login", data=form).status_code == 302
    config = app.app.config
    kept = {
        old: client.get_cookie(config[new]).value
        for old, new in (("session", "SESSION_COOKIE_NAME"), ("remember_token", "REMEMBER_COOKIE_NAME"))
    }

    def browser(*names, **others):
        fresh = app.app.test_client()
        for name, value in {**{name: kept[name] for name in names}, **others}.items():
            fresh.set_cookie(name, value)
        return fresh

    return browser


@pytest.mark.parametrize("held", [("session", "remember_token"), ("session",), ("remember_token",)])
def test_a_sign_in_by_an_older_version_is_kept(app, older, held):
    browser = older(*held)
    assert browser.get("/").status_code == 200
    assert not browser.get_cookie("session") and not browser.get_cookie("remember_token")
    assert browser.get_cookie(app.app.config["SESSION_COOKIE_NAME"])
    remembers = browser.get_cookie(app.app.config["REMEMBER_COOKIE_NAME"])
    assert bool(remembers) == ("remember_token" in held)
    assert browser.get("/").status_code == 200


def test_a_page_open_during_the_update_can_still_save(older):
    browser = older("session")
    with older("session") as same:
        same.get("/")
        with same.session_transaction() as held:
            token = held["_csrf"]
    assert browser.post("/api/account/password", json={}, headers={"X-CSRF": token}).status_code == 403


def test_another_apps_cookie_does_not_stop_it(older):
    browser = older("remember_token", session="another-app")
    assert browser.get("/").status_code == 200
    assert browser.get_cookie("session").value == "another-app"


def test_signing_out_leaves_no_older_sign_in_behind(older, client):
    for name in ("session", "remember_token"):
        client.set_cookie(name, older(name).get_cookie(name).value)
    assert client.post("/logout").status_code == 302
    assert client.get("/").status_code == 302


def test_an_older_sign_in_ends_with_its_password(app, older):
    browser = older("session", "remember_token")
    with app.app.app_context():
        user = app.User.find("admin")
        user.set_password(PASSWORD)  # hashed anew, so its stamp is another
        app.db.session.commit()
    assert browser.get("/").status_code == 302
