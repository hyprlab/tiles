"""Matching something in Found services to a service already in the file, from a
submenu of its menu."""

from playwright.sync_api import expect

from .conftest import PHONE, tile
from .lab import SERVICES, beside_the_panel, found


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
    # In the same place, with the chip in sight. Films and Sonarr are something already,
    # and the one on the same host comes first.
    beside_the_panel(page, garage)
    offered = page.get_by_role("menuitem")
    expect(offered).to_have_count(2)
    expect(offered.first).to_contain_text("Car log")
    expect(offered.last).to_contain_text("Router")
    page.keyboard.type("5001")
    page.keyboard.press("Enter")
    expect(page.get_by_role("status")).to_contain_text("Car log is Garage now")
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
    expect(page.locator("#bin-ignored-box")).to_be_hidden()
    assert entry_of(lab, "Router")["found"]["container"] == "garage"
    # Said not to be it after all, it is offered with the rest.
    tile(page, "Router").click()
    page.click("#found-unlink")
    page.click("#found-open")
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Garage"])
