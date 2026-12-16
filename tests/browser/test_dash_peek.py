"""The card by a link on the dashboard: everything asked of it, with a triangle to
the link; and an entry whose address Tiles visits, said as Running."""

import json

from playwright.sync_api import expect

from .conftest import PHONE, tile, until

SERVICES = """---
- Media:
    - Plex: {href: "http://plex.lan", ping: plex.lan, description: Films}
- Network:
    - Printer: {href: "http://printer.lan"}
"""
ANSWERED = {"up": True, "text": "Running", "detail": "Answered in 12 ms"}


def with_answers(page, state=ANSWERED):
    """The server's word on each entry, with the printer's address answering."""

    def answer(route):
        found = route.fetch().json()
        for entry in found["entries"]:
            if entry["name"] == "Printer":
                entry["state"] = state
        route.fulfill(json=found)

    page.route("**/api/dynamic", answer)
    page.route(
        "**/api/dashboard/status",
        lambda route: route.fulfill(
            json={"ping": {"plex.lan": {"up": False, "text": "No answer"}}, "site": {}, "container": {}}
        ),
    )
    page.reload()


def opened(site, view):
    site.write("services", SERVICES)
    page = site.open(f"/?view={view}")
    with_answers(page)
    return page


def test_resting_on_a_link_shows_all_of_it_with_a_triangle_to_it(site):
    page = opened(site, "dashboard")
    plex = page.locator(".dash-tile", has_text="Plex")
    expect(plex.locator(".dash-state")).to_have_text("Down")
    assert plex.get_attribute("title") is None
    plex.hover()
    peek = page.locator("#dash-peek")
    expect(peek).to_be_visible()
    expect(peek.locator("strong")).to_have_text("Plex")
    expect(peek).to_contain_text("Films")
    expect(peek.locator("dd", has_text="plex.lan: No answer")).to_have_attribute("data-up", "false")
    # To the right of the link, its triangle across from the link's middle.
    box, link = peek.bounding_box(), plex.bounding_box()
    assert box["x"] >= link["x"] + link["width"]
    assert peek.get_attribute("data-arrow") == "right"
    assert abs(box["y"] + arrow_at(peek) - (link["y"] + link["height"] / 2)) < 2
    page.mouse.move(0, 0)
    expect(peek).to_be_hidden()


def arrow_at(peek):
    return float(peek.evaluate("el => el.style.getPropertyValue('--arrow-at')").removesuffix("px"))


def test_by_the_edge_of_the_window_it_opens_to_the_left(site):
    groups = (f"- {name}:\n    - {name} app: {{href: http://{name}.lan}}\n" for name in "ABCD")
    site.write("services", "---\n" + "".join(groups))
    page = site.open("/?view=dashboard")
    last = page.locator(".dash-cell", has_text="D app")
    last.hover()
    peek = page.locator("#dash-peek")
    expect(peek).to_be_visible()
    assert peek.get_attribute("data-arrow") == "left"
    assert peek.bounding_box()["x"] + peek.bounding_box()["width"] <= last.bounding_box()["x"]


def test_on_a_phone_it_opens_under_or_over(site):
    page = opened(site, "dashboard")
    page.set_viewport_size(PHONE)
    plex = page.locator(".dash-cell", has_text="Plex")
    plex.hover()
    peek = page.locator("#dash-peek")
    expect(peek).to_be_visible()
    assert peek.get_attribute("data-arrow") in ("below", "above")
    box, link = peek.bounding_box(), plex.bounding_box()
    assert box["y"] >= link["y"] + link["height"] or box["y"] + box["height"] <= link["y"]


def test_an_address_that_answers_is_running(site):
    page = opened(site, "dashboard")
    printer = page.locator(".dash-tile", has_text="Printer")
    expect(printer.locator(".dash-state")).to_have_text("Running")
    printer.hover()
    expect(page.locator("#dash-peek dd", has_text="Answered in 12 ms")).to_have_attribute("data-up", "true")


def test_the_check_is_turned_off_for_one_entry_in_its_panel(site):
    page = opened(site, "services")
    sent = []

    def check(route):
        sent.append(json.loads(route.request.post_data))
        route.fulfill(json={})

    page.route("**/api/dynamic/check", check)
    tile(page, "Printer").click()
    switch = page.locator("#f-address-check")
    expect(switch).to_be_checked()
    expect(page.locator("#address-check-hint")).to_contain_text("Last time: Answered in 12 ms.")
    switch.click()
    until(page, lambda: sent == [{"entry": "s:services:Printer", "check": False}])


def test_peek_is_turned_off_in_settings(site):
    page = opened(site, "dashboard")
    page.click("#menu-open")
    page.click(".sidebar [data-settings]")
    page.click("#tab-dashboard")
    switch = page.locator("#dash-set-peek")
    expect(switch).to_be_checked()
    switch.uncheck()
    page.keyboard.press("Escape")
    page.locator(".dash-cell", has_text="Plex").hover()
    page.wait_for_timeout(600)
    expect(page.locator("#dash-peek")).to_be_hidden()
