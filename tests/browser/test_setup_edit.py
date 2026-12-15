"""In the setup's "Your services": a chip's menu under it, saying by hand what an
entry is, and editing an entry in the panel without leaving the setup."""

from playwright.sync_api import expect

from .conftest import saved, tile
from .lab import services


def test_the_menu_opens_under_the_chip_from_its_left_edge(site, lab):
    lab.connect()
    page = services(site)
    router = page.locator(".setup-section .app-chip", has_text="Router")
    router.click()
    chip, menu = router.bounding_box(), page.locator(".menu").bounding_box()
    assert abs(menu["x"] - chip["x"]) < 1 and menu["y"] > chip["y"] + chip["height"]
    assert page.get_by_role("menuitem").all_inner_texts() == ["Match to…", "Edit it"]


def test_an_entry_is_matched_by_hand_from_a_list_that_narrows(site, lab):
    lab.connect()
    page = services(site)
    router = page.locator(".setup-section .app-chip", has_text="Router")
    router.click()
    page.get_by_role("menuitem", name="Match to…").click()
    expect(page.locator(".menu .menu-find")).to_be_focused()
    expect(page.get_by_role("menuitem")).to_have_text(["Garage, on nas", "PostgreSQL, on nas"])
    page.keyboard.type("gar")
    expect(page.get_by_role("menuitem", name="PostgreSQL, on nas")).to_be_hidden()
    page.keyboard.press("Enter")
    expect(router).to_have_class("app-chip is-linked")
    expect(page.get_by_role("status")).to_have_text("Router is Garage, on nas")
    expect(page.locator("#bin-found")).not_to_contain_text("Garage")
    row = next(e for e in lab.setup()["entries"] if e["name"] == "Router")
    assert row["found"]["name"] == "Garage" and row["keep"]
    # Now it is something found, its menu says so.
    router.click()
    expect(page.get_by_role("menuitem", name="It isn't Garage")).to_be_visible()


def test_an_entry_is_edited_without_leaving_the_setup(site, lab):
    lab.connect()
    page = services(site)
    dialog = page.locator("#setup-window")
    page.locator(".setup-section .app-chip", has_text="Films").click()
    page.get_by_role("menuitem", name="Edit it").click()
    panel = dialog.locator("#inspector.is-open")
    expect(panel).to_be_visible()
    expect(page.locator("#f-name")).to_have_value("Films")
    page.fill("#f-description", "Films and series, at home")
    # Esc closes the panel, and only the panel.
    page.keyboard.press("Escape")
    expect(panel).to_have_count(0)
    expect(dialog).to_be_visible()
    expect(page.locator("#setup-note")).to_contain_text("1 change to write when you press Done")
    assert "Films and series, at home" not in site.text()
    page.click("#setup-next")
    page.click("#ask-yes")
    expect(dialog).to_be_hidden()
    saved(page)
    assert "description: Films and series, at home" in site.text()
    # The panel is back beside the page, and edits there as before.
    assert page.evaluate("document.querySelector('#inspector').parentElement.id") == "shell"
    page.goto(site.url + "/?view=services")
    tile(page, "Films").click()
    expect(page.locator("#inspector.is-open")).to_be_visible()


def test_the_panel_matches_an_entry_that_is_nothing_found(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Router").click()
    expect(page.locator("#found-none")).to_contain_text("Not matched to anything Tiles found")
    page.click("#found-match")
    page.get_by_role("menuitem", name="Garage, on nas").click()
    expect(page.locator("#found-link")).to_contain_text("Garage, on nas")
    expect(page.locator("#found-none")).to_be_hidden()
