"""The sorter: each view's sections, the apps dragged between them and
Unassigned, the sections themselves moved, renamed, added and removed, and what
is only in Homepage's files, sorted by itself or by hand."""

from playwright.sync_api import expect

from .lab import NAS, carry, dynamic, sorter
from .test_dashboard import shown


def card(page, index):
    return page.locator("#sort-sections .setup-section").nth(index)


def names_in(page):
    names = page.locator("#sort-sections .setup-section-top .input")
    return [names.nth(i).input_value() for i in range(names.count())]


def chip(page, name):
    return page.locator(".app-chip", has_text=name)


def test_apps_are_dragged_between_unassigned_and_the_sections(site, lab):
    lab.ready()
    page = sorter(site)
    network = card(page, 2)
    # Into a section: out of Unassigned, and onto the dashboard.
    carry(page, chip(page, "Garage"), network)
    # Only the apps on the machines: Router, only in services.yaml, has a step of its own.
    expect(network.locator(".app-chip-name")).to_have_text(["Garage"])
    expect(page.locator("#bin-empty")).to_be_visible()
    expect(page.locator("#setup-note")).to_have_text("3 apps on the dashboard, 0 unassigned")
    # Back to Unassigned: off the dashboard, in this view only.
    carry(page, chip(page, "Sonarr"), page.locator(".sort-bin"))
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Sonarr"])
    page.locator(".sort-top label", has_text="Machine").click()
    expect(page.locator("#bin-apps .app-chip")).to_have_count(0)
    expect(card(page, 1).locator(".app-chip")).to_have_count(0)
    # Out of Hidden, it is shown again.
    page.locator("#bin-hidden-box summary").click()
    carry(page, chip(page, "PostgreSQL"), card(page, 0))
    expect(card(page, 0).locator(".app-chip-name")).to_have_text(["Films", "Garage", "PostgreSQL", "Sonarr"])
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [["Media", ["Films"]], ["Network", ["Garage", "Router"]]]
    page.locator("#dash-views label", has_text="Machine").click()
    assert shown(page)[0] == ["nas", ["Films", "Garage", "PostgreSQL", "Sonarr"]]


def test_sections_are_renamed_moved_added_and_removed(site, lab):
    lab.ready()
    page = sorter(site)
    assert names_in(page) == ["Media", "Downloads", "Network"]
    media = card(page, 0)
    media.locator(".setup-section-top .input").fill("Films and TV")
    # A click on the card, not its name, opens what it takes; the chevron is at its right.
    expect(media.locator(".setup-rules")).to_be_hidden()
    media.locator(".setup-count").click()
    expect(media.get_by_role("group", name="Types included")).to_be_visible()
    top, chevron = (
        media.locator(".setup-section-top").bounding_box(),
        media.locator(".setup-chevron").bounding_box(),
    )
    assert chevron["x"] + chevron["width"] >= top["x"] + top["width"] - 1
    media.locator(".setup-chevron").click()
    expect(media.locator(".setup-rules")).to_be_hidden()

    page.click("#sort-add")
    page.keyboard.type("Workshop")
    added = card(page, 3)
    expect(added.locator(".chips")).to_be_empty()
    # Dragged by its header to the top, it is the first to take what it ticks.
    carry(page, added.locator(".setup-section-top"), card(page, 0))
    assert names_in(page) == ["Workshop", "Films and TV", "Downloads", "Network"]
    card(page, 0).get_by_role("group", name="Types included").get_by_label("Downloads").check()
    expect(card(page, 0).locator(".app-chip-name")).to_have_text(["Sonarr"])
    card(page, 3).get_by_role("button", name="Remove this section").click()
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Garage"])
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [["Workshop", ["Sonarr"]], ["Films and TV", ["Films"]]]


def test_a_view_is_started_over_and_its_types_get_sections(site, lab):
    lab.ready()
    page = sorter(site)
    card(page, 1).get_by_role("button", name="Remove this section").click()
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Garage", "Sonarr"])
    page.click("#bin-types")
    expect(page.get_by_role("status")).to_contain_text("Added 1 section")
    assert names_in(page) == ["Media", "Network", "Downloads"]
    expect(page.locator("#bin-types")).to_be_hidden()
    carry(page, chip(page, "Garage"), card(page, 0))
    page.click("#sort-reset")
    expect(page.get_by_role("status")).to_contain_text("Type view started over")
    assert names_in(page) == ["Media", "Downloads", "Network"]
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Garage"])
    page.get_by_role("button", name="Undo").click()
    expect(page.locator("#bin-apps .app-chip")).to_have_count(0)
    assert names_in(page) == ["Media", "Network", "Downloads"]


def test_an_app_in_the_sorter_opens_the_pencil(site, lab):
    lab.ready()
    page = sorter(site)
    chip(page, "Garage").click()
    expect(page.locator("#dynamic-app")).to_be_visible()
    expect(page.locator("#da-name")).to_have_value("Garage")
    page.select_option("#da-category", label="Media")
    page.click("#da-save")
    expect(card(page, 0).locator(".app-chip-name")).to_have_text(["Films", "Garage"])


def test_resting_on_an_app_shows_all_that_is_known_of_it(site, lab):
    lab.ready()
    page = sorter(site)
    peek = page.locator("#app-peek")
    chip(page, "Sonarr").hover()
    expect(peek).to_be_visible()
    expect(peek.locator("strong")).to_have_text("Sonarr")
    expect(peek.locator("dt")).to_contain_text(["Address", "Type", "Machine", "Container"])
    expect(peek.locator("dd").nth(1)).to_have_text("Downloads")
    # It sits by the chip, on screen, and is gone when the pointer leaves or picks it up.
    box, at = peek.bounding_box(), chip(page, "Sonarr").bounding_box()
    assert abs(box["y"] - (at["y"] + at["height"])) < 12 or box["y"] + box["height"] < at["y"]
    page.mouse.move(2, 2)
    expect(peek).to_be_hidden()
    chip(page, "Garage").hover()
    expect(peek.locator("strong")).to_have_text("Garage")
    page.mouse.down()
    expect(peek).to_be_hidden()
    page.mouse.up()


def test_what_is_only_in_homepage_is_sorted_by_itself_or_by_hand(site, lab):
    lab.ready()
    page = sorter(site)
    page.click("#setup-next")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Add from Homepage")
    network = card(page, 2)
    expect(network.locator(".app-chip-name")).to_have_text(["Router"])
    # Off, it waits in Unassigned in both views, for its place to be said.
    page.get_by_role("switch", name="Sort them automatically").uncheck()
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Router"])
    carry(page, chip(page, "Router"), card(page, 0))
    expect(card(page, 0).locator(".app-chip-name")).to_have_text(["Router"])
    page.locator(".sort-top label", has_text="Machine").click()
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Router"])
    # On again, where it was put stays, and in the other view it goes where it would.
    page.get_by_role("switch", name="Sort them automatically").check()
    expect(card(page, 1).locator(".app-chip-name")).to_have_text(["Router"])
    page.click("#setup-next")
    assert shown(page) == [["Media", ["Films", "Router"]], ["Downloads", ["Sonarr"]]]


def test_new_apps_with_no_section_wait_to_be_sorted(site, lab):
    lab.ready()
    page = dynamic(site)
    expect(page.locator("#tank-count")).to_be_hidden()
    widget = {**NAS[2], "id": "w" * 12, "name": "widget", "image": "someone/widget"}
    lab.has("nas.test", [*NAS, widget])
    lab.scan()
    page.reload()
    expect(page.locator("#tank-count")).to_have_text("1")
    page.click("#tank-open")
    expect(page.locator("#tank-sort")).to_contain_text("1 new app with no section")
    page.get_by_role("button", name="Sort them").click()
    expect(page.locator(".setup-step:visible h3")).to_have_text("Sort your apps")
    expect(page.locator("#bin-apps .app-chip-name")).to_have_text(["Garage", "Widget"])
    page.click("#dynamic-setup [data-close]")
    expect(page.locator("#tank-count")).to_be_hidden()


def test_a_guessed_type_says_it_is_a_guess(site, lab):
    lab.ready()
    page = sorter(site)
    page.click("#setup-next")
    chip(page, "Router").hover()
    expect(page.locator("#app-peek dd").nth(1)).to_have_text("Network, a guess: by the words in its name")
    chip(page, "Router").click()
    expect(page.locator("#da-category option").first).to_have_text(
        "As found: Network, a guess: by the words in its name"
    )
