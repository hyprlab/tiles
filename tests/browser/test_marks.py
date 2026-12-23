"""Selecting several items, and moving or deleting them together."""

import pytest
from playwright.sync_api import expect

from .conftest import PHONE, START, drag, names, saved, tile


def marked(page):
    return page.evaluate(
        "() => [...document.querySelectorAll('#board .tile.is-marked .tile-name')].map((n) => n.textContent)"
    )


def mark(page, *which):
    for name in which:
        tile(page, name).click(modifiers=["Control"])


def test_ctrl_click_one_after_another(page):
    mark(page, "Plex", "Printer")
    assert marked(page) == ["Plex", "Printer"]
    expect(page.locator("#marks-count")).to_have_text("2 selected")
    expect(page.locator("#inspector")).to_be_hidden()
    # While some are selected a plain click selects too.
    tile(page, "Sonarr").click()
    tile(page, "Plex").click()
    assert marked(page) == ["Sonarr", "Printer"]
    page.keyboard.press("Escape")
    assert marked(page) == []
    expect(page.locator("#marks")).to_be_hidden()


@pytest.mark.parametrize("layout", ["tiles", "list"])
def test_the_check_is_left_of_the_icon_and_level_with_it(page, layout):
    page.evaluate(
        "(l) => import('/static/js/preferences.js').then((m) => m.setPreference('layout', l))", layout
    )
    mark(page, "Plex")
    for name in ("Plex", "Sonarr"):
        right, middle, icon, center = tile(page, name).evaluate(
            """(el) => {
              const check = getComputedStyle(el, "::after"), box = el.getBoundingClientRect();
              const icon = el.querySelector(".plate").getBoundingClientRect();
              return [box.left + parseFloat(check.left) + parseFloat(check.width),
                box.top + parseFloat(check.top) + parseFloat(check.height) / 2, icon.left, icon.top + icon.height / 2];
            }"""
        )
        assert right + 4 <= icon and abs(middle - center) <= 1


def test_shift_click_takes_all_between(page):
    mark(page, "Sonarr")
    tile(page, "Printer").click(modifiers=["Shift"])
    assert marked(page) == ["Sonarr", "Router", "Printer"]


def test_the_open_one_is_the_first_of_them(page):
    tile(page, "Plex").click()
    expect(page.locator("#inspector")).to_be_visible()
    mark(page, "Router")
    expect(page.locator("#inspector")).to_be_hidden()
    assert marked(page) == ["Plex", "Router"]


def test_drag_several_to_another_section(site, page):
    mark(page, "Plex", "Sonarr")
    a, b = tile(page, "Sonarr").bounding_box(), tile(page, "Printer").bounding_box()
    page.mouse.move(a["x"] + 20, a["y"] + 20)
    page.mouse.down()
    page.mouse.move(a["x"] + 32, a["y"] + 28, steps=4)
    expect(page.locator("body > .tile.is-lifted")).to_have_attribute("data-count", "2")
    page.mouse.move(b["x"] + b["width"] / 2, b["y"] + b["height"] / 2, steps=14)
    page.wait_for_timeout(120)
    page.mouse.up()
    page.wait_for_timeout(60)
    board = names(page)
    assert board[0][1] == []
    assert board[1][1] in (["Router", "Plex", "Sonarr", "Printer"], ["Router", "Printer", "Plex", "Sonarr"])
    assert marked(page) == [] and page.locator(".is-carried").count() == 0
    saved(page)
    assert [list(each)[0] for each in site.read()[1]["Network"]] == board[1][1]
    page.click("#undo")
    assert names(page) == START


@pytest.mark.parametrize("layout", ["tiles", "list"])
@pytest.mark.parametrize("grabbed", [0.05, 0.95])
def test_the_card_in_hand_holds_what_is_on_it(page, layout, grabbed):
    page.evaluate(
        "(l) => import('/static/js/preferences.js').then((m) => m.setPreference('layout', l))", layout
    )
    mark(page, "Plex", "Sonarr")
    box = tile(page, "Plex").first.bounding_box()
    x, y = box["x"] + box["width"] * grabbed, box["y"] + 20
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 40, y + 90, steps=6)
    card = page.locator("body > .tile.is-lifted")
    expect(card).to_have_attribute("data-count", "2")
    outer = card.bounding_box()
    for part in (".plate", ".tile-name", ".tile-sub"):
        inner = card.locator(part).bounding_box()
        assert outer["y"] <= inner["y"] and inner["y"] + inner["height"] <= outer["y"] + outer["height"]
        assert outer["x"] <= inner["x"] and inner["x"] + inner["width"] <= outer["x"] + outer["width"]
    assert outer["width"] <= 340 and outer["x"] <= x + 40 <= outer["x"] + outer["width"]
    page.mouse.up()


def test_drag_several_onto_the_sidebar(page):
    mark(page, "Plex", "Sonarr")
    drag(page, tile(page, "Plex"), page.locator("#sections .navitem").nth(1))
    assert names(page) == [["Media", []], ["Network", ["Router", "Printer", "Plex", "Sonarr"]]]


def test_let_go_where_they_were_moves_nothing(page):
    mark(page, "Plex", "Printer")
    box = tile(page, "Plex").bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 20)
    page.mouse.down()
    page.mouse.move(box["x"] + 30, box["y"] + 24, steps=4)
    page.mouse.up()
    page.wait_for_timeout(60)
    assert names(page) == START
    expect(page.locator("#undo")).to_be_disabled()
    assert marked(page) == ["Plex", "Printer"]


def test_one_that_is_not_selected_goes_alone(page):
    mark(page, "Plex")
    drag(page, tile(page, "Sonarr"), page.locator("#sections .navitem").nth(1))
    assert names(page) == [["Media", ["Plex"]], ["Network", ["Router", "Printer", "Sonarr"]]]
    assert marked(page) == ["Plex"]


def test_move_and_delete_from_the_bar(page):
    mark(page, "Plex", "Sonarr")
    page.click("#marks-move")
    page.get_by_role("menuitem", name="Network", exact=True).click()
    assert names(page)[1][1] == ["Router", "Printer", "Plex", "Sonarr"]
    mark(page, "Plex", "Router")
    page.click("#marks-delete")
    assert names(page)[1][1] == ["Printer", "Sonarr"]
    expect(page.locator(".toast")).to_contain_text("Deleted 2 services")
    page.click(".toast button")
    assert names(page)[1][1] == ["Router", "Printer", "Plex", "Sonarr"]


def test_the_menu_is_for_all_of_them(page):
    mark(page, "Plex", "Sonarr")
    tile(page, "Plex").click(button="right")
    page.get_by_role("menuitem", name="Delete 2 services").click()
    assert names(page) == [["Media", []], ["Network", ["Router", "Printer"]]]


def test_all_the_search_found(page):
    tile(page, "Plex").focus()
    page.keyboard.press("Control+a")
    assert marked(page) == ["Plex", "Sonarr", "Router", "Printer"]
    page.keyboard.press("Escape")
    page.fill("#search", "lan")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("Control+a")
    assert marked(page) == ["Plex", "Sonarr", "Printer"]


def test_by_keyboard(page):
    tile(page, "Plex").focus()
    page.keyboard.press("x")
    page.keyboard.press("ArrowDown")
    page.keyboard.press("x")
    assert marked(page) == ["Plex", "Sonarr"]
    page.keyboard.press("m")
    page.keyboard.type("netw")
    page.keyboard.press("Enter")
    assert names(page) == [["Media", []], ["Network", ["Router", "Printer", "Plex", "Sonarr"]]]


def test_on_a_phone(site):
    page = site.open(viewport=PHONE, has_touch=True)
    page.click("#bar-more")
    page.get_by_role("menuitem", name="Select several").click()
    expect(page.locator("#marks-move")).to_be_disabled()
    tile(page, "Plex").tap()
    tile(page, "Router").tap()
    assert marked(page) == ["Plex", "Router"]
    box = page.locator("#marks").bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= PHONE["width"]
    assert box["y"] + box["height"] <= PHONE["height"]


@pytest.mark.parametrize("view", ["dashboard", "bookmarks"])
def test_going_elsewhere_ends_it(page, view):
    mark(page, "Plex")
    page.click(f".nav-primary [data-kind={view}]")
    expect(page.locator("#marks")).to_be_hidden()
    page.go_back()
    assert marked(page) == []
