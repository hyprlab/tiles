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
    names = page.locator(".setup-section-top .input")
    expect(names).to_have_count(4)
    assert [names.nth(i).input_value() for i in range(4)] == ["Media", "Downloads", "Network", "Other"]
    expect(page.locator(".setup-count").first).to_have_text("1 app")
    expect(page.locator("#setup-note")).to_have_text("4 apps on the dashboard, 1 not shown")

    page.click("#setup-next")
    expect(page.locator(".setup-app")).to_have_count(5)
    expect(page.locator(".setup-app", has_text="Films")).to_contain_text("nas, plex, under Media")
    expect(page.locator(".setup-app", has_text="PostgreSQL").locator("input")).not_to_be_checked()
    page.click("#setup-next")

    expect(page.locator("#dynamic-setup")).to_be_hidden()
    assert shown(page) == [
        ["Media", ["Films"]],
        ["Downloads", ["Sonarr"]],
        ["Network", ["Router"]],
        ["Other", ["Garage"]],
    ]
    expect(page.locator(".dash-tile", has_text="Garage")).to_have_attribute("href", "http://nas.test:5000")
    expect(page.locator(".dash-tile", has_text="Films")).to_have_class(re.compile("is-up"))
    expect(page.locator("#tank-open")).to_be_visible()
    expect(page.locator(".navlist [data-kind=dynamic] .navrow-count")).to_have_text("4")
    assert page.url.endswith("/?view=dynamic")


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
    expect(page.locator(".dash-tile", has_text="Garage")).to_be_visible()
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
    page.fill("#search", "gar")
    assert shown(page) == [["Other", ["Garage"]]]
    page.click(".topbar [data-layout=dashboard]")
    assert [group for group, _ in shown(page)] == ["Media", "Network"]
    page.go_back()
    expect(page.locator(".dash-tile", has_text="Garage")).to_be_visible()


def test_sections_are_laid_out_and_changed(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    expect(page.locator("#dyn-set-summary")).to_have_text("1 machine asked every minute.")
    page.click("#dyn-set-open")
    page.click("#setup-next")
    page.click("#setup-ways [data-preset=machine]")
    names = page.locator(".setup-section-top .input")
    expect(names).to_have_count(2)
    assert [names.nth(i).input_value() for i in range(2)] == ["nas", "Other"]
    page.get_by_role("button", name="Undo").click()
    expect(names).to_have_count(4)
    page.click("#setup-ways [data-preset=homepage]")
    expect(names).to_have_count(3)
    assert [names.nth(i).input_value() for i in range(3)] == ["Media", "Network", "Other"]
    page.get_by_role("button", name="Undo").click()
    expect(names).to_have_count(4)

    page.click("#setup-add-section")
    expect(names).to_have_count(5)
    page.keyboard.type("Workshop")
    added = page.locator(".setup-section", has=page.locator(".setup-rules:visible"))
    added.get_by_role("textbox", name="Words in a name").fill("garage")
    expect(added.locator(".setup-count")).to_have_text("1 app")
    expect(added.locator(".setup-summary")).to_have_text("Words: garage")
    expect(added.get_by_role("group", name="In this section")).to_contain_text("Garage")
    added.get_by_role("group", name="Kinds of app").get_by_label("Downloads").check()
    expect(added.locator(".setup-count")).to_have_text("1 app")
    added.get_by_role("button", name="Move up").click()
    added.get_by_role("button", name="Move up").click()
    expect(added.locator(".setup-count")).to_have_text("2 apps")
    page.locator(
        ".setup-section", has=page.locator('input[aria-label="Section name"] >> nth=0')
    ).first.wait_for()
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [["Media", ["Films"]], ["Workshop", ["Garage", "Sonarr"]], ["Network", ["Router"]]]


def test_what_a_section_holds_is_ticked_and_can_be_changed_there(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    media = page.locator(".setup-section").first
    media.get_by_role("button", name="What it holds").click()
    inside = media.get_by_role("group", name="In this section")
    others = media.get_by_role("group", name="Other apps")
    kind = media.get_by_role("group", name="Kinds of app").get_by_label("Media", exact=True)
    expect(kind).to_be_checked()
    expect(media.locator(".setup-count")).to_have_text("1 app")
    expect(inside.locator("input:checked")).to_have_count(1)
    expect(inside).to_contain_text("Films")
    expect(others.locator(".check", has_text="Garage")).to_contain_text("Other")
    # Ticking an app puts it here; unticking takes it out, whatever brought it in.
    others.get_by_role("searchbox").fill("gar")
    expect(others.locator(".check:visible")).to_have_count(1)
    others.locator(".check", has_text="Garage").locator("input").check()
    expect(media.locator(".setup-count")).to_have_text("2 apps")
    expect(inside.locator("input:checked")).to_have_count(2)
    inside.locator(".check", has_text="Films").locator("input").uncheck()
    expect(media.locator(".setup-count")).to_have_text("1 app")
    expect(inside.locator(".check")).to_have_count(1)
    expect(others.locator(".check", has_text="Films")).to_contain_text("Other")
    expect(kind).to_be_checked()
    page.click("#dynamic-setup [data-close]")
    assert shown(page)[0] == ["Media", ["Garage"]]


def test_other_shows_what_it_holds_and_where_each_came_from(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    other = page.locator(".setup-section").last
    other.get_by_role("button", name="What it holds").click()
    garage = other.get_by_role("group", name="In this section").locator(".check", has_text="Garage")
    # It fits nowhere else, so it can only leave by being ticked somewhere else.
    expect(garage.locator("input")).to_be_disabled()
    expect(other).to_contain_text("every app that fits no other section")
    films = other.get_by_role("group", name="Other apps").locator(".check", has_text="Films")
    expect(films.locator(".chip")).to_have_text("services.yaml")
    expect(garage.locator(".chip")).to_have_count(0)
    films.locator("input").check()
    films = other.get_by_role("group", name="In this section").locator(".check", has_text="Films")
    expect(films.locator("input")).to_be_enabled()
    films.locator("input").uncheck()
    expect(other.get_by_role("group", name="In this section").locator(".check")).to_have_count(1)
    page.click("#setup-next")
    expect(page.locator(".setup-app", has_text="Films").locator(".chip")).to_have_text("services.yaml")
    expect(page.locator(".setup-app", has_text="Films")).to_contain_text("nas, plex, under Media")


def test_an_app_is_moved_and_hidden_in_the_setup(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    page.click("#setup-next")
    page.fill("#setup-find", "gar")
    expect(page.locator(".setup-app")).to_have_count(1)
    page.fill("#setup-find", "")
    garage = page.locator(".setup-app", has_text="Garage")
    garage.locator("select").select_option(label="Media")
    expect(page.locator("#setup-apps > *").nth(1)).to_contain_text("Films")
    expect(page.locator("#setup-apps > *").nth(2)).to_contain_text("Garage")
    page.locator(".setup-app", has_text="Router").locator("input").uncheck()
    page.locator(".setup-app", has_text="PostgreSQL").locator("input").check()
    expect(page.locator("#setup-note")).to_have_text("4 apps on the dashboard, 1 not shown")
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [
        ["Media", ["Films", "Garage"]],
        ["Downloads", ["Sonarr"]],
        ["Other", ["PostgreSQL"]],
    ]


def test_the_pencil_says_what_an_app_is(site, lab):
    lab.ready()
    page = dynamic(site)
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
    assert shown(page)[0] == ["Media", ["Films", "Garage Logbook"]]

    renamed.focus()
    page.keyboard.press("e")
    page.fill("#da-name", "Garage")
    page.select_option("#da-section", label="Network")
    page.uncheck("#da-shown")
    page.click("#da-save")
    expect(page.locator(".dash-tile", has_text="Garage")).to_have_count(0)
    found = lab.http.get(lab.url + "/setup").json()["apps"]
    pinned = next(app["pinned"] for app in found if app["name"] == "Garage")
    assert pinned == {
        "description": "Every oil change",
        "category": "media",
        "section": pinned["section"],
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
    expect(page.locator(".dash-tile", has_text="Garage")).to_be_visible()
    page.click("#tank-open")
    expect(page.locator("#tank")).to_be_visible()
    page.click("#tank [data-close]")
    settings(page)
    page.click("#dyn-set-open")
    box = page.locator("#dynamic-setup").bounding_box()
    assert (box["width"], box["height"]) == (PHONE["width"], PHONE["height"])
    page.click("#setup-next")
    page.click("#setup-next")
    assert page.evaluate("document.querySelector('#setup-body').scrollWidth") <= PHONE["width"]
