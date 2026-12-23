"""Tiles keeps its sign-in beside other apps at the same address: a browser
shares cookies between a host's ports, so each app needs names of its own."""

import cookies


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
