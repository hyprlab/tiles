"""The machines of the Dynamic Dashboard as the browser tests say they are
(served.py reads the same files), and getting to its parts of the page."""

import json
import shutil

from playwright.sync_api import expect

TOKEN = "t" * 48
SERVICES = """---
- Media:
  - Films:
      href: http://nas.test:32400
      description: Films and series
  - Sonarr:
      icon: sonarr.svg
      href: http://nas.test:8989
- Network:
  - Router:
      href: http://router.lan
"""


def running(name, image, port=None):
    ports = [{"public": port, "private": port, "local": False}] if port else []
    found = {
        "id": (name * 12)[:12],
        "name": name,
        "image": image,
        "state": "running",
        "health": "",
        "status": "",
    }
    return {**found, "network": "bridge", "ports": ports, "labels": {}}


NAS = [
    running("plex", "lscr.io/linuxserver/plex", 32400),
    running("sonarr", "lscr.io/linuxserver/sonarr", 8989),
    running("garage", "acme/garage:dev", 5000),
    running("db", "postgres:16"),
]


class Lab:
    """The machines, as the tests say they are."""

    def __init__(self, site, server):
        self.site, self.http, self.url = site, server["http"], server["url"] + "/api/dynamic"
        self.folder = site.config.parent / "machines"
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir()
        self.has("nas.test", NAS)
        site.write("services", SERVICES)
        site.write("bookmarks", "---\n")

    def has(self, address, containers):
        (self.folder / f"{address}.json").write_text(json.dumps(containers))

    def later(self, minutes):
        (self.folder / "clock").write_text(str(minutes * 60))
        self.scan()

    def scan(self):
        assert self.http.post(self.url + "/scan").ok

    def post(self, path, body):
        answer = self.http.post(self.url + path, json=body)
        assert answer.ok, answer.text
        return answer.json()

    def ready(self, way="purpose"):
        """Set up, as the setup would leave it."""
        self.post("/machines", {"url": "nas.test", "token": TOKEN})
        self.post("/sections", {"preset": way})
        self.post("/ready", {})

    def manual(self, name="Favorites"):
        """A manual section, first, beside the automatic ones."""
        kept = self.http.get(self.url + "/setup").json()["kept"]
        self.post("/sections", {"sections": [{"id": "fav", "name": name, "manual": True}, *kept]})

    def gone(self, name):
        """A container is no longer there, for longer than is waited."""
        self.has("nas.test", [each for each in NAS if each["name"] != name])
        self.scan()
        self.later(11)


def dynamic(site):
    page = site.open("/?view=dynamic")
    expect(page.locator(".topbar [data-layout=dynamic]")).to_have_attribute("aria-pressed", "true")
    return page


def settings(page):
    """Settings > Dynamic. Beside a dashboard the sidebar is a drawer."""
    page.click("#menu-open")
    page.click("[data-settings]")
    page.click("#tab-dynamic")
