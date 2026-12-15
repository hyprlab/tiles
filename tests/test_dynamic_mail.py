"""Notifications by email: the mail server's details, checked and kept with the
password never sent back to the page, a test email, and each new notification
emailed as it is posted."""

import smtplib

import pytest

from dynamic import choices, mail, notify
from tests.dynamic_lab import listed

SERVER = {
    "smtp_host": "smtp.example.com",
    "smtp_port": 465,
    "smtp_security": "ssl",
    "smtp_user": "tiles",
    "smtp_password": " secret ",
    "smtp_from": "tiles@example.com",
    "smtp_to": "me@example.com, you@example.com",
}


class Server:
    """A mail server that keeps what it is sent, or refuses as told."""

    sent: list = []
    refuse = None

    def __init__(self, host, port, timeout=None, context=None):
        self.where, self.steps = (host, port), []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, context=None):
        self.steps.append("starttls")

    def login(self, user, password):
        if Server.refuse:
            raise Server.refuse
        self.steps.append(("login", user, password))

    def send_message(self, message):
        Server.sent.append((self.where, self.steps, message))


@pytest.fixture
def server(monkeypatch):
    Server.sent, Server.refuse = [], None
    monkeypatch.setattr(smtplib, "SMTP", Server)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Server)
    monkeypatch.setattr(mail, "background", lambda run: run())  # at once, to be seen
    return Server


def test_the_details_are_checked_and_the_password_stays_on_the_server(lab):
    shown = lab.post("/options", SERVER).get_json()["options"]
    assert "smtp_password" not in shown and shown["smtp_password_set"] is True
    assert shown["smtp_host"] == "smtp.example.com" and shown["smtp_port"] == 465
    assert lab.dyn.options()["smtp_password"] == " secret "  # as typed, spaces and all
    for wrong in ({"smtp_from": "nobody"}, {"smtp_to": "me@example.com, nope"}, {"smtp_host": "bad host"}):
        answer = lab.post("/options", wrong)
        assert answer.status_code == 400 and answer.get_json()["error"].startswith("That isn't")
    assert lab.post("/options", {"smtp_password": ""}).get_json()["options"]["smtp_password_set"] is False


def test_a_test_email_says_whether_it_went(lab, server):
    answer = lab.post("/options/test-email")
    assert answer.status_code == 400 and "Fill in the mail server" in answer.get_json()["error"]
    lab.post("/options", SERVER)
    assert lab.post("/options/test-email").get_json() == {"ok": True}
    ((where, steps, message),) = server.sent
    assert where == ("smtp.example.com", 465) and steps == [("login", "tiles", " secret ")]
    assert message["To"] == "me@example.com, you@example.com" and message["Subject"] == "Tiles: a test email"
    server.refuse = smtplib.SMTPAuthenticationError(535, b"no")
    answer = lab.post("/options/test-email")
    assert answer.get_json()["error"] == "The mail server refused the user name or password."


def test_starttls_comes_before_signing_in(server):
    options = {**choices.DEFAULTS, **SERVER, "smtp_security": "starttls", "smtp_port": 587}
    assert mail.test(options) == ""
    assert server.sent[0][1] == ["starttls", ("login", "tiles", " secret ")]


def test_each_new_notification_is_emailed(lab, nas, server):
    lab.post("/options", {**SERVER, "notify_email": True})
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    ((_, _, message),) = server.sent
    assert message["Subject"] == "Tiles: Sonarr was found on nas"
    assert "Sonarr was found on nas." in message.get_content()


def test_without_a_mail_server_nothing_is_emailed(server):
    notify.send(
        dict(choices.DEFAULTS),
        [
            {
                "kind": "machine",
                "key": "m:x",
                "name": "nas",
                "where": "nas",
                "status": "waiting",
                "at": 0,
                "id": "x",
            }
        ],
    )
    assert server.sent == []


def test_a_mail_server_that_is_switched_off_sends_nothing(lab, nas, server):
    lab.post("/options", SERVER)
    assert lab.get()["options"]["notify_email"] is False
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    assert server.sent == []
