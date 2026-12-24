"""Found services, beside the sections while services are edited: what was found
that isn't in services.yaml, dragged or clicked into a section, the kinds it can
list, and looking again."""

import re

from playwright.sync_api import expect

from .conftest import saved, tile, until
from .lab import NAS, beside_the_panel, carry, found, leave_address, running


def test_the_bar_opens_it_beside_the_sections_and_closes_it(site, lab):
    lab.connect()
    page = found(site)
    panel, button = page.locator("#found-panel"), page.locator("#found-open")
    expect(button).to_have_attribute("aria-pressed", "true")
    # On the right of the sections, which it takes room from rather than covers.
    main, box = page.locator("#main").bounding_box(), panel.bounding_box()
    assert abs(box["x"] - (main["x"] + main["width"])) < 1
    assert abs(box["x"] + box["width"] - page.viewport_size["width"]) < 1
    expect(page.locator("#found-lists .found-lead")).to_have_text(
        "Not in services.yaml yet. Drag one into a section to add it,"
        " or click it to choose one or to match it to a service you have."
    )
    # Films and Sonarr are in the file already; the database only serves the others.
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Garage"])
    expect(page.locator("#bin-hidden-count")).to_have_text("1")
    # Only with a machine that looks around its network is there more than containers.
    expect(page.locator("#found-kinds")).to_be_hidden()
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    garage.hover()
    peek = page.locator("#app-peek")
    expect(peek).to_contain_text("nas")
    # Over the sections, to the left of the chip.
    assert peek.bounding_box()["x"] + peek.bounding_box()["width"] <= garage.bounding_box()["x"]
    page.click("#found-close")
    expect(panel).to_be_hidden()
    expect(button).to_have_attribute("aria-pressed", "false")
    button.click()
    expect(panel).to_be_visible()


def test_it_takes_turns_with_the_panel_a_service_is_edited_in(site, lab):
    lab.connect()
    page = found(site)
    panel, inspector = page.locator("#found-panel"), page.locator("#inspector")
    width = panel.bounding_box()["width"]
    color = panel.evaluate("el => getComputedStyle(el).backgroundColor")
    # Choosing a service to edit closes it, and the panel stands where it was, as wide.
    tile(page, "Films").click()
    expect(panel).to_be_hidden()
    expect(page.locator("#found-open")).to_have_attribute("aria-pressed", "false")
    expect(inspector).to_be_in_viewport()
    assert inspector.bounding_box()["width"] == width
    assert inspector.evaluate("el => getComputedStyle(el).backgroundColor") == color
    # Opened again, it closes the service's panel.
    page.click("#found-open")
    expect(panel).to_be_visible()
    expect(inspector).not_to_be_in_viewport()
    expect(tile(page, "Films")).not_to_have_class(re.compile("is-selected"))


def test_something_found_is_dragged_into_a_section_where_it_is_let_go(site, lab):
    lab.connect()
    page = found(site)
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    media = page.locator(".group", has=tile(page, "Films")).locator(".tiles")
    carry(page, garage, tile(page, "Sonarr"))
    expect(page.get_by_role("status")).to_contain_text("Added Garage to Media")
    expect(media.locator(".tile-name")).to_have_text(["Films", "Garage", "Sonarr"])
    expect(page.locator("#bin-empty")).to_be_visible()
    expect(media.locator(".app-chip")).to_have_count(0)
    # Undone, it is found again.
    page.locator(".toast button", has_text="Undo").click()
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Garage"])
    expect(media.locator(".tile-name")).to_have_text(["Films", "Sonarr"])
    carry(page, garage, tile(page, "Sonarr"))
    saved(page)
    # Saved like any other edit, then kept up to date with what it is.
    text = site.text()
    assert text.index("Films:") < text.index("Garage:") < text.index("Sonarr:")
    assert "href: http://nas.test:5000" in text
    until(page, lambda: next(e for e in lab.setup()["entries"] if e["name"] == "Garage")["keep"])
    expect(page.locator("#bin-found .app-chip")).to_have_count(0)


def test_the_icon_an_app_shows_for_itself_comes_with_it(site, lab):
    lab.has("nas.test", [*NAS, running("attic", "acme/attic", 5001)])
    lab.connect()
    page = found(site)
    attic = page.locator("#bin-found .app-chip", has_text="Attic")
    expect(attic.locator("img")).to_have_attribute("src", re.compile("^/api/dynamic/icon/"))
    carry(page, attic, tile(page, "Sonarr"))
    expect(tile(page, "Attic").locator("img")).to_have_attribute("src", "/icons/attic.svg")
    # Homepage has it once it has started again.
    expect(page.locator("#waiting")).to_contain_text("1 new icon")
    saved(page)
    assert "icon: /icons/attic.svg" in site.text()


def test_one_let_go_over_a_section_in_the_sidebar_goes_at_its_end(site, lab):
    lab.connect()
    page = found(site, "services")
    page.evaluate("import('/static/js/preferences.js').then((m) => m.setPreference('layout', 'list'))")
    network = page.locator(".sections .navitem", has_text="Network")
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    a = garage.bounding_box()
    page.mouse.move(a["x"] + 12, a["y"] + a["height"] / 2)
    page.mouse.down()
    page.mouse.move(a["x"] + 16, a["y"] + a["height"] / 2 + 8, steps=4)
    b = network.bounding_box()
    page.mouse.move(b["x"] + 30, b["y"] + b["height"] / 2, steps=16)
    expect(network).to_have_class(re.compile("is-drop"))
    label = network.locator(".navitem-count").evaluate("el => getComputedStyle(el, '::after').content")
    assert label == '"Add here"'
    page.mouse.up()
    expect(page.get_by_role("status")).to_contain_text("Added Garage to Network")
    saved(page)
    assert site.text().index("Router:") < site.text().index("Garage:")


def test_clicking_one_opens_its_menu_beside_the_panel(site, lab):
    lab.connect()
    page = found(site)
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    garage.click()
    beside_the_panel(page, garage)
    expect(page.get_by_role("menuitem")).to_have_text(
        ["Match to a service", "Add to Media", "Add to Network", "Ignore it"]
    )
    page.get_by_role("menuitem", name="Add to Network").click()
    expect(page.get_by_role("status")).to_contain_text("Added Garage to Network")
    expect(tile(page, "Garage")).to_be_visible()
    page.locator("#bin-hidden-box summary").click()
    page.locator("#bin-hidden .app-chip", has_text="PostgreSQL").click()
    page.get_by_role("menuitem", name="Ignore it").click()
    expect(page.locator("#bin-ignored-count")).to_have_text("1")
    expect(page.locator("#bin-hidden-box")).to_be_hidden()


def test_it_is_only_beside_services_being_edited(site, lab):
    page = site.open("/?view=dashboard")
    expect(page.locator("#found-open")).to_be_hidden()
    page.goto(site.url + "/?view=services")
    page.click("#found-open")
    # With no machine yet, the way to one.
    expect(page.locator("#found-start")).to_contain_text("Connect your machines")
    expect(page.locator("#found-lists")).to_be_hidden()
    page.click("#found-connect")
    expect(page.locator("#settings-machines")).to_be_visible()
    page.keyboard.press("Escape")
    page.locator(".nav-primary .navitem", has_text="Bookmarks").click()
    expect(page.locator("#found-panel")).to_be_hidden()
    expect(page.locator("#found-open")).to_be_hidden()


def test_it_lists_one_kind_at_a_time(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.finds("nas.test", FOUND)
    lab.connect(discover=True)
    page = found(site)
    show, listed = page.locator("#bin-show"), page.locator("#bin-found")
    # The containers first: no kind is part of another.
    expect(show).to_have_value("containers")
    expect(listed.locator(".app-chip", has_text="Garage")).to_be_visible()
    expect(listed).not_to_contain_text("pfSense")
    show.select_option(label="Network Infrastructure")
    expect(listed.locator(".app-chip", has_text="pfSense")).to_be_visible()
    expect(listed).not_to_contain_text("Living Room")
    expect(listed).not_to_contain_text("Garage")
    expect(page.locator("#bin-hidden-box")).to_be_hidden()
    page.locator(".app-chip", has_text="pfSense").hover()
    expect(page.locator("#app-peek")).to_contain_text("Part of the network")
    show.select_option(label="End points")
    expect(listed.locator(".app-chip", has_text="Living Room")).to_be_visible()
    expect(listed).not_to_contain_text("pfSense")
    show.select_option(label="All")
    for name in ("Garage", "pfSense", "Living Room"):
        expect(listed.locator(".app-chip", has_text=name)).to_be_visible()
    expect(show.locator("option")).to_have_text(["Containers", "Network Infrastructure", "End points", "All"])


def test_matching_a_device_says_its_ip_address(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.finds("nas.test", FOUND)
    lab.connect(discover=True)
    page = site.open("/?view=services")
    tile(page, "Router").click()
    page.click("#found-match")
    page.keyboard.type("pfSense")
    page.get_by_role("menuitem", name=re.compile("^pfSense")).click()
    leave_address(page)
    expect(page.get_by_role("status")).to_have_text("Router is matched to pfSense (10.0.0.1)")


def test_looking_again_finds_what_is_new_on_the_network_at_once(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.finds("nas.test", FOUND[:-1])
    lab.connect(discover=True)
    page = found(site)
    page.locator("#bin-show").select_option(label="End points")
    listed = page.locator("#bin-found")
    expect(listed).not_to_contain_text("Living Room")
    # Not ten minutes on: the network is looked at again only because it was asked.
    lab.finds("nas.test", FOUND)
    held = []
    page.route("**/api/dynamic/refresh", lambda route: held.append(route))
    button = page.get_by_role("button", name="Re-scan machines and networks")
    expect(button).to_have_attribute("title", "Re-scan machines and networks")
    button.click()
    expect(button).to_have_attribute("aria-busy", "true")
    expect(button).to_be_disabled()
    expect(button.locator("svg.spin")).to_be_visible()
    held[0].continue_()
    expect(listed.locator(".app-chip", has_text="Living Room")).to_be_visible()
    expect(button).to_have_attribute("aria-busy", "false")
    expect(button.locator("svg.spin")).to_have_count(0)


def test_a_dot_is_green_when_running_and_red_when_stopped(site, lab):
    lab.has("nas.test", [*NAS, {**running("gitea", "gitea/gitea", 3000), "state": "exited"}])
    lab.connect()
    page = found(site)
    dot = "el => getComputedStyle(el, '::after').backgroundColor"
    up, down = page.locator(".app-chip", has_text="Garage"), page.locator(".app-chip", has_text="Gitea")
    expect(down).to_have_attribute("data-up", "false")
    assert down.evaluate(dot) == "rgb(172, 54, 46)"
    assert up.evaluate(dot) == "rgb(46, 139, 79)"


def test_the_panel_matches_an_entry_that_is_nothing_found(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Router").click()
    expect(page.locator("#found-none")).to_contain_text("Not matched to anything Tiles found")
    page.click("#found-match")
    # Each says what tells it from another of the same name, and can be found by it.
    garage = page.get_by_role("menuitem", name="Garage, on nas")
    expect(garage.locator(".menu-detail")).to_have_text("acme/garage:dev · nas.test:5000")
    page.keyboard.type("5000")
    expect(page.get_by_role("menuitem", name="PostgreSQL, on nas")).to_be_hidden()
    garage.click()
    leave_address(page)
    facts = page.locator("#found-link .found-facts")
    expect(facts.locator("dt:visible")).to_have_text(["Container", "Host", "Status"])
    expect(facts.locator("dd").nth(1)).to_have_text("nas")
    expect(page.locator("#found-none")).to_be_hidden()
