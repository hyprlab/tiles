"""The icon chooser's search of every source at once."""

from playwright.sync_api import expect

from .conftest import SQUARE, saved, tile


def test_searching_everything_finds_uploads_first(site, page):
    files = [
        {"name": name, "mimeType": "image/svg+xml", "buffer": SQUARE.encode()}
        for name in ("my-plex.svg", "garage.svg")
    ]
    tile(page, "Plex").click()
    page.click("#icon-browse")
    page.set_input_files("#upload-input", files)
    expect(page.locator("#upload-count")).to_have_text("2")
    page.click('[data-src="all"]')
    page.fill("#icon-search", "plex")
    names = page.locator("#results .result-name")
    # Then the app logos, then the rest; an upload that doesn't match isn't there.
    expect(names).to_have_text(["my-plex.svg", "plex", "plexamp", "plex", "film"])
    mine = page.locator("#results .result").first
    expect(mine).to_contain_text("Your upload")
    mine.click()
    page.click("#draft-save")
    saved(page)
    assert "icon: /icons/my-plex.svg" in site.text()
