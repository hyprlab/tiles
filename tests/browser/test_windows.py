"""The icon chooser, settings, the first run, and the page on a phone."""

import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, answer_icons, keep, names, saved, start_server, tile

PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cf50"
    "0f0003860180"
    "5a34 7d6b0000000049454e44ae426082".replace(" ", "")
)


def choose_icon(page, name):
    tile(page, name).click()
    page.click("#icon-browse")


def test_choose_an_icon(site, page):
    choose_icon(page, "Plex")
    expect(page.get_by_role("switch", name="Color")).to_be_attached()
    assert page.locator("#chooser input[type=checkbox]:not([role=switch])").count() == 0
    page.fill("#icon-search", "plex")
    results = page.locator(".result[data-value]")
    expect(results).to_have_count(4)
    expect(results.first).to_have_attribute("data-value", "plex.svg")
    results.first.click()
    expect(page.locator("#chooser")).to_be_hidden()
    expect(page.locator("#f-icon")).to_have_value("plex.svg")
    keep(page)
    assert site.read()[0]["Media"][0]["Plex"]["icon"] == "plex.svg"


def test_color_the_results(page):
    page.evaluate("localStorage.setItem('hg-icon-src', 'all')")
    choose_icon(page, "Plex")
    page.fill("#icon-search", "plex")
    page.wait_for_selector("[data-key='mdi-plex']")
    page.check("#tint-on")
    page.fill("#tint-color", "#ff0000")
    page.click("[data-key='mdi-plex']")
    expect(page.locator("#f-icon")).to_have_value("mdi-plex-#ff0000")
    page.click("#icon-color-reset")
    expect(page.locator("#f-icon")).to_have_value("mdi-plex")


def test_escape_closes_one_thing_at_a_time(page):
    choose_icon(page, "Plex")
    page.fill("#icon-search", "plex")
    page.keyboard.press("Escape")
    expect(page.locator("#chooser")).to_be_hidden()
    expect(page.locator("#inspector")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.locator("#inspector")).to_be_hidden()


def test_upload_use_and_delete_an_icon(site, page):
    choose_icon(page, "Plex")
    page.set_input_files("#upload-input", {"name": "mine.png", "mimeType": "image/png", "buffer": PNG})
    mine = page.locator(".result[data-value='/icons/mine.png']")
    expect(mine).to_be_visible()
    expect(page.locator(".toast")).to_contain_text("Homepage needs a restart")
    mine.hover()
    mine.get_by_label("Delete mine.png").click()
    page.click("#ask-yes")
    expect(page.locator("#chooser-blank")).to_contain_text("Nothing uploaded yet")


def test_compare_and_restore_a_backup(site, page):
    tile(page, "Plex").click()
    page.fill("#f-name", "Plex Media Server")
    keep(page)
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-backups")
    expect(page.locator("#backups-text")).to_have_text(
        "Before Tiles saves your changes to services.yaml, it keeps a copy of the file as it was. "
        "Each copy is kept here for 14 days."
    )
    page.locator("#backups-list").get_by_text("Compare").first.click()
    expect(page.locator("#review .add")).to_contain_text("Plex Media Server")
    page.keyboard.press("Escape")
    # Downloaded as the file it is, under its own name.
    with page.expect_download() as got:
        page.locator("#backups-list").get_by_text("Download").first.click()
    download = got.value
    assert re.fullmatch(r"services-\d{8}-\d{6}\.yaml", download.suggested_filename)
    saved_copy = Path(download.path()).read_text(encoding="utf-8")
    assert "- Plex:" in saved_copy and "Plex Media Server" not in saved_copy
    page.locator("#backups-list").get_by_text("Restore").first.click()
    page.click("#ask-yes")
    expect(tile(page, "Plex")).to_be_visible()
    assert "Plex Media Server" not in site.text()


def test_use_a_different_file(site, page):
    (site.config / "other").mkdir(exist_ok=True)
    (site.config / "other" / "services.yaml").write_text("---\n- Lab:\n  - Pi: {href: http://pi}\n")
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-homepage")
    page.click("#files-change-services")
    # It looks through every mount, for up to six seconds.
    page.locator(".place", has_text="/other/services.yaml").click(timeout=15000)
    page.click("#files-use")
    expect(tile(page, "Pi")).to_be_visible()
    # Put it back for the tests that follow: the choice is the server's.
    page.click(".sidebar [data-settings]")
    page.click("#files-change-services")
    page.locator(".place", has_text=str(site.config / "services.yaml")).first.click()
    page.click("#files-use")
    expect(tile(page, "Plex")).to_be_visible()


def test_bookmarks_can_be_kept_elsewhere(site, page):
    (site.config / "links").mkdir(exist_ok=True)
    chosen = str(site.config / "links" / "bookmarks.yaml")
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-homepage")
    intro = page.locator("#settings-homepage .setting").first
    expect(intro).to_contain_text("Use this panel to change their location from the one picked during setup.")
    expect(intro.get_by_role("link", name="Homepage's")).to_have_attribute(
        "href", "https://github.com/gethomepage/homepage"
    )
    expect(page.locator("#settings-homepage .label-sub")).to_have_text(
        "Name of your Homepage container on this system. Typically this shouldn't need to be changed."
    )
    bookmarks = page.locator("#files-now .row", has_text="Bookmarks")
    # Where Homepage reads it, nothing more is said. The next setting's rule is the only one below.
    expect(bookmarks.locator(".note")).to_have_count(0)
    expect(bookmarks).to_have_css("border-bottom-width", "0px")
    page.click("#files-change-bookmarks")
    expect(page.locator("#files-finding")).to_contain_text("same folder as services.yaml")
    page.locator(".place", has_text="Somewhere else").locator("input.input").fill(chosen)
    page.click("#files-use")
    expect(page.locator("#ask-text")).to_have_text(f"Start an empty bookmarks.yaml at {chosen}?")
    page.click("#ask-yes")
    expect(page.get_by_role("status")).to_contain_text(f"Now editing {chosen}")
    assert "configs/bookmarks" in (site.config / "links" / "bookmarks.yaml").read_text()
    page.click(".sidebar [data-settings]")
    expect(bookmarks).to_contain_text(chosen)
    expect(bookmarks.locator(".note")).to_have_text(
        "Chosen here. Homepage only reads the bookmarks.yaml beside its services.yaml."
    )
    expect(bookmarks.locator(".note")).to_have_css("display", "block")
    # Back beside services.yaml, for the tests that follow.
    page.click("#files-change-bookmarks")
    page.locator(".place", has_text="beside the services.yaml in use").click(timeout=15000)
    page.click("#files-use")
    page.click(".sidebar [data-settings]")
    expect(bookmarks.locator(".note")).to_have_count(0)


def test_the_sign_in_page_shows_only_the_version(site):
    context = site.browser.new_context()
    page = context.new_page()
    page.goto(site.url + "/login")
    expect(page.locator(".page-foot")).to_have_text(re.compile(r"^Version \d+\.\d+\.\d+$"))
    expect(page.locator(".page-foot a")).to_have_count(0)
    context.close()


def test_about(page):
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-about")
    version = page.locator(".about-version").inner_text().removeprefix("Version ")
    expect(page.locator(".settings-nav-version")).to_have_text(f"Tiles {version}")
    repo = "https://github.com/hyprlab/tiles"
    for name, href in {
        "GNU AGPL-3.0": "https://www.gnu.org/licenses/agpl-3.0.html",
        "Hyprlab": "https://hyprlab.co",
        f"What's new in {version}": f"{repo}/releases",
        "Source code": repo,
        "Report an issue": f"{repo}/issues",
    }.items():
        link = page.locator("#settings-about").get_by_role("link", name=name, exact=True)
        expect(link).to_have_attribute("href", href)
        expect(link).to_have_attribute("target", "_blank")


@pytest.mark.parametrize(
    "status, body, says, how",
    [
        (200, {"newer": None}, "Tiles is up to date.", False),
        (200, {"newer": "9.0.0"}, "Tiles 9.0.0 is available.", True),
        (502, {"error": "Couldn't get the list."}, "Couldn't get the list.", False),
    ],
)
def test_checking_for_updates(page, status, body, says, how):
    page.route("**/api/updates", lambda route: route.fulfill(status=status, json=body))
    page.click(".sidebar [data-settings]")
    page.click("#settings-tab-about")
    button = page.locator("#update-check")
    before = button.bounding_box()
    button.click()
    expect(page.locator("#update-status")).to_have_text(says)
    expect(page.locator("#update-how")).to_be_visible(visible=how)
    expect(button).to_be_enabled()
    assert button.bounding_box() == before


def test_the_theme_follows_the_system_until_chosen(site):
    page = site.open(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.click("#theme-toggle")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")


def test_on_a_phone(site):
    page = site.open(viewport=PHONE, has_touch=True, is_mobile=True)
    assert page.evaluate("document.documentElement.scrollWidth") == PHONE["width"]
    page.tap("#menu-open")
    page.locator("#sections .navitem").nth(1).tap()
    expect(page.locator("#sidebar")).not_to_be_in_viewport()
    tile(page, "Router").tap()
    assert page.locator("#inspector").bounding_box()["width"] == PHONE["width"]
    page.fill("#f-description", "Hall cupboard")
    page.tap("#draft-save")
    saved(page)
    page.tap("#inspector-close")
    assert "Hall cupboard" in site.text()
    page.tap("#menu-open")
    page.tap(".sidebar [data-settings]")
    expect(page.locator("#settings-tab-backups")).to_be_visible()
    page.tap("#settings-tab-backups")
    expect(page.locator("#settings-tab-backups")).to_be_hidden()
    page.keyboard.press("Escape")
    expect(page.locator("#settings-tab-backups")).to_be_visible()


@pytest.mark.parametrize("width", [1440, 1100, 900, 780])
def test_the_panel_never_covers_the_board_or_the_bar(site, width):
    page = site.open(viewport={"width": width, "height": 760})
    tile(page, "Printer").click()
    panel = page.locator("#inspector").bounding_box()
    for part in (tile(page, "Printer"), page.locator("#add-item"), page.locator("#undo")):
        box = part.bounding_box()
        assert box["x"] >= 0 and box["x"] + box["width"] <= panel["x"] + 1
    assert page.evaluate("document.documentElement.scrollWidth") == width


def test_the_first_run(browser, tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / "services.yaml").write_text("---\n- Lab:\n  - Pi: {href: http://pi}\n")
    process, url = start_server(config)
    context = browser.new_context()
    try:
        answer_icons(context)
        page = context.new_page()
        page.goto(url)
        page.fill("[name=username]", "ada")
        page.fill("[name=password]", "password1")
        page.fill("[name=confirm]", "password2")
        page.keyboard.press("Enter")
        expect(page.locator("[data-step=account] .error")).to_have_text("The two passwords are different.")
        page.fill("[name=confirm]", "password1")
        page.keyboard.press("Enter")
        expect(page.locator(".place").first).to_contain_text(str(config / "services.yaml"))
        page.get_by_role("button", name="Use this file").click()
        page.get_by_role("link", name="Open the editor").click()
        page.wait_for_selector(".tile")
        assert names(page) == [["Lab", ["Pi"]]]
    finally:
        context.close()
        process.terminate()
        process.wait(timeout=10)


def test_every_choice_in_settings_that_is_on_or_off_is_a_switch(page):
    page.click(".sidebar [data-settings]")
    expect(page.locator("#settings-modal[open]")).to_be_visible()
    boxes = page.locator(".settings input[type=checkbox]")
    assert boxes.count() > 5
    assert page.locator(".settings input[type=checkbox]:not([role=switch])").count() == 0
    assert (
        page.locator(".settings .switch--plain").first.evaluate("el => getComputedStyle(el).display")
        == "flex"
    )
