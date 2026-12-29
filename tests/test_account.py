"""The account: its profile, its password, signing in with either name, the
sessions a new password ends, and the column an older database lacks."""

import pytest
from sqlalchemy import inspect, text

from .conftest import PASSWORD


@pytest.fixture
def admin(app):
    """The test account, put back as it was after each test."""
    from models import User, db

    yield
    with app.app.app_context():
        user = User.query.filter_by(is_admin=True).first()
        user.username, user.name, user.email = "admin", None, None
        user.set_password(PASSWORD)
        db.session.query(User).filter(User.id != user.id).delete()
        db.session.commit()


def browser(app, login, password, **more):
    """Another browser, after trying to sign in: (its client, the answer)."""
    other = app.app.test_client()
    other.get("/login")
    with other.session_transaction() as session:
        token = session["_csrf"]
    return other, other.post("/login", data={"_csrf": token, "username": login, "password": password, **more})


def sign_in(app, login, password):
    return browser(app, login, password)[1]


def stored(app):
    from models import User

    with app.app.app_context():
        user = User.query.filter_by(is_admin=True).first()
        return user.username, user.name, user.email


def test_saving_the_profile(app, client, admin):
    resp = client.post(
        "/api/account", json={"name": "  Ada Lovelace ", "username": "ada", "email": "ada@example.com"}
    )
    assert resp.get_json() == {
        "name": "Ada Lovelace",
        "username": "ada",
        "email": "ada@example.com",
        "display_name": "Ada Lovelace",
    }
    assert stored(app) == ("ada", "Ada Lovelace", "ada@example.com")
    page = client.get("/").data.decode()
    assert '<span class="user-name" id="account-name">Ada Lovelace</span>' in page
    assert '<span class="user-email" id="account-sub">ada@example.com</span>' in page


def test_with_no_name_or_email_the_username_stands_in(app, client, admin):
    resp = client.post("/api/account", json={"name": " ", "username": "ada", "email": ""})
    assert resp.get_json()["display_name"] == "ada"
    assert stored(app) == ("ada", None, None)
    assert '<span class="user-email" id="account-sub">@ada</span>' in client.get("/").data.decode()


@pytest.mark.parametrize(
    "body, error",
    [
        ({"username": ""}, "Pick a username with no spaces."),
        ({"username": "ada lovelace"}, "Pick a username with no spaces."),
        ({"username": "x" * 81}, "Pick a username with no spaces."),
        ({"username": "ada", "email": "ada"}, "That doesn't look like an email address."),
        ({"username": "ada", "email": "ada@example"}, "That doesn't look like an email address."),
        ({"username": "Grace"}, "Another account already signs in with that username."),
        (
            {"username": "ada", "email": "GRACE@example.com"},
            "Another account already signs in with that email.",
        ),
    ],
)
def test_a_profile_that_cannot_be_saved(app, client, admin, body, error):
    from models import User, db

    with app.app.app_context():
        other = User(username="grace", email="grace@example.com")
        other.set_password("password1")
        db.session.add(other)
        db.session.commit()
    resp = client.post("/api/account", json=body)
    assert resp.status_code == 400 and resp.get_json() == {"error": error}
    assert stored(app) == ("admin", None, None)


def test_signing_in_with_the_username_or_the_email(app, client, admin):
    client.post("/api/account", json={"username": "ada", "email": "Ada@Example.com"})
    assert sign_in(app, "ADA", PASSWORD).status_code == 302
    assert sign_in(app, "ada@example.com", PASSWORD).status_code == 302
    assert sign_in(app, "admin", PASSWORD).status_code == 401


@pytest.mark.parametrize(
    "body, status, error",
    [
        (
            {"current": "wrong", "new": "password2", "confirm": "password2"},
            403,
            "Your current password is wrong.",
        ),
        ({"new": "password2", "confirm": "password2"}, 403, "Your current password is wrong."),
        (
            {"current": PASSWORD, "new": "short", "confirm": "short"},
            400,
            "Passwords need at least 8 characters.",
        ),
        ({"current": PASSWORD, "new": "password2", "confirm": "password3"}, 400, "Passwords don't match."),
    ],
)
def test_a_password_that_cannot_be_changed(app, client, admin, body, status, error):
    resp = client.post("/api/account/password", json=body)
    assert resp.status_code == status and resp.get_json() == {"error": error}
    assert sign_in(app, "admin", PASSWORD).status_code == 302


def test_changing_the_password_ends_every_other_session(app, client, admin):
    elsewhere = browser(app, "admin", PASSWORD)[0]
    assert elsewhere.get("/").status_code == 200

    body = {"current": PASSWORD, "new": "password2", "confirm": "password2"}
    assert client.post("/api/account/password", json=body).get_json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert client.post("/api/account", json={"username": "admin"}).status_code == 200
    assert elsewhere.get("/").status_code == 302
    assert sign_in(app, "admin", PASSWORD).status_code == 401
    assert sign_in(app, "admin", "password2").status_code == 302


@pytest.mark.parametrize("asked", [True, False])
def test_a_new_password_keeps_the_browser_as_remembered_as_it_was(app, admin, asked):
    here = browser(app, "admin", PASSWORD, **({"remember": "on"} if asked else {}))[0]
    with here.session_transaction() as session:
        headers = {"X-CSRF": session["_csrf"]}
    body = {"current": PASSWORD, "new": "password2", "confirm": "password2"}
    assert here.post("/api/account/password", json=body, headers=headers).status_code == 200
    # Closing the browser drops the session cookie and leaves the remembered one.
    here.delete_cookie(app.app.config["SESSION_COOKIE_NAME"])
    assert here.get("/").status_code == (200 if asked else 302)


def test_a_session_from_before_the_stamp_signs_in_again(app, client, admin):
    with client.session_transaction() as session:
        session["_user_id"] = session["_user_id"].split(".")[0]
    assert client.get("/").status_code == 302


def test_an_older_database_gains_the_email_column(app, admin):
    from models import db, upgrade

    with app.app.app_context():
        with db.engine.begin() as conn:
            conn.execute(text("ALTER TABLE users DROP COLUMN email"))
        assert "email" not in {c["name"] for c in inspect(db.engine).get_columns("users")}
        upgrade()
        assert "email" in {c["name"] for c in inspect(db.engine).get_columns("users")}


def test_sign_out_asks_first(client):
    html = client.get("/").get_data(as_text=True)
    assert 'popovertarget="sign-out-ask"' in html and "Sign out of Tiles?" in html
    assert "ui/js/popover.js" in html  # what places the question over the account card
