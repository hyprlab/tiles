"""The file as YAML, in a panel on the right: typed in and applied as one edit,
undone with Undo and saved like any other."""

import re

from playwright.sync_api import expect

from .conftest import names, saved, tile


def test_the_yaml_is_typed_in_and_applied_as_an_edit(page, site):
    button = page.locator("#show-yaml")
    button.click()
    panel, text = page.locator("#yaml-panel"), page.locator("#yaml-text")
    expect(panel).to_be_visible()
    expect(page.locator("dialog[open]")).to_have_count(0)
    expect(page.locator("#yaml-title")).to_have_text("services.yaml")
    expect(text).to_have_value(re.compile(r"- Plex:"))
    expect(page.locator("#yaml-apply")).to_be_disabled()
    # On the right, as wide as the others.
    box, main = panel.bounding_box(), page.locator("#main").bounding_box()
    assert abs(box["x"] - (main["x"] + main["width"])) < 1
    sonarr = tile(page, "Sonarr").get_attribute("data-iid")
    text.fill(text.input_value().replace("- Plex:", "- Plex Media Server:"))
    page.click("#yaml-apply")
    expect(tile(page, "Plex Media Server")).to_be_visible()
    # What wasn't changed is the same entry as before, so only the change shows as one.
    assert tile(page, "Sonarr").get_attribute("data-iid") == sonarr
    saved(page)
    assert "Plex Media Server:" in site.text()
    page.click("#undo")
    expect(text).to_have_value(re.compile(r"- Plex:"))
    expect(tile(page, "Plex")).to_be_visible()


def test_yaml_that_cannot_be_read_says_where_and_changes_nothing(page):
    before = names(page)
    page.click("#show-yaml")
    text = page.locator("#yaml-text")
    expect(text).to_have_value(re.compile(r"- Plex:"))
    text.press("Control+End")
    text.type("\n- Broken: [\n")
    text.press("Control+Enter")
    expect(page.locator("#yaml-error")).to_contain_text("Line ")
    assert names(page) == before
    page.click("#yaml-discard")
    expect(page.locator("#yaml-error")).to_be_hidden()
    expect(page.locator("#yaml-apply")).to_be_disabled()


def test_it_takes_turns_with_the_other_panels(page):
    page.click("#show-yaml")
    expect(page.locator("#yaml-panel")).to_be_visible()
    tile(page, "Plex").click()
    expect(page.locator("#yaml-panel")).to_be_hidden()
    expect(page.locator("#show-yaml")).to_have_attribute("aria-pressed", "false")
    page.click("#show-yaml")
    expect(page.locator("#inspector")).not_to_be_in_viewport()


def test_its_edge_is_dragged_to_make_it_wider_and_that_is_kept(page):
    page.click("#show-yaml")
    panel, grip = page.locator("#yaml-panel"), page.locator("#yaml-panel .side-grip")
    expect(panel).to_be_visible()
    start = panel.bounding_box()["width"]
    edge = grip.bounding_box()
    page.mouse.move(edge["x"] + 4, edge["y"] + 200)
    page.mouse.down()
    page.mouse.move(edge["x"] - 196, edge["y"] + 200, steps=8)
    page.mouse.up()
    wider = panel.bounding_box()["width"]
    assert abs(wider - (start + 200)) < 2
    # Still on the right, with the page beside it.
    assert abs(panel.bounding_box()["x"] + wider - page.viewport_size["width"]) < 1
    page.reload()
    page.wait_for_selector(".tile")
    page.click("#show-yaml")
    assert abs(panel.bounding_box()["width"] - wider) < 2
    # The keyboard moves it too; a double click puts it back.
    grip.focus()
    page.keyboard.press("ArrowLeft")
    assert abs(panel.bounding_box()["width"] - (wider + 24)) < 2
    grip.dblclick()
    assert abs(panel.bounding_box()["width"] - start) < 1
    # Never so wide the page has no room.
    edge = grip.bounding_box()
    page.mouse.move(edge["x"] + 4, edge["y"] + 200)
    page.mouse.down()
    page.mouse.move(5, edge["y"] + 200, steps=8)
    page.mouse.up()
    main = page.locator("#main").bounding_box()
    assert main["width"] >= 359
