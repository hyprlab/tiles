"""Save all in the bar: every change waiting for its Save, without opening each."""

from playwright.sync_api import expect

from .conftest import saved, tile


def test_save_all_writes_every_draft(site, page):
    before = site.text()
    save_all = page.locator("#save-all")
    tile(page, "Printer").click()
    page.fill("#f-description", "Upstairs")
    expect(save_all).to_be_hidden()  # the panel's own Save is in reach
    tile(page, "Plex").click()
    page.fill("#f-description", "Films")
    expect(save_all).to_be_visible()
    page.click(".nav-primary [data-kind=bookmarks]")
    tile(page, "GitHub").click()
    page.fill("#f-description", "Code")
    page.wait_for_timeout(900)
    assert site.text() == before
    save_all.click()
    saved(page)
    expect(save_all).to_be_hidden()
    expect(page.locator("#draft-bar")).to_be_hidden()
    assert site.read()[1]["Network"][1]["Printer"]["description"] == "Upstairs"
    assert site.read()[0]["Media"][0]["Plex"]["description"] == "Films"
    assert site.read("bookmarks")[0]["Developer"][0]["GitHub"][0]["description"] == "Code"


def test_what_would_be_refused_is_opened_and_the_rest_saved(site):
    page = site.open("/?view=bookmarks")
    page.click("#add-item")
    page.keyboard.type("Nowhere")
    page.click(".nav-primary [data-kind=services]")
    tile(page, "Printer").click()
    page.fill("#f-description", "Upstairs")
    page.keyboard.press("Escape")
    expect(page.locator("#save-all")).to_be_visible()
    page.keyboard.press("Control+Shift+s")
    expect(page.locator("#href-error")).to_have_text("A bookmark needs an address.")
    expect(page.locator("#f-name")).to_have_value("Nowhere")
    page.wait_for_function("() => !document.querySelector('html[data-work=pending]')")
    assert site.read()[1]["Network"][1]["Printer"]["description"] == "Upstairs"
    assert "Nowhere" not in site.text("bookmarks")
