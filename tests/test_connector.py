"""The connector: read only, and only for whoever has the token."""

import base64
import importlib

import pytest
import requests

from dynamic import links, machines, notify, scan

TOKEN = "k" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 80


@pytest.fixture
def connector(monkeypatch):
    monkeypatch.setenv("TILES_TOKEN", TOKEN)
    import dynamic.connector as module

    module = importlib.reload(module)
    monkeypatch.setattr(module.scan, "survey", lambda docker: {"version": scan.VERSION, "containers": []})
    found = {"web": {"private": 80, "scheme": "http"}, "icon": ("png", PNG)}
    monkeypatch.setattr(module.look, "look", lambda docker, ident, port: {**found, "asked": (ident, port)})
    return module


def test_nothing_is_said_without_the_token(connector):
    client = connector.app.test_client()
    assert client.get("/v1/health").get_json() == {"ok": True, "version": scan.VERSION}
    for headers in ({}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}):
        assert client.get("/v1/scan", headers=headers).status_code == 401
    assert client.get("/v1/scan", headers={"Authorization": f"Bearer {TOKEN}"}).get_json()["containers"] == []


def test_it_answers_about_one_container_and_takes_no_commands(connector):
    client = connector.app.test_client()
    client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {TOKEN}"
    found = client.get("/v1/look/0123456789ab?port=80").get_json()
    assert found["web"] == {"private": 80, "scheme": "http"}
    assert base64.b64decode(found["icon"]["data"]) == PNG and found["icon"]["kind"] == "png"
    assert client.get("/v1/look/..%2F..%2Fimages").status_code in (400, 404)
    assert client.get("/v1/look/not-an-id").status_code == 400
    for method in (client.post, client.put, client.delete):
        assert method("/v1/scan").status_code == 405
    assert sorted(rule.rule for rule in connector.app.url_map.iter_rules() if rule.endpoint != "static") == [
        "/v1/discover",
        "/v1/health",
        "/v1/look/<ident>",
        "/v1/pulse",
        "/v1/scan",
    ]


def test_it_looks_around_its_network_only_when_its_machine_says_so(connector, monkeypatch):
    client = connector.app.test_client()
    said = {"Authorization": f"Bearer {TOKEN}"}
    monkeypatch.setattr(connector.discover, "find", lambda: {"gateway": "10.0.0.1", "devices": []})
    monkeypatch.delenv("TILES_DISCOVER", raising=False)
    refused = client.get("/v1/discover", headers=said)
    assert refused.status_code == 403 and "TILES_DISCOVER=1" in refused.get_json()["error"]
    monkeypatch.setenv("TILES_DISCOVER", "1")
    assert client.get("/v1/discover", headers=said).get_json() == {"gateway": "10.0.0.1", "devices": []}
    assert client.get("/v1/discover").status_code == 401


def test_it_refuses_to_start_with_no_token_to_speak_of(connector, monkeypatch):
    monkeypatch.setattr(connector, "TOKEN", "short")
    with pytest.raises(SystemExit):
        connector.main()
    assert (
        connector.app.test_client().get("/v1/scan", headers={"Authorization": "Bearer short"}).status_code
        == 401
    )


class Answer:
    def __init__(self, status=200, body=None):
        self.status_code, self.ok, self.body = status, status < 400, body

    def json(self):
        if self.body is None:
            raise ValueError
        return self.body


def test_an_address_is_the_connectors_own_https_unless_it_says_otherwise():
    nas = machines.cleaned({"url": "nas.lan", "token": TOKEN})
    # The connector's own HTTPS, with the certificate its token makes.
    assert nas["url"] == "https://nas.lan:5599" and nas["address"] == "nas.lan" and nas["proxy"] is False
    # A whole https:// address is a proxy with a certificate of its own; http:// is plain.
    proxy = machines.cleaned({"url": "https://nas.lan/", "token": TOKEN})
    assert proxy["url"] == "https://nas.lan:443" and proxy["proxy"] is True
    assert machines.cleaned({"url": "http://nas.lan", "token": TOKEN})["url"] == "http://nas.lan:5599"
    # A port typed beside the address, unless the address has one of its own.
    assert machines.cleaned({"url": "nas.lan", "port": 5600, "token": TOKEN})["url"] == "https://nas.lan:5600"
    assert (
        machines.cleaned({"url": "nas.lan:7000", "port": "5600", "token": TOKEN})["url"]
        == "https://nas.lan:7000"
    )
    for bad in ("many", 0, 70000):
        with pytest.raises(ValueError, match="The port is a number"):
            machines.cleaned({"url": "nas.lan", "port": bad, "token": TOKEN})


def test_tiles_asks_with_the_token_and_says_what_went_wrong(monkeypatch):
    nas = machines.cleaned({"url": "nas.lan", "token": TOKEN})
    asked = []

    def get(url, token, pinned, wait):
        asked.append((url, token, pinned))
        return answers.pop(0)

    monkeypatch.setattr(machines, "_get", get)
    icon = {"kind": "png", "data": base64.b64encode(PNG).decode()}
    answers = [
        Answer(body={"version": scan.VERSION, "containers": []}),
        Answer(body={"web": None, "icon": icon, "page": {"name": " Garage\n Logbook ", "x": 1}}),
    ]
    assert machines.scan(nas, None)["encrypted"] is True
    # What a page says of itself comes as plain text, and only that.
    page = {"name": "Garage Logbook", "description": ""}
    assert machines.look(nas, None, "abc", 80) == {"web": None, "icon": ("png", PNG), "page": page}
    assert asked == [
        ("https://nas.lan:5599/v1/scan", TOKEN, True),
        ("https://nas.lan:5599/v1/look/abc?port=80", TOKEN, True),
    ]
    answers = [
        Answer(401, {}),
        Answer(body=None),
        Answer(body={"version": 99, "containers": []}),
        Answer(502, {"error": "No Docker."}),
    ]
    for words in ("different token", "isn't a Tiles connector", "another version", "No Docker."):
        with pytest.raises(machines.Unreachable, match=words):
            machines.scan(nas, None)

    def nobody(url, token, pinned, wait):
        raise requests.ConnectionError

    monkeypatch.setattr(machines, "_get", nobody)
    with pytest.raises(machines.Unreachable, match="Nothing answers at https://nas.lan:5599"):
        machines.scan(nas, None)


def test_only_a_site_monitor_is_called_on(monkeypatch):
    monkeypatch.setattr(links.probes, "visit", lambda url: {"up": True, "text": url})
    rows = [
        {"entry": {"key": "a", "href": "http://10.0.0.5", "monitor": ""}, "found": None},
        {
            "entry": {"key": "b", "href": "https://1.1.1.1", "monitor": "https://1.1.1.1/health"},
            "found": None,
        },
        {
            "entry": {"key": "c", "href": "http://nas.lan", "monitor": "http://nas.lan"},
            "found": {"key": "c:1"},
        },
    ]
    assert links.ask(links.watched(rows)) == {"b": {"up": True, "text": "https://1.1.1.1/health"}}


def test_what_begins_to_wait_is_posted_where_asked(monkeypatch):
    sent = []
    monkeypatch.setattr(requests, "post", lambda url, **more: sent.append((url, more)) or Answer())
    item = {
        "id": "1",
        "kind": "missing",
        "key": "c:m:x",
        "name": "Plex",
        "where": "nas",
        "at": 0,
        "status": "waiting",
    }
    assert (
        notify.send({"notify_url": ""}, [item]) is False
        and notify.send({"notify_app": True, "notify_url": "http://x"}, []) is False
        and notify.send({"notify_url": "http://hook"}, [item]) is False  # switched off
    )
    assert (
        notify.send({"notify_app": True, "notify_url": "http://hook", "notify_format": "json"}, [item])
        is True
    )
    assert sent[0][1]["json"]["title"] == "Tiles: Plex is gone from nas"
    assert sent[0][1]["json"]["content"] == sent[0][1]["json"]["message"]
    assert (
        notify.send(
            {"notify_app": True, "notify_url": "http://ntfy/topic", "notify_format": "text"}, [item, item]
        )
        is True
    )
    assert sent[1][1]["headers"]["Title"] == "2 things changed on your machines"

    def fails(url, **more):
        raise requests.ConnectionError

    monkeypatch.setattr(requests, "post", fails)
    assert notify.send({"notify_app": True, "notify_url": "http://hook"}, [item]) is False


def test_it_says_whether_devices_answer_only_when_its_machine_looks_around(connector, monkeypatch):
    client = connector.app.test_client()
    said = {"Authorization": f"Bearer {TOKEN}"}
    asked = []
    monkeypatch.setattr(
        connector.pulse, "answers", lambda ip, ports: asked.append((ip, ports)) or ip == "10.0.0.4"
    )
    monkeypatch.delenv("TILES_DISCOVER", raising=False)
    assert client.get("/v1/pulse?at=10.0.0.4:443", headers=said).status_code == 403
    monkeypatch.setenv("TILES_DISCOVER", "1")
    found = client.get("/v1/pulse?at=10.0.0.4:443,3306&at=10.0.0.9:&at=1.1.1.1:443", headers=said).get_json()
    assert found == {"answers": {"10.0.0.4": True, "10.0.0.9": False}}
    assert asked == [("10.0.0.4", [443]), ("10.0.0.9", [])]
    assert client.get("/v1/pulse?at=10.0.0.4:443").status_code == 401
