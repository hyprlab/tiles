"""A service with two addresses, its own and its site monitor's, parts in two on
the dashboard: a half for each."""

import re

import pytest
from playwright.sync_api import expect

from .conftest import PHONE

SERVICES = """---
- Media:
    - Feed: {href: "http://10.0.0.4:8098", siteMonitor: "https://feed.example.com"}
    - Health: {href: "http://10.0.0.5", siteMonitor: "http://10.0.0.5/health"}
    - Same: {href: "http://same.lan", siteMonitor: "http://same.lan/"}
    - Secure: {href: "http://nas.lan", siteMonitor: "https://nas.lan"}
    - Script: {href: "http://10.0.0.6", siteMonitor: "javascript:alert(1)"}
    - Plain: {href: "http://plain.lan"}
"""


@pytest.fixture
def dash(site):
    site.write("services", SERVICES)
    return reachable(site.open("/?view=dashboard"))


def reachable(page):
    """The made-up http addresses answer, or a page opened at one waits for it."""
    away = re.compile(r"^http://(10\.0\.0\.\d|plain\.lan)[:/]")
    page.context.route(away, lambda route: route.fulfill(body="Here"))
    return page


def cell(page, name):
    return page.locator(".dash-cell", has=page.get_by_text(name, exact=True))


def halves(page, name):
    return cell(page, name).locator(".dash-way")


def parted(half):
    expect(half.locator("xpath=../..")).to_have_css("opacity", "1")


def whole(half):
    expect(half.locator("xpath=../..")).to_have_css("opacity", "0")


def followed(page, act):
    with page.expect_popup() as opened:
        act()
    url = opened.value.url
    opened.value.close()
    return url


def test_it_parts_in_two_under_the_pointer(dash):
    own, site = halves(dash, "Feed").all()
    whole(own)
    cell(dash, "Feed").hover()
    parted(own)
    expect(own).to_have_text("10.0.0.4:8098")
    expect(site).to_have_text("feed.example.com")
    # Side by side over the whole of it, what it said out of the way.
    tile, left, right = (each.bounding_box() for each in (cell(dash, "Feed"), own, site))
    assert abs(left["x"] - tile["x"]) < 1 and left["x"] + left["width"] <= right["x"] + 1
    assert abs(right["x"] + right["width"] - tile["x"] - tile["width"]) < 1
    expect(cell(dash, "Feed").locator(".dash-words")).to_have_css("opacity", "0")
    assert followed(dash, own.click) == "http://10.0.0.4:8098/"
    dash.mouse.move(0, 0)
    cell(dash, "Feed").hover()
    assert followed(dash, site.click) == "https://feed.example.com/"
    dash.mouse.move(0, 0)
    whole(own)
    expect(cell(dash, "Feed").locator(".dash-words")).to_have_css("opacity", "1")


def test_only_another_place_is_another_way_in(dash):
    for name in ("Health", "Same", "Script", "Plain"):
        cell(dash, name).hover()
        dash.wait_for_timeout(200)
        expect(halves(dash, name).first).to_be_hidden()
        # A preview that had time to open would lie over the next one.
        dash.mouse.move(0, 0)
        expect(dash.locator("#dash-peek")).to_be_hidden()
    # The same name twice says what tells them apart.
    cell(dash, "Secure").hover()
    expect(halves(dash, "Secure")).to_have_text(["http://nas.lan", "https://nas.lan"])


def test_the_pencil_still_edits_it_and_the_halves_follow(dash):
    cell(dash, "Feed").hover()
    dash.get_by_label("Edit Feed", exact=True).click()
    dash.fill("#f-siteMonitor", "https://news.example.com")
    expect(halves(dash, "Feed").last).to_have_attribute("href", "https://news.example.com/")
    dash.fill("#f-siteMonitor", "http://10.0.0.4:8098/health")
    cell(dash, "Feed").hover()
    dash.wait_for_timeout(200)
    expect(halves(dash, "Feed").first).to_be_hidden()


def test_with_the_keyboard(dash):
    cell(dash, "Feed").locator(".dash-tile").focus()
    dash.keyboard.press("Shift")  # so the browser knows the focus is the keyboard's
    assert followed(dash, lambda: dash.keyboard.press("Enter")) == "http://10.0.0.4:8098/"
    dash.keyboard.press("Tab")
    expect(halves(dash, "Feed").last).to_be_focused()
    assert followed(dash, lambda: dash.keyboard.press("Enter")) == "https://feed.example.com/"


def test_on_a_phone_a_tap_parts_it_and_the_next_chooses(site):
    site.write("services", SERVICES)
    page = reachable(site.open("/?view=dashboard", viewport=PHONE, has_touch=True, is_mobile=True))
    own, other = halves(page, "Feed").all()
    cell(page, "Feed").tap()
    parted(own)
    assert len(page.context.pages) == 1
    # A tap anywhere else puts it back.
    page.locator("#dash-title").tap()
    whole(own)
    cell(page, "Feed").tap()
    assert followed(page, other.tap) == "https://feed.example.com/"
    whole(own)
    # One with a single address opens at once, as ever.
    assert followed(page, cell(page, "Plain").tap) == "http://plain.lan/"
