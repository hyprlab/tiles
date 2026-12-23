"""Matching something in Found services to a service already in the file, from a
submenu of its menu."""

import re

from playwright.sync_api import expect

from .conftest import PHONE, saved, tile, until
from .lab import NAS, SERVICES, beside_the_panel, found, leave_address, remove_match, running


def entry_of(lab, name):
    return next(row for row in lab.setup()["entries"] if row["name"] == name)


def test_one_is_matched_to_a_service_from_a_right_click(site, lab):
    lab.connect()
    site.write("services", SERVICES + "  - Car log:\n      href: http://nas.test:5001\n")
    page = found(site)
    before = site.text()
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    garage.click(button="right")
    expect(page.locator("#app-peek")).to_be_hidden()
    beside_the_panel(page, garage)
    page.get_by_role("menuitem", name="Match to a service").click()
    # In the same place, with the chip in sight. The one on the same host comes first, and
    # Films and Sonarr, which are something already, last.
    beside_the_panel(page, garage)
    offered = page.get_by_role("menuitem")
    expect(offered).to_have_text(
        [re.compile(f"^{each}") for each in ("Car log", "Router", "Films", "Sonarr")]
    )
    expect(offered.locator(".menu-tick")).to_have_count(2)
    expect(offered.nth(2)).to_contain_text("Matched to plex, on nas")
    page.keyboard.type("5001")
    page.keyboard.press("Enter")
    leave_address(page)
    expect(page.get_by_role("status")).to_contain_text("Car log is matched to garage")
    expect(page.locator("#bin-found .app-chip")).to_have_count(0)
    expect(page.locator("#found-panel")).to_be_visible()
    assert entry_of(lab, "Car log")["found"]["container"] == "garage"
    assert site.text() == before


def test_matching_is_a_submenu_that_slides_in_and_back(site, lab):
    lab.connect()
    page = site.open("/?view=services", reduced_motion="no-preference")
    page.click("#found-open")
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    garage.click()
    pages, back = page.locator(".menu-page"), page.get_by_role("button", name="Back from Match to a service")
    into = page.get_by_role("menuitem", name="Match to a service")
    expect(into).to_be_focused()
    page.keyboard.press("ArrowRight")
    # The two are side by side while it slides, then only the one that came.
    moves = page.evaluate(
        """() => document.querySelector(".menu").getAnimations({ subtree: true })
          .filter((move) => move.effect.getKeyframes()[0].translate).length"""
    )
    assert moves == 2
    expect(page.locator(".menu-find")).to_be_focused()
    expect(pages).to_have_count(1)
    expect(back).to_have_text("Match to a service")
    beside_the_panel(page, garage)
    # Typing narrows the services, never the way back.
    page.keyboard.type("nothing like it")
    expect(page.get_by_role("menuitem")).to_have_count(0)
    back.click()
    expect(pages).to_have_count(1)
    expect(into).to_be_focused()
    expect(page.get_by_role("menuitem")).to_have_count(4)
    # There and straight back, before it has arrived.
    page.keyboard.press("ArrowRight")
    page.evaluate("document.querySelector('.menu-back').click()")
    expect(pages).to_have_count(1)
    expect(page.get_by_role("menuitem")).to_have_count(4)
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)


def test_on_a_phone_the_submenu_stays_on_the_screen(site, lab):
    lab.connect()
    page = site.open("/?view=services", viewport=PHONE)
    page.click("#bar-more")
    page.get_by_role("menuitem", name="Found services").click()
    page.locator("#bin-found .app-chip", has_text="Garage").click()
    page.get_by_role("menuitem", name="Match to a service").click()
    expect(page.locator(".menu-find")).to_be_visible()
    box = page.locator(".menu").bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= PHONE["width"]
    assert box["y"] >= 0 and box["y"] + box["height"] <= PHONE["height"]


def test_one_that_was_ignored_is_matched_and_no_longer_ignored(site, lab):
    lab.connect()
    page = found(site)
    page.locator("#bin-found .app-chip", has_text="Garage").click()
    page.get_by_role("menuitem", name="Ignore it").click()
    page.locator("#bin-ignored-box summary").click()
    page.locator("#bin-ignored .app-chip", has_text="Garage").click(button="right")
    expect(page.get_by_role("menuitem")).to_have_text(["Match to a service", "Offer it again"])
    page.get_by_role("menuitem", name="Match to a service").click()
    page.get_by_role("menuitem", name="Router").click()
    leave_address(page)
    expect(page.locator("#bin-ignored-box")).to_be_hidden()
    assert entry_of(lab, "Router")["found"]["container"] == "garage"
    # Said not to be it after all, it is offered with the rest.
    tile(page, "Router").click()
    remove_match(page)
    page.click("#found-open")
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Garage"])


def test_one_at_another_address_is_updated_when_agreed_to(site, lab):
    lab.connect()
    twin = "  - Car log:\n      href: http://first.test\n"
    site.write(
        "services",
        SERVICES + twin + "  - Car log:\n      href: http://old.test:5001/log\n      ping: old.test\n",
    )
    page = found(site)
    page.locator("#bin-found .app-chip", has_text="Garage").click()
    page.get_by_role("menuitem", name="Match to a service").click()
    page.get_by_role("menuitem", name="Car log").filter(has_text="old.test").click()
    # In the same menu, with everything that would change as it is and as it would be.
    expect(page.locator(".menu-note p")).to_have_text(
        "Garage was found at a different address than Car log has."
    )
    expect(page.locator(".menu-changes dt")).to_have_text(["Address", "Ping"])
    expect(page.locator(".menu-changes del")).to_have_text(["http://old.test:5001/log", "old.test"])
    expect(page.locator(".menu-changes ins")).to_have_text(["http://nas.test:5000/log", "nas.test"])
    assert entry_of(lab, "Films")["found"] and page.locator("dialog[open]").count() == 0
    # The one in focus and the one pointed at are both lit: they don't touch.
    update, leave = (
        page.get_by_role("menuitem", name=f"Match and {each} the") for each in ("update", "leave")
    )
    over, under = update.bounding_box(), leave.bounding_box()
    assert under["y"] - over["y"] - over["height"] == 4
    page.get_by_role("menuitem", name="Match and update the address").click()
    expect(page.get_by_role("status")).to_contain_text("Car log is matched to garage")
    # Written by itself, to the one picked of two by that name, and taken back with Undo.
    until(page, lambda: "http://nas.test:5000/log" in site.text())
    assert "http://first.test" in site.text() and "old.test" not in site.text()
    saved(page)
    page.keyboard.press("Control+z")
    until(page, lambda: "http://old.test:5001/log" in site.text())


def test_one_at_the_same_address_is_matched_without_a_question(site, lab):
    lab.connect()
    page = found(site)
    # Said not to be it, so it can be matched to it again.
    lab.post("/unlink", {"entry": "s:services:Sonarr"})
    page.reload()
    page.click("#found-open")
    page.locator("#bin-found .app-chip", has_text="Sonarr").click()
    page.get_by_role("menuitem", name="Match to a service").click()
    page.get_by_role("menuitem", name="Sonarr").click()
    expect(page.get_by_role("status")).to_contain_text("Sonarr is matched to sonarr")
    expect(page.locator(".menu")).to_have_count(0)


def test_the_panel_asks_too_and_shows_the_new_address(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Router").click()
    page.click("#found-match")
    page.get_by_role("menuitem", name="Garage, on nas").click()
    page.get_by_role("menuitem", name="Match and update the address").click()
    expect(page.locator("#f-href")).to_have_value("http://nas.test:5000")
    until(page, lambda: "http://nas.test:5000" in site.text())
    assert entry_of(lab, "Router")["found"]["container"] == "garage"


def test_one_being_added_is_asked_about_the_address_typed_for_it(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    page.click("#add-item")
    page.fill("#f-name", "Cars")
    page.fill("#f-href", "http://old.test:5000")
    page.locator("#found-none").get_by_role("button", name="Match to…").click()
    page.locator(".menu button", has_text="Garage").click()
    expect(page.locator(".menu-changes dt")).to_have_text(["Address"])
    page.get_by_role("menuitem", name="Match and update the address").click()
    expect(page.locator("#f-href")).to_have_value("http://nas.test:5000")
    # It waits for Save with the rest of it.
    assert "Cars" not in site.text()
    page.click("#draft-save")
    saved(page)
    assert "http://nas.test:5000" in site.text() and "old.test" not in site.text()


def test_from_notifications_over_the_bookmarks_the_services_are_updated(site, lab):
    lab.connect()
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page = site.open("/?view=bookmarks")
    page.click("#tank-open")
    card = page.locator("#tank-waiting .tank-item", has_text="Radarr was found")
    card.get_by_role("button", name="Match to a service").click()
    page.get_by_role("menuitem", name="Router").click()
    page.get_by_role("menuitem", name="Match and update the address").click()
    until(page, lambda: "http://nas.test:7878" in site.text())
    expect(page).to_have_url(re.compile("view=bookmarks"))


def test_the_match_can_be_canceled_where_the_address_is_asked_about(site, lab):
    lab.connect()
    page = found(site)
    before = site.text()
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    for cancel in (
        lambda: page.get_by_role("menuitem", name="Cancel match").click(),
        lambda: page.keyboard.press("Escape"),
    ):
        garage.click()
        page.get_by_role("menuitem", name="Match to a service").click()
        page.get_by_role("menuitem", name="Router").click()
        expect(page.locator(".menu-note")).to_be_visible()
        cancel()
        expect(page.locator(".menu")).to_have_count(0)
        expect(garage).to_be_visible()
        assert entry_of(lab, "Router")["found"] is None
    # From the panel it is as it was too, and can be matched after all.
    tile(page, "Router").click()
    page.click("#found-match")
    page.get_by_role("menuitem", name="Garage, on nas").click()
    page.get_by_role("menuitem", name="Cancel match").click()
    expect(page.locator("#found-none")).to_be_visible()
    assert entry_of(lab, "Router")["found"] is None and site.text() == before


def test_canceling_leaves_one_being_added_as_it_was_typed(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    page.click("#add-item")
    page.fill("#f-href", "http://old.test:5000")
    page.click("#found-match")
    page.locator(".menu button", has_text="Garage").click()
    # What it left empty would be filled in, so that is listed too.
    expect(page.locator(".menu-changes dt")).to_have_text(["Name", "Address"])
    expect(page.locator(".menu-changes dd").first).to_have_text("EmptyGarage")
    # Back to the list, to pick another, and here again.
    page.get_by_role("button", name="Back from Update the address?").click()
    expect(page.locator(".menu-find")).to_be_visible()
    page.locator(".menu button", has_text="Garage").click()
    page.get_by_role("menuitem", name="Cancel match").click()
    expect(page.locator("#found-none")).to_be_visible()
    expect(page.locator("#f-name")).to_have_value("")
    expect(page.locator("#f-href")).to_have_value("http://old.test:5000")
