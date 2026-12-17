"""A machine that says what it is told to, for the Dynamic Dashboard's tests of
its routes. Loaded for every test as a plugin (conftest.py)."""

import pytest

from dynamic import machines, scan

TOKEN = "t" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 80
SERVICES = """---
- Media:
    - Films: {href: "http://10.0.0.5:32400", icon: plex.svg}
- Network:
    - Printer: {href: "http://printer.lan"}
"""


def listed(name, image, public=None, state="running"):
    ports = [{"public": public, "private": public, "local": False}] if public else []
    found = {"id": (name * 12)[:12], "name": name, "image": image, "state": state, "health": "", "status": ""}
    return {**found, "network": "bridge", "ports": ports, "labels": {}}


class Lab:
    """A machine that says what it is told to, and the routes."""

    def __init__(self, client, dyn):
        self.client, self.dyn, self.now, self.down, self.looked = client, dyn, 1000.0, False, []
        self.starting = set()  # the containers that don't answer yet
        self.beats = {}  # ip -> whether a device there answers between looks; unsaid, nothing
        self.asked = []  # what was asked of devices between looks
        self.running = [
            listed("plex", "plex", 32400),
            listed("mine", "acme/mine", 8080),
            listed("db", "postgres:16"),
        ]

    def post(self, path, body=None):
        return self.client.post(f"/api/dynamic{path}", json=body or {})

    def delete(self, path):
        return self.client.delete(f"/api/dynamic{path}").get_json()

    def get(self, path=""):
        return self.client.get(f"/api/dynamic{path}").get_json()

    def round(self, later=60.0):
        self.now += later
        return self.dyn.round()

    def entries(self):
        """services.yaml's entries by name, each with what it is."""
        return {each["name"]: each for each in self.get()["entries"]}

    def unplaced(self, everything=False):
        """What was found that no entry is: by name, the background left out unless asked."""
        found = self.get("/setup")["unplaced"]
        return [app["name"] for app in found if everything or not app["background"]]

    def survey(self, machine, docker):
        if self.down:
            raise machines.Unreachable("Nothing answers.")
        return {"version": scan.VERSION, "host": {"name": "nas"}, "containers": list(self.running)}

    def pulse(self, machine, targets):
        self.asked.append(list(targets))
        return {ip: self.beats[ip] for ip, _ in targets if ip in self.beats}

    def look(self, machine, docker, ident, port):
        self.looked.append(ident)
        if ident in self.starting:
            return {"web": None, "icon": None}
        return {
            "web": {"private": port, "scheme": "http"},
            "icon": ("png", PNG) if ident.startswith("mine") else None,
        }


@pytest.fixture
def lab(app, client, config, monkeypatch):
    dyn = app.dynamic
    for key in dyn.kept.all():
        dyn.kept.set(**{key: None})
    dyn.live, dyn.heard, dyn.at, dyn.asked_at = {}, {}, 0.0, 0.0
    dyn.found_at, dyn.around = 0.0, {}
    dyn.icons.tree = lambda: ({"svg": ["plex.svg", "sonarr.svg"]}, False)
    dyn.icons._library = (0.0, set())
    lab = Lab(client, dyn)
    monkeypatch.setattr(machines, "scan", lab.survey)
    monkeypatch.setattr(machines, "look", lab.look)
    monkeypatch.setattr(machines, "pulse", lab.pulse)
    monkeypatch.setattr(dyn, "clock", lambda: lab.now)
    (config / "services.yaml").write_text(SERVICES)
    yield lab
    # Nothing is left for the rounds that go on by themselves.
    dyn.kept.set(machines=None)


@pytest.fixture
def nas(lab):
    answer = lab.post("/machines", {"url": "10.0.0.5", "token": TOKEN})
    assert answer.status_code == 200
    return answer.get_json()
