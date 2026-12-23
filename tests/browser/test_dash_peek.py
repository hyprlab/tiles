"""Peek, the card by a link on the dashboard: everything asked of it, with a
triangle to the link; and a chip for each check, saying which it is."""

import re

from playwright.sync_api import expect

from .conftest import PHONE

SERVICES = """---
- Media:
    - Plex: {href: "http://plex.lan", ping: plex.lan, description: Films}
- Network:
    - Printer: {href: "http://printer.lan", siteMonitor: "http://printer.lan"}
    - Switch: {href: "http://10.0.0.2", ping: 10.0.0.2, siteMonitor: "http://10.0.0.2"}
    - Wiki: {href: "http://wiki.lan"}
"""
ANSWERS = {
    "ping": {"plex.lan": {"up": False, "text": "No answer"}, "10.0.0.2": {"up": True, "text": "2 ms"}},
    "site": {
        "http://printer.lan": {"up": True, "text": "12 ms"},
        "http://10.0.0.2": {"up": False, "text": "Error 500"},
    },
    "container": {},
}


def with_answers(page):
    """Plex's ping doesn't answer; the printer's site monitor does."""
    page.route("**/api/dashboard/status*", lambda route: route.fulfill(json=ANSWERS))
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
    # In line with the tiles: over the next column's, its top on the link's.
    beside = page.locator(".dash-cell", has_text="Printer").bounding_box()
    assert abs(box["x"] - beside["x"]) < 1 and abs(box["width"] - beside["width"]) < 1
    assert abs(box["y"] - link["y"]) < 1 and box["height"] >= link["height"] - 1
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
    box, before = peek.bounding_box(), page.locator(".dash-cell", has_text="C app").bounding_box()
    assert (
        abs(box["x"] - before["x"]) < 1 and abs(box["x"] + box["width"] - before["x"] - before["width"]) < 1
    )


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


def test_a_site_monitor_that_answers_says_site_up(site):
    page = opened(site, "dashboard")
    printer = page.locator(".dash-tile", has_text="Printer")
    expect(printer.locator(".dash-state")).to_have_text("Site up")
    printer.hover()
    expect(page.locator("#dash-peek dd", has_text="http://printer.lan: 12 ms")).to_have_attribute(
        "data-up", "true"
    )


def test_peek_is_turned_off_in_settings(site):
    page = opened(site, "dashboard")
    page.click("#menu-open")
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-dashboard")
    switch = page.locator("#dash-set-peek")
    expect(switch).to_be_checked()
    switch.uncheck()
    page.keyboard.press("Escape")
    page.locator(".dash-cell", has_text="Plex").hover()
    page.wait_for_timeout(600)
    expect(page.locator("#dash-peek")).to_be_hidden()
    # Without it, each chip says in its tooltip which check it is.
    chip = page.locator(".dash-tile", has_text="Plex").locator(".dash-chip")
    expect(chip).to_have_attribute("title", "Ping: No answer")


def test_site_up_is_turned_off_in_settings_but_site_down_stays(site):
    page = opened(site, "dashboard")
    page.click("#menu-open")
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-dashboard")
    switch = page.locator("#dash-set-siteUp")
    expect(switch).to_be_checked()
    switch.uncheck()
    page.keyboard.press("Escape")
    printer = page.locator(".dash-tile", has_text="Printer")
    expect(printer.locator(".dash-chip")).to_have_count(0)
    expect(printer).to_have_class(re.compile(r"\bis-up\b"))
    chips = page.locator(".dash-tile", has_text="Switch").locator(".dash-chip")
    expect(chips).to_have_text(["Site down", "2 ms"])


def test_each_check_has_a_chip_of_its_own(site):
    page = opened(site, "dashboard")
    chips = page.locator(".dash-tile", has_text="Switch").locator(".dash-chip")
    expect(chips).to_have_text(["Site down", "2 ms"])
    # The ping is always last.
    expect(chips.nth(1)).to_have_class("dash-chip is-up")
    expect(chips.nth(0)).to_have_class("dash-chip is-down")
    # Peek says which check each is, in the same order; a tooltip too would cover it.
    assert not chips.nth(0).evaluate("(el) => el.hasAttribute('title')")
    page.locator(".dash-cell", has_text="Switch").hover()
    expect(page.locator("#dash-peek dt")).to_have_text(["Address", "Site monitor", "Ping"])


def test_on_a_card_the_chips_have_the_top_to_themselves(site):
    page = opened(site, "dashboard")
    look = {"items": "cards"}
    page.evaluate("(style) => import('/static/js/dashboard-config.js').then((m) => m.tryStyle(style))", look)
    expect(page.locator("#dashboard")).to_have_attribute("data-items", "cards")
    switch = page.locator(".dash-tile", has_text="Switch")
    expect(switch.locator(".dash-chip")).to_have_count(2)
    chips, name = switch.locator(".dash-state").bounding_box(), switch.locator(".dash-label").bounding_box()
    assert name["y"] >= chips["y"] + chips["height"]
    # The name has the whole width beside the icon, none of it kept for the chips.
    assert switch.locator(".dash-label").evaluate("(el) => getComputedStyle(el).marginRight") == "0px"
    # A card with no chips has its name as far down, and in each, the name and the icon
    # are in the middle.
    plain = page.locator(".dash-tile", has_text="Wiki")
    expect(plain.locator(".dash-chip")).to_have_count(0)
    for tile in (plain, switch):
        box = tile.bounding_box()
        for part in (".dash-words", ".plate"):
            at = tile.locator(part).bounding_box()
            assert abs((at["y"] - box["y"]) - (box["y"] + box["height"] - at["y"] - at["height"])) < 2


def answering(page, fresh):
    """Asked again, the server answers with fresh; what was asked is kept."""
    asked = []

    def answer(route):
        if route.request.method == "POST":
            asked.append(route.request.post_data_json)
            route.fulfill(json=fresh)
        elif route.request.url.endswith("?within=0"):
            asked.append("all")
            route.fulfill(json=fresh)
        else:
            route.fulfill(json=ANSWERS)

    page.route("**/api/dashboard/status*", answer)
    return asked


FRESH = {**ANSWERS, "ping": {**ANSWERS["ping"], "10.0.0.2": {"up": False, "text": "No answer"}}}


def test_peek_checks_its_service_again_and_stays(site):
    page = opened(site, "dashboard")
    asked = answering(page, FRESH)
    switch = page.locator(".dash-tile", has_text="Switch")
    expect(switch.locator(".dash-chip").nth(1)).to_have_text("2 ms")
    page.locator(".dash-cell", has_text="Switch").hover()
    peek = page.locator("#dash-peek")
    expect(peek).to_be_visible()
    # The pointer crosses to it, and it stays to be used.
    page.mouse.move(*middle(peek.bounding_box()), steps=8)
    page.wait_for_timeout(400)
    expect(peek).to_be_visible()
    peek.get_by_role("button", name="Refresh status").click()
    expect(switch.locator(".dash-chip").nth(1)).to_have_text("Down")
    assert asked == [{"group": "Network", "name": "Switch"}]
    expect(peek.locator("dd", has_text="10.0.0.2: No answer")).to_have_attribute("data-up", "false")
    page.mouse.move(0, 0)
    expect(peek).to_be_hidden()


def middle(box):
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def test_a_bookmark_has_nothing_to_check_again(site):
    site.write("bookmarks", "---\n- Reading:\n    - Docs: [{href: 'http://docs.lan'}]\n")
    page = opened(site, "dashboard")
    page.click("#dash-sides [data-side=bookmarks]")
    page.locator(".dash-cell", has_text="Docs").hover()
    expect(page.locator("#dash-peek")).to_be_visible()
    expect(page.locator("#dash-peek .peek-action")).to_have_count(0)


def test_the_bar_checks_everything_again(site):
    page = opened(site, "dashboard")
    asked = answering(page, FRESH)
    page.click("#dash-recheck")
    expect(page.locator(".dash-tile", has_text="Switch").locator(".dash-chip").nth(1)).to_have_text("Down")
    assert asked == ["all"]
    expect(page.locator("#dash-recheck")).not_to_have_attribute("aria-busy", "true")
