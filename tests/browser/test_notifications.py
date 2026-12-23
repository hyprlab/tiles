"""Notifications: a panel on the right, taking turns there with the others, where
anything can be dismissed without changing services.yaml."""

import re

from playwright.sync_api import expect

from .conftest import PHONE, tile
from .lab import NAS, SERVICES, leave_address, running


def test_it_opens_on_the_right_and_takes_turns_with_the_other_panels(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    panel, bell = page.locator("#tank"), page.locator("#tank-open")
    bell.click()
    expect(panel).to_be_visible()
    expect(bell).to_have_attribute("aria-pressed", "true")
    box, main = panel.bounding_box(), page.locator("#main").bounding_box()
    assert abs(box["x"] - (main["x"] + main["width"])) < 1
    assert abs(box["x"] + box["width"] - page.viewport_size["width"]) < 1
    # Not a window over the page: the sections can still be used.
    expect(page.locator("dialog[open]")).to_have_count(0)
    page.click("#found-open")
    expect(panel).to_be_hidden()
    expect(page.locator("#found-panel")).to_be_visible()
    bell.click()
    expect(page.locator("#found-panel")).to_be_hidden()
    tile(page, "Films").click()
    expect(panel).to_be_hidden()
    expect(page.locator("#inspector")).to_be_in_viewport()
    bell.click()
    expect(page.locator("#inspector")).not_to_be_in_viewport()
    page.click("#tank-close")
    expect(panel).to_be_hidden()
    # On the dashboard too, in turn with Customize.
    page.click(".topbar [data-mode=dashboard]")
    bell.click()
    expect(panel).to_be_visible()
    page.click("#customize")
    expect(panel).to_be_hidden()
    expect(page.locator("#styler")).to_be_in_viewport()


def test_anything_can_be_dismissed_without_changing_the_file(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    before = site.text()
    lab.gone("plex")
    others = [each for each in NAS if each["name"] != "plex"]
    lab.has("nas.test", [*others, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page.reload()
    expect(page.locator("#tank-dot")).to_be_visible()
    page.click("#tank-open")
    waiting = page.locator("#tank-waiting .tank-item")
    expect(waiting).to_have_count(2)
    gone = waiting.filter(has_text="Films is gone from nas")
    gone.get_by_role("button", name="Dismiss: Films is gone from nas").click()
    expect(waiting).to_have_count(1)
    assert site.text() == before
    # One found is no news any more, but is still in Found services.
    waiting.get_by_role("button", name="Dismiss").click()
    expect(page.locator("#tank-waiting")).to_have_count(0)
    expect(page.locator("#tank-body")).not_to_contain_text("Nothing is waiting")
    expect(page.locator("#tank-dot")).to_be_hidden()
    page.click("#found-open")
    expect(page.locator("#bin-found")).to_contain_text("Radarr")


def test_a_message_about_new_ones_has_a_button_to_view_them(site, lab):
    lab.connect()
    page = site.open("/?view=dashboard")
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page.click("#dash-recheck")
    expect(page.locator(".toast")).to_contain_text("1 notification waiting for you")
    view = page.locator(".toast").get_by_role("button", name="View", exact=True)
    expect(view).to_have_class(re.compile(r"\bbtn\b"))
    view.click()
    expect(page.locator("#tank")).to_be_visible()
    expect(page.locator(".toast")).to_have_count(0)


def test_what_was_seen_to_can_be_cleared(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page.click("#tank-open")
    page.locator("#tank-waiting .tank-item").get_by_role("button", name="Ignore").click()
    done = page.locator("#tank-done .tank-item")
    expect(done).to_have_count(1)
    page.click("#tank-clear")
    expect(done).to_have_count(0)
    expect(page.locator("#tank-clear")).to_have_count(0)


def test_one_about_a_tile_goes_to_it(site, lab):
    lab.connect()
    lab.gone("plex")
    page = site.open("/?view=dashboard")
    page.set_viewport_size({"width": 1440, "height": 300})
    page.click("#tank-open")
    gone = page.locator("#tank-waiting .tank-item", has_text="Films is gone from nas")
    gone.get_by_role("button", name="Go to tile").click()
    films = page.locator(".dash-tile", has_text="Films")
    expect(films).to_have_class(re.compile(r"\bis-shown\b"))
    expect(films).to_be_in_viewport()
    expect(films).not_to_have_class(re.compile(r"\bis-shown\b"), timeout=4000)
    # The panel stays open for the next one.
    expect(page.locator("#tank")).to_be_visible()
    # In the editor too, from Bookmarks and with something else found.
    page.click(".topbar [data-mode=edit]")
    page.goto(site.url + "/?view=bookmarks")
    page.fill("#search", "router")
    page.click("#tank-open")
    gone.get_by_role("button", name="Go to tile").click()
    expect(tile(page, "Films")).to_have_class(re.compile(r"\bis-shown\b"))
    expect(page.locator("#tank")).to_be_visible()
    expect(page.locator("#inspector")).not_to_be_in_viewport()


def test_one_about_a_machine_goes_to_machines(site, lab):
    lab.connect()
    (lab.folder / "nas.test.json").unlink()
    lab.scan()
    lab.later(11)
    page = site.open("/?view=dashboard")
    page.click("#tank-open")
    quiet = page.locator("#tank-waiting .tank-item", has_text="isn't answering")
    expect(quiet.get_by_role("button", name="Go to tile")).to_have_count(0)
    quiet.get_by_role("button", name="Go to machine").click()
    expect(page.locator("#settings-modal[open]")).to_be_visible()


def test_one_found_can_be_matched_to_a_service(site, lab):
    lab.connect()
    site.write("services", SERVICES + "  - Movies:\n      href: http://nas.test:7879\n      ping: nas.test\n")
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page = site.open("/?view=services")
    before = site.text()
    page.click("#tank-open")
    found = page.locator("#tank-waiting .tank-item", has_text="Radarr was found")
    # What tells it apart is in the notification, to compare with the list.
    expect(found.locator(".tank-facts")).to_have_text("lscr.io/linuxserver/radarr · nas.test:7878")
    found.get_by_role("button", name="Match to a service").click()
    # To the left of the notification, which stays in view, with a triangle to it.
    beside_the_panel(page, found)
    # The one on the same host first, with where each is, and what is something found
    # already (Films and Sonarr) last, with a check.
    offered = page.locator(".menu button")
    expect(offered).to_have_count(4)
    expect(offered.locator(".menu-tick")).to_have_count(2)
    expect(offered.first).to_contain_text("Movies")
    expect(offered.first).to_contain_text("nas.test:7879 · ping nas.test")
    expect(offered.nth(1)).to_contain_text("router.lan")
    page.fill(".menu-find", "router.lan")
    expect(offered.filter(visible=True)).to_have_count(1)
    page.fill(".menu-find", "")
    offered.first.click()
    leave_address(page)
    # It is in services.yaml now, so nothing is left to say of it, done or not.
    expect(page.locator("#tank-waiting")).to_have_count(0)
    expect(page.locator(".tank-item", has_text="Radarr")).to_have_count(0)
    movies = next(row for row in lab.setup()["entries"] if row["name"] == "Movies")
    assert movies["found"]["container"] == "radarr"
    assert site.text() == before


def test_one_found_is_added_to_a_section_chosen_beside_it(site, lab):
    lab.connect()
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page = site.open("/?view=services")
    page.click("#tank-open")
    found = page.locator("#tank-waiting .tank-item", has_text="Radarr was found")
    found.get_by_role("button", name="Add to a group").click()
    beside_the_panel(page, found)
    expect(page.locator(".menu button", has_text="Media")).to_have_text("Media")
    # The card it is about is lit while its list is open.
    lit = "rgb(11, 92, 255)"  # the accent, light
    expect(found).to_have_css("border-top-color", lit)
    page.keyboard.press("Escape")
    expect(found).not_to_have_css("border-top-color", lit)
    found.get_by_role("button", name="Add to a group").click()
    page.fill(".menu-find", "netw")
    page.keyboard.press("Enter")
    expect(page.locator("#f-name")).to_have_value("Radarr")
    expect(tile(page, "Radarr")).to_be_visible()


def beside_the_panel(page, item):
    """Out of the panel, level with the notification, its triangle's point on the
    panel's edge, and as wide as any other list opened from a notification."""
    menu, beside = page.locator(".menu"), item.bounding_box()
    box, edge = menu.bounding_box(), page.locator("#tank").bounding_box()["x"]
    assert abs(box["x"] + box["width"] + 9 - edge) < 1 and abs(box["y"] - beside["y"]) < 1
    assert box["width"] == 340
    expect(menu).to_have_attribute("data-arrow", "left")
    # Only the list scrolls, under the field and its scrollbar with it.
    field, scrolled = page.locator(".menu-finder").bounding_box(), page.locator(".menu-list").bounding_box()
    assert scrolled["y"] >= field["y"] + field["height"] - 1
    # And clear of the rounded corners, its scrollbar too.
    assert scrolled["x"] + scrolled["width"] <= box["x"] + box["width"] - 3
    assert scrolled["y"] + scrolled["height"] <= box["y"] + box["height"] - 6


def test_every_dot_that_asks_for_attention_is_the_kit_s_color_for_it(site, lab):
    lab.connect()
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    for view in ("services", "dashboard"):
        page = site.open(f"/?view={view}", viewport=PHONE)
        dot = page.locator("#tank-dot")
        expect(dot).to_be_visible()
        alert = page.evaluate(ALERT)
        assert dot.evaluate("el => getComputedStyle(el).backgroundColor") == alert
        # The sidebar's button, while the sidebar is away and holds Restart Homepage.
        page.evaluate("document.documentElement.classList.add('has-waiting')")
        menu = page.locator("#menu-open")
        expect(menu).to_be_visible()
        assert menu.evaluate("el => getComputedStyle(el, '::after').backgroundColor") == alert


# The kit's color for what needs attention, as the page draws it.
ALERT = """() => {
  const probe = document.body.appendChild(document.createElement("i"));
  probe.style.background = "var(--danger)";
  const color = getComputedStyle(probe).backgroundColor;
  probe.remove();
  return color;
}"""
