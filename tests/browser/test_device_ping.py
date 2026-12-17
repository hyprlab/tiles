"""A service matched to a device: its Ping says how fast the device answers, and
when it gets no answer, whether Tiles sees the device on the network."""

import pytest
from playwright.sync_api import expect

from .conftest import tile
from .test_dashboard import NESTED, engage

ROUTER = {
    "key": "s:services:Router",
    "group": "Network",
    "name": "Router",
    "how": "linked",
    "found": {
        "key": "d:aa:bb:cc:dd:ee:ff",
        "source": "device",
        "name": "Router",
        "href": "",
        "icon": "",
        "description": "",
        "where": "10.0.0.0/24",
        "machine": "local",
        "image": "",
        "container": "",
        "ip": "10.0.0.1",
        "mac": "aa:bb:cc:dd:ee:ff",
        "level": "infrastructure",
        "network": "10.0.0.0/24",
        "background": False,
        "state": {"up": True, "text": "Online"},
    },
    "keep": False,
    "show": True,
    "notify": True,
    "state": {"up": True, "text": "Online"},
}


DOWN = {"up": False, "text": "No answer"}


@pytest.mark.parametrize(
    ("ping", "seen", "chips"),
    [
        ({"up": True, "text": "3 ms"}, {"up": True, "text": "Online"}, ["3 ms"]),
        # Some devices never answer a ping: then whether Tiles sees it on the network.
        (DOWN, {"up": True, "text": "Online"}, ["Online"]),
        (DOWN, {"up": False, "text": "Not seen"}, ["Down"]),
        (DOWN, {"up": None, "text": ""}, ["Down"]),
    ],
)
def test_a_device_s_ping_falls_back_on_whether_it_is_seen(site, ping, seen, chips):
    site.write("services", NESTED)
    page = site.open("/?view=services")
    # Its own switch, from before, no longer hides anything: there is none.
    router = {**ROUTER, "show": False, "state": seen}
    found = {"entries": [router], "waiting": 0, "machines": [], "options": {}}
    page.route("**/api/dynamic", lambda route: route.fulfill(json=found))
    page.route(
        "**/api/dashboard/status*",
        lambda route: route.fulfill(json={"ping": {"10.0.0.1": ping}, "site": {}, "container": {}}),
    )
    page.reload()
    tile(page, "Router").click()
    expect(page.locator("#state-row")).to_be_hidden()
    page.locator("#ping-row").hover()
    expect(page.locator("#status-tip")).to_contain_text("still detected on the network")
    engage(page)
    expect(page.locator(".dash-tile", has_text="Router").locator(".dash-chip")).to_have_text(chips)
