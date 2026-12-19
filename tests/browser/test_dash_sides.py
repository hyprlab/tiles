"""Services or Bookmarks, in the bar over the dashboard."""

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, START, names, saved
from .test_dashboard import shown

BOOKMARKS = [["Developer", ["GitHub"]]]


@pytest.fixture
def dash(site):
    return site.open("/?view=dashboard")


def side(page, kind):
    return page.locator(f"#dash-sides [data-side={kind}]")


def test_one_or_the_other(dash):
    assert shown(dash) == START
    expect(side(dash, "services")).to_have_attribute("aria-pressed", "true")
    side(dash, "bookmarks").click()
    assert shown(dash) == BOOKMARKS
    expect(side(dash, "services")).to_have_attribute("aria-pressed", "false")
    expect(side(dash, "bookmarks")).to_have_attribute("aria-pressed", "true")
    link = dash.locator(".dash-tile", has_text="GitHub")
    expect(link).to_have_attribute("href", "https://github.com/")
    # The sidebar lists the categories there.
    expect(dash.locator("#sections .navitem-name")).to_have_text(["Developer"])
    dash.keyboard.press("b")
    assert shown(dash) == START


def test_it_is_remembered_without_showing_the_other_first(site, dash):
    side(dash, "bookmarks").click()
    dash.add_init_script(
        """window.seen = new Set();
        new MutationObserver(() => document.querySelectorAll(".dash-tile:not([hidden]) .dash-label")
          .forEach((el) => window.seen.add(el.textContent))).observe(document, { childList: true, subtree: true });"""
    )
    dash.goto(site.url + "/?view=dashboard")
    dash.wait_for_selector(".dash-tile:visible")
    assert shown(dash) == BOOKMARKS
    # Every service is on the page, hidden; none of them was ever in sight.
    expect(dash.locator("#dashboard [data-kind=services]")).to_have_count(2)
    expect(dash.locator("#dashboard [data-kind=services]:visible")).to_have_count(0)


def test_edit_mode_opens_the_one_being_looked_at(dash):
    side(dash, "bookmarks").click()
    dash.click(".topbar [data-mode=edit]")
    assert names(dash) == BOOKMARKS
    dash.click(".nav-primary [data-kind=services]")
    dash.click(".topbar [data-mode=dashboard]")
    assert shown(dash) == START


def test_finding_looks_through_both(dash):
    dash.fill("#search", "r")
    assert [group for group, _ in shown(dash)] == ["Media", "Network"]
    dash.fill("#search", "http")
    assert shown(dash) == [*START, *BOOKMARKS]
    for kind in ("services", "bookmarks"):
        expect(side(dash, kind)).to_have_attribute("aria-pressed", "false")
    side(dash, "bookmarks").click()
    expect(dash.locator("#search")).to_have_value("")
    assert shown(dash) == BOOKMARKS


def test_editing_what_was_found_stays_on_its_side(dash):
    dash.fill("#search", "git")
    dash.locator(".dash-tile", has_text="GitHub").focus()
    dash.keyboard.press("e")
    expect(dash.locator("#f-name")).to_have_value("GitHub")
    dash.fill("#search", "")
    assert shown(dash) == BOOKMARKS
    expect(dash.locator("#inspector")).to_be_visible()


@pytest.mark.parametrize("kind", ["services", "bookmarks"])
def test_nothing_to_switch_with_only_one(site, dash, kind):
    side(dash, "bookmarks" if kind == "services" else "services").click()
    site.write("bookmarks" if kind == "services" else "services", "---\n")
    dash.reload()
    dash.wait_for_selector(".dash-tile:visible")
    assert shown(dash) == (START if kind == "services" else BOOKMARKS)
    expect(dash.locator("#dash-sides")).to_be_hidden()
    dash.keyboard.press("b")
    assert shown(dash) == (START if kind == "services" else BOOKMARKS)


def test_bookmarks_that_cannot_be_read_leave_the_services(site, dash):
    side(dash, "bookmarks").click()
    site.write("bookmarks", "- Broken: [\n")
    dash.reload()
    dash.wait_for_selector(".dash-tile:visible")
    assert shown(dash) == START


def test_what_is_down_is_shown_from_the_bookmarks(site):
    page = site.open("/?view=services")
    down = {"10.0.0.1": {"up": False, "text": "No answer"}}
    page.route(
        "**/api/dashboard/status*",
        lambda route: route.fulfill(json={"ping": down, "site": {}, "container": {}}),
    )
    page.click(".topbar [data-mode=dashboard]")
    count = page.locator("[data-stat=down]")
    expect(count.locator("strong")).to_have_text("1")
    side(page, "bookmarks").click()
    expect(count.locator("strong")).to_have_text("1")
    count.click()
    assert shown(page) == [["Network", ["Router"]]]
    expect(side(page, "services")).to_have_attribute("aria-pressed", "true")
    side(page, "bookmarks").click()
    assert shown(page) == BOOKMARKS
    expect(count).to_have_attribute("aria-pressed", "false")
    side(page, "services").click()
    assert shown(page) == START


def test_a_bookmark_that_was_a_service_is_not_checked(site):
    site.write("bookmarks", "- Was:\n  - Router 2:\n    - href: http://10.0.0.1\n      ping: 10.0.0.1\n")
    page = site.open("/?view=dashboard")
    expect(page.locator("[data-stat=down]")).to_contain_text("All 1 up")
    side(page, "bookmarks").click()
    link = page.locator(".dash-tile", has_text="Router 2")
    expect(link.locator(".dash-chip")).to_have_count(0)
    link.hover()
    expect(page.locator("#dash-peek")).to_contain_text("http://10.0.0.1")
    expect(page.locator("#dash-peek")).not_to_contain_text("Ping")


def test_undo_is_for_the_side_shown(site, dash):
    side(dash, "bookmarks").click()
    dash.locator(".dash-tile", has_text="GitHub").focus()
    dash.keyboard.press("e")
    dash.fill("#f-name", "Code")
    dash.click("#draft-save")
    saved(dash)
    assert "Code" in site.text("bookmarks")
    dash.click("#undo")
    saved(dash)
    assert "GitHub" in site.text("bookmarks") and shown(dash) == BOOKMARKS


def test_on_a_phone(site):
    page = site.open("/?view=dashboard", viewport=PHONE, has_touch=True)
    # Every control is in the bar or under More, and nothing is past its edge.
    boxes = [el.bounding_box() for el in page.locator(".topbar > :visible").all()]
    assert all(box["x"] >= 0 and box["x"] + box["width"] <= PHONE["width"] for box in boxes)
    expect(page.locator("#dash-recheck")).to_be_hidden()
    page.click("#bar-more")
    expect(page.get_by_role("menuitem")).to_have_text(["Refresh all", "Customize", "Full screen"])
    page.get_by_role("menuitem", name="Customize").click()
    expect(page.locator("#styler")).to_be_visible()
    page.click("#styler-close")
    side(page, "bookmarks").tap()
    assert shown(page) == BOOKMARKS
    assert page.evaluate("document.querySelector('#main').scrollWidth") == PHONE["width"]


@pytest.mark.parametrize("width", [1440, 820])
def test_it_stands_left_of_the_modes(site, width):
    page = site.open("/?view=dashboard", viewport={"width": width, "height": 800})
    sides, modes = (page.locator(of).bounding_box() for of in ("#dash-sides", ".topbar .seg--icons"))
    assert 0 < modes["x"] - sides["x"] - sides["width"] < 12
    assert (sides["y"], sides["height"]) == (modes["y"], modes["height"])
    expect(side(page, "services").get_by_text("Services")).to_be_visible(visible=width > 900)
    page.click(".topbar [data-mode=edit]")
    expect(page.locator("#dash-sides")).to_be_hidden()


def test_what_is_chosen_takes_the_color_of_the_page(site):
    page = site.open("/?view=dashboard", color_scheme="dark")
    wear = (
        "(page) => import('/static/js/dashboard-config.js').then((m) => m.tryStyle({ theme: 'dark', page }))"
    )
    page.evaluate(wear, "#0f172a")
    for chosen in ("#dash-sides [aria-pressed=true]", ".topbar [data-mode][aria-pressed=true]"):
        alpha = "(el) => Number(getComputedStyle(el).backgroundColor.match(/([\\d.]+)\\)$/)[1])"
        page.wait_for_function(
            f"(of) => {{ const a = ({alpha})(document.querySelector(of)); return a > 0.1 && a < 0.3; }}",
            arg=chosen,
        )


MOVES = """() => document.querySelector("#dash-groups").getAnimations({ subtree: true }).map((move) => ({
  words: move.effect.target.textContent, delay: move.effect.getTiming().delay,
}))"""


def settled(page):
    page.wait_for_function(
        f"!({MOVES})().length && !document.documentElement.classList.contains('is-rising')"
    )
    for part in ("#dash-groups", ".dash-tile:visible"):
        assert page.locator(part).first.evaluate("(el) => getComputedStyle(el).opacity") == "1"


def test_the_tiles_come_in_as_a_wave(site):
    page = site.open("/?view=dashboard", reduced_motion="no-preference")
    side(page, "bookmarks").click()
    # Pressed at once, before the services have faded.
    expect(side(page, "bookmarks")).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".dash-tile", has_text="GitHub")).to_be_visible()
    settled(page)
    page.keyboard.press("b")
    page.wait_for_function(f"({MOVES})().length > 1")
    moves = page.evaluate(MOVES)
    names = ("Media", "Plex", "Sonarr", "Printer")
    delays = [next(move["delay"] for move in moves if name in move["words"]) for name in names]
    assert delays == sorted(set(delays)) and delays[0] == 0
    settled(page)


def test_changing_ones_mind_while_it_fades(site):
    page = site.open("/?view=dashboard", reduced_motion="no-preference")
    page.evaluate(
        """["bookmarks", "services"].forEach((side) =>
          document.querySelector(`#dash-sides [data-side=${side}]`).click())"""
    )
    settled(page)
    assert shown(page) == START
    expect(side(page, "services")).to_have_attribute("aria-pressed", "true")


def test_less_motion_goes_straight_there(dash):
    side(dash, "bookmarks").click()
    assert dash.evaluate(MOVES) == []
    assert shown(dash) == BOOKMARKS
