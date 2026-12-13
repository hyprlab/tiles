"""The Dynamic Dashboard: set up once, a step at a time, then shown like the
dashboard and changed where it stands."""

import re

from playwright.sync_api import expect

from .conftest import PHONE
from .lab import dynamic, settings
from .test_dashboard import shown


def test_it_is_set_up_a_step_at_a_time(site, lab):
    page = dynamic(site)
    expect(page.locator(".blank h2")).to_have_text("Dynamic Dashboard")
    expect(page.locator("#tank-open")).to_be_hidden()
    page.click(".blank .btn")
    expect(page.locator("#setup-no-docker")).to_be_visible()
    page.click("#setup-another")
    page.fill("#setup-url", "nowhere.test")
    page.click("#setup-connect")
    expect(page.locator("#setup-connect-error")).to_contain_text(
        "Nothing answers at http://nowhere.test:5599"
    )
    page.fill("#setup-url", "nas.test")
    page.keyboard.press("Enter")
    row = page.locator("#setup-machines .row")
    expect(row).to_contain_text("nas")
    expect(row).to_contain_text("4 containers, opened at nas.test")
    expect(page.locator("#setup-connector")).to_be_hidden()
    page.click("#setup-next")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Sort your apps")
    cards = page.locator("#sort-sections .setup-section-top .input")
    assert [cards.nth(i).input_value() for i in range(cards.count())] == ["Media", "Downloads", "Network"]
    # Garage is of no known type: it waits in Unassigned, off the dashboard.
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Garage"])
    expect(page.locator("#bin-hidden-count")).to_have_text("1")
    expect(page.locator("#setup-note")).to_have_text("2 apps on the dashboard, 1 unassigned")
    # Then what is only in Homepage's files, in the same sections, sorted by itself.
    page.click("#setup-next")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Add from Homepage")
    expect(page.locator("#sort-homepage")).to_be_checked()
    expect(page.locator("#sort-sections .app-chip-name")).to_have_text(["Router"])
    page.click("#setup-next")

    expect(page.locator("#dynamic-setup")).to_be_hidden()
    assert shown(page) == [["Media", ["Films"]], ["Downloads", ["Sonarr"]], ["Network", ["Router"]]]
    expect(page.locator(".dash-tile", has_text="Films")).to_have_class(re.compile("is-up"))
    expect(page.locator("#tank-open")).to_be_visible()
    expect(page.locator(".navlist [data-kind=dynamic] .navrow-count")).to_have_text("3")
    assert page.url.endswith("/?view=dynamic")
    # By machine, every app on one has its place, and the switch is kept.
    page.locator("#dash-views label", has_text="Machine").click()
    assert shown(page) == [["nas", ["Films", "Garage", "Sonarr"]], ["Elsewhere", ["Router"]]]
    expect(page.locator(".dash-tile", has_text="Garage")).to_have_attribute("href", "http://nas.test:5000")
    page.reload()
    expect(page.locator("#dash-views input[value=machine]")).to_be_checked()


def test_it_comes_first_and_can_be_what_the_app_opens_on(site, lab):
    lab.ready()
    page = site.open("/")
    views = page.locator(".topbar [data-layout]")
    assert [views.nth(i).get_attribute("data-layout") for i in range(4)] == [
        "dynamic",
        "dashboard",
        "tiles",
        "list",
    ]
    expect(views.first).to_have_attribute("title", "Dynamic Dashboard")
    expect(page.locator(".navlist .navrow").first).to_have_attribute("data-kind", "dynamic")
    # Its frame is drawn in colors of its own, from a sprite that is out of sight.
    frame = "document.querySelector('.topbar [data-layout=dynamic] svg').getBoundingClientRect().width"
    assert page.evaluate(frame) > 0 and page.evaluate("document.querySelector('#spectrum-0') !== null")
    expect(page.locator(".topbar [data-layout=tiles]")).to_have_attribute("aria-pressed", "true")

    page.click("[data-settings]")
    page.click("#tab-appearance")
    expect(page.locator("#opens-on")).to_have_value("last")
    with page.expect_response("**/api/opening"):
        page.select_option("#opens-on", label="Dynamic Dashboard")
    page.goto(site.url + "/")
    expect(page.locator(".dash-tile", has_text="Films")).to_be_visible()
    expect(views.first).to_have_attribute("aria-pressed", "true")
    assert page.evaluate("document.documentElement.classList.contains('has-drawer')")
    # An address that names a view still opens that one, and List is the editor as a list.
    page.goto(site.url + "/?view=bookmarks")
    expect(page.locator("#board")).to_be_visible()
    page.click("[data-settings]")
    page.click("#tab-appearance")
    expect(page.locator("#opens-on")).to_have_value("dynamic")
    with page.expect_response("**/api/opening"):
        page.select_option("#opens-on", label="List")
    page.goto(site.url + "/")
    expect(page.locator("#board")).to_have_attribute("data-layout", "list")
    expect(page.locator(".tile", has_text="Sonarr")).to_be_visible()


def test_it_wears_what_the_dashboard_wears(site, lab, server):
    lab.ready()
    server["http"].post(
        server["url"] + "/api/dashboard", json={"title": "Lab", "style": {"items": "cards", "across": 2}}
    )
    page = dynamic(site)
    expect(page.locator("#dashboard")).to_have_attribute("data-items", "cards")
    expect(page.locator("#dash-title")).to_have_text("Lab")
    expect(page.locator("#customize")).to_be_visible()
    for part in ("#add-item", "#show-yaml", "#board"):
        expect(page.locator(part)).to_be_hidden()
    page.fill("#search", "son")
    assert shown(page) == [["Downloads", ["Sonarr"]]]
    page.click(".topbar [data-layout=dashboard]")
    assert [group for group, _ in shown(page)] == ["Media", "Network"]
    page.go_back()
    expect(page.locator(".dash-tile", has_text="Sonarr")).to_be_visible()


def test_the_pencil_says_what_an_app_is(site, lab):
    lab.ready()
    page = dynamic(site)
    page.locator("#dash-views label", has_text="Machine").click()
    link = page.locator(".dash-tile", has_text="Garage")
    link.hover()
    page.get_by_role("button", name="Edit Garage").click()
    expect(page.locator("#da-source")).to_have_text("Found on nas as garage (acme/garage:dev)")
    expect(page.locator("#da-name")).to_have_value("Garage")
    expect(page.locator("#da-href")).to_have_value("http://nas.test:5000")
    page.fill("#da-name", "Garage Logbook")
    page.fill("#da-description", "Every oil change")
    page.select_option("#da-category", label="Media")
    page.click("#da-save")
    renamed = page.locator(".dash-tile", has_text="Garage Logbook")
    expect(renamed).to_contain_text("Every oil change")
    page.locator("#dash-views label", has_text="Type").click()
    assert shown(page)[0] == ["Media", ["Films", "Garage Logbook"]]

    renamed.focus()
    page.keyboard.press("e")
    page.fill("#da-name", "Garage")
    expect(page.locator("#da-type option").first).to_have_text("By itself: Media")
    page.select_option("#da-type", label="Downloads")
    page.uncheck("#da-shown")
    page.click("#da-save")
    expect(page.locator(".dash-tile", has_text="Garage")).to_have_count(0)
    found = lab.http.get(lab.url + "/setup").json()["apps"]
    pinned = next(app["pinned"] for app in found if app["name"] == "Garage")
    assert pinned == {
        "description": "Every oil change",
        "category": "media",
        "place": {"type": "type-downloads"},
        "hidden": True,
    }

    # One that is in the file is changed there, in the panel beside the page.
    page.locator(".dash-tile", has_text="Films").hover()
    page.get_by_role("button", name="Edit Films").click()
    expect(page.locator("#da-source")).to_contain_text("also in services.yaml, in Media")
    page.click("#da-file")
    expect(page.locator("#dynamic-app")).to_be_hidden()
    expect(page.locator("#f-name")).to_have_value("Films")


def test_it_fits_a_phone(site, lab):
    lab.ready()
    page = site.open("/?view=dynamic", viewport=PHONE)
    expect(page.locator(".dash-tile", has_text="Films")).to_be_visible()
    page.click("#tank-open")
    expect(page.locator("#tank")).to_be_visible()
    page.click("#tank [data-close]")
    settings(page)
    page.click("#dyn-set-open")
    box = page.locator("#dynamic-setup").bounding_box()
    assert (box["width"], box["height"]) == (PHONE["width"], PHONE["height"])
    page.click("#setup-next")
    # Unassigned above the sections, each in reach.
    bin_box, main = page.locator(".sort-bin").bounding_box(), page.locator(".sort-main").bounding_box()
    assert bin_box["y"] + bin_box["height"] <= main["y"] and main["height"] > 100
    assert page.evaluate("document.querySelector('#setup-body').scrollWidth") <= PHONE["width"]
