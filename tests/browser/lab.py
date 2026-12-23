"""The machines as the browser tests say they are (served.py reads the same
files), and getting to Found services, the bin and Settings > Machines."""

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

    def finds(self, address, devices):
        (self.folder / f"{address}.devices.json").write_text(json.dumps(devices))

    def later(self, minutes):
        (self.folder / "clock").write_text(str(minutes * 60))
        self.scan()

    def scan(self):
        assert self.http.post(self.url + "/scan").ok

    def post(self, path, body):
        answer = self.http.post(self.url + path, json=body)
        assert answer.ok, answer.text
        return answer.json()

    def connect(self, discover=False):
        """nas.test connected, as Settings > Machines would leave it; discover:
        with Find devices on."""
        self.post("/machines", {"url": "nas.test", "token": TOKEN, "discover": discover})

    def setup(self):
        return self.http.get(self.url + "/setup").json()

    def gone(self, name):
        """A container is no longer there, for longer than is waited."""
        self.has("nas.test", [each for each in NAS if each["name"] != name])
        self.scan()
        self.later(11)


def machines(site, view="dashboard"):
    """Settings > Machines, on a page just opened."""
    page = site.open(f"/?view={view}")
    settings(page)
    expect(page.locator("#settings-machines")).to_be_visible()
    return page


def found(site, view="services"):
    """Found services, beside services.yaml's sections."""
    page = site.open(f"/?view={view}")
    page.click("#found-open")
    expect(page.locator("#found-panel")).to_be_visible()
    return page


def carry(page, thing, onto):
    """Pick something up by the mouse and let go over another. Where it goes is
    found once it is in the air, since what is carried may change its size."""
    a = thing.bounding_box()
    page.mouse.move(a["x"] + 12, a["y"] + a["height"] / 2)
    page.mouse.down()
    page.mouse.move(a["x"] + 16, a["y"] + a["height"] / 2 + 8, steps=4)
    b = onto.bounding_box()
    page.mouse.move(b["x"] + 40, b["y"] + min(b["height"] * 0.3, 20), steps=16)
    page.wait_for_timeout(250)
    page.mouse.up()
    page.wait_for_timeout(60)


def beside_the_panel(page, chip):
    """Its menu: out of the panel and by the chip, its triangle on the edge and at the
    chip's middle, clear of the menu's round corner."""
    menu, edge = page.locator(".menu"), page.locator("#found-panel").bounding_box()["x"]
    expect(menu).to_have_attribute("data-arrow", "left")
    box, at = menu.bounding_box(), chip.bounding_box()
    assert abs(box["x"] + box["width"] + 9 - edge) < 1
    assert abs(at["y"] + at["height"] / 2 - box["y"] - 27) < 1
    assert abs(menu.evaluate("el => parseFloat(el.style.getPropertyValue('--arrow-at'))") - 27) < 1


def leave_address(page):
    """What is being matched is at another address: the entry's stays as it is."""
    page.get_by_role("menuitem", name="Match and leave the address").click()


def remove_match(page):
    """In the panel, agreed to."""
    page.click("#found-unlink")
    page.get_by_role("menuitem", name="Remove match").click()


def settings(page, pane="machines"):
    """Settings > Machines, or another pane. Beside a dashboard the sidebar is a drawer."""
    if page.locator("#menu-open").is_visible():
        page.click("#menu-open")
    page.click("[data-settings]")
    page.click(f"#settings-tab-{pane}")
