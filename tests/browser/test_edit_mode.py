"""Edit Mode in a narrow bar and beside both panels: nothing in the bar is out of
reach, and each entry's description stays in sight."""

from playwright.sync_api import expect

from .conftest import PHONE, tile

LIST = "import('/static/js/preferences.js').then((m) => m.setPreference('layout', 'list'))"


def test_a_narrow_bar_keeps_both_modes_and_has_the_rest_under_more(site, lab):
    lab.connect()
    page = site.open("/?view=services", viewport=PHONE)
    expect(page.locator(".topbar [data-mode=edit]")).to_be_visible()
    expect(page.locator(".topbar [data-mode=dashboard]")).to_be_visible()
    expect(page.locator("#redo")).to_be_hidden()
    expect(page.locator("#found-open")).to_be_hidden()
    # Everything in the bar fits on the screen.
    add = page.locator("#add-item").bounding_box()
    assert add["x"] + add["width"] <= PHONE["width"]
    page.click("#bar-more")
    expect(page.get_by_role("menuitem")).to_have_text(
        ["Redo", "Select several", "Edit the YAML", "Found services"]
    )
    page.get_by_role("menuitem", name="Found services").click()
    expect(page.locator("#found-panel")).to_be_visible()


def test_descriptions_show_as_a_list_beside_a_panel(site, lab):
    lab.connect()
    page = site.open("/?view=services", viewport={"width": 1352, "height": 800})
    page.evaluate(LIST)
    films = tile(page, "Films")
    expect(films.locator(".tile-desc")).to_have_text("Films and series")
    films.click()
    expect(page.locator("#inspector")).to_be_in_viewport()
    # With less room, the address and the ping go first.
    expect(films.locator(".tile-desc")).to_be_visible()
    expect(films.locator(".tile-host")).to_be_hidden()
    # On a phone, the description moves under the name rather than going.
    page.keyboard.press("Escape")
    page.set_viewport_size(PHONE)
    expect(films.locator(".tile-sub")).to_have_text("Films and series")
    expect(films.locator(".tile-sub")).to_be_visible()
