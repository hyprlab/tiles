"""Whole sections made categories of bookmarks, and back."""

import pytest
from playwright.sync_api import expect

from .conftest import names, saved, tile
from .test_transfer import nav

SITES = """- Media:
  - Plex:
      href: http://plex.lan
      widget:
        type: plex
        key: abc
  - Radio:
      href: https://radio.example
- Websites:
  - Hacker News:
      href: https://news.ycombinator.com
  - Reddit:
      href: https://reddit.com
- Empty: []
- Network:
  - Router:
      href: http://10.0.0.1
"""
WEBSITES = ["Websites", ["Hacker News", "Reddit"]]


@pytest.fixture
def sites(site):
    site.write("services", SITES)
    return site.open("/?view=services")


def heading(page, name):
    return page.locator("#board .group").nth(order(page).index(name))


def order(page):
    return [group for group, _ in names(page)]


def carry(page, box, *over):
    """Pick up what is at box, and go over each of these in turn, letting go on the
    last; it is given time to list its groups before the next."""
    page.mouse.move(box["x"] + 30, box["y"] + 15)
    page.mouse.down()
    page.mouse.move(box["x"] + 36, box["y"] + 23, steps=4)
    page.wait_for_timeout(350)
    for target in over:
        to = target().bounding_box()
        page.mouse.move(to["x"] + to["width"] / 2, to["y"] + to["height"] / 2, steps=12)
        if target is not over[-1]:
            expect(page.locator("#sections-title")).to_have_text("Categories")
    expect(over[-1]()).to_have_class("navitem is-drop")
    page.mouse.up()
    page.wait_for_timeout(80)


def head_of(page, name):
    return heading(page, name).locator(".group-head").bounding_box()


def row(page, name):
    return page.locator("#sections .navitem", has=page.get_by_text(name, exact=True))


def choose(page, name, entry):
    heading(page, name).locator("[aria-haspopup=menu]").click()
    page.get_by_role("menuitem", name=entry).click()


@pytest.mark.parametrize("layout", ["tiles", "list"])
@pytest.mark.parametrize("motion", ["reduce", "no-preference"])
def test_drag_one_by_its_heading(site, layout, motion):
    site.write("services", SITES)
    page = site.open("/?view=services", reduced_motion=motion)
    page.evaluate(
        "(l) => import('/static/js/preferences.js').then((m) => m.setPreference('layout', l))", layout
    )
    carry(page, head_of(page, "Websites"), lambda: nav(page, "bookmarks"))
    assert order(page) == ["Media", "Empty", "Network"]
    assert page.evaluate("document.documentElement.dataset.sorting") is None
    expect(page.locator(".toast")).to_contain_text("Moved Websites and its 2 services to Bookmarks.")
    saved(page)
    assert [list(each)[0] for each in site.read()] == ["Media", "Empty", "Network"]
    assert site.read("bookmarks")[1] == {
        "Websites": [
            {"Hacker News": [{"href": "https://news.ycombinator.com"}]},
            {"Reddit": [{"href": "https://reddit.com"}]},
        ]
    }
    page.click("#undo")
    assert names(page)[1] == WEBSITES
    saved(page)
    assert "Websites" not in site.text("bookmarks")


@pytest.mark.parametrize("layout", ["tiles", "list"])
def test_the_page_stays_where_it_left(site, layout):
    section = "- Section {0}:\n" + "".join(
        f"  - Service {{0}}-{n}:\n      href: https://s{n}.example\n" for n in range(9)
    )
    site.write("services", "".join(section.format(n) for n in range(12)))
    page = site.open("/?view=services")
    page.evaluate(
        "(l) => import('/static/js/preferences.js').then((m) => m.setPreference('layout', l))", layout
    )
    heading(page, "Section 8").evaluate("(el) => el.scrollIntoView({ block: 'center' })")
    # Past the others, which make way for it, on its way up to the sidebar.
    carry(page, head_of(page, "Section 8"), lambda: nav(page, "bookmarks"))
    assert "Section 8" not in order(page)
    assert 50 < head_of(page, "Section 9")["y"] < 870


def test_there_and_back_from_the_sidebar(site, sites):
    carry(sites, row(sites, "Websites").bounding_box(), lambda: nav(sites, "bookmarks"))
    assert order(sites) == ["Media", "Empty", "Network"]
    expect(sites.locator("#sections .navitem-name")).to_have_text(["Media", "Empty", "Network"])
    saved(sites)
    nav(sites, "bookmarks").click()
    assert names(sites)[1] == WEBSITES
    carry(sites, row(sites, "Websites").bounding_box(), lambda: nav(sites, "services"))
    saved(sites)
    assert order(sites) == ["Developer"]
    assert site.read()[-1] == {
        "Websites": [
            {"Hacker News": {"href": "https://news.ycombinator.com"}},
            {"Reddit": {"href": "https://reddit.com"}},
        ]
    }


def test_into_a_category_that_is_there(site, sites):
    carry(sites, head_of(sites, "Websites"), lambda: nav(sites, "bookmarks"), lambda: row(sites, "Developer"))
    expect(sites.locator(".toast")).to_contain_text("to Developer in Bookmarks.")
    saved(sites)
    assert [[list(b)[0] for b in each["Developer"]] for each in site.read("bookmarks")] == [
        ["GitHub", "Hacker News", "Reddit"]
    ]
    assert "Websites" not in site.text()


def test_what_cannot_go_keeps_its_section(site, sites):
    choose(sites, "Media", "Move to Bookmarks")
    assert names(sites)[0] == ["Media", ["Plex"]]
    expect(sites.locator(".toast")).to_contain_text(
        "Moved 1 service of Media to Bookmarks. Plex has a widget"
    )
    saved(sites)
    assert site.read("bookmarks")[1] == {"Media": [{"Radio": [{"href": "https://radio.example"}]}]}
    # From the sidebar: the message is over its heading.
    row(sites, "Media").click(button="right")
    sites.get_by_role("menuitem", name="Move to Bookmarks").click()
    expect(sites.locator(".toast--error")).to_contain_text("Plex has a widget")
    assert order(sites)[0] == "Media"


def test_an_empty_one(site, sites):
    choose(sites, "Empty", "Move to Bookmarks")
    saved(sites)
    assert "Empty" not in order(sites) and site.read("bookmarks")[1] == {"Empty": []}
    sites.click("#undo")
    saved(sites)
    assert order(sites)[2] == "Empty" and "Empty" not in site.text("bookmarks")
    sites.click("#redo")
    saved(sites)
    assert "Empty" not in site.text() and "Empty" in site.text("bookmarks")


def test_in_with_the_one_of_its_name(site):
    site.write("services", "- developer:\n  - Docs:\n      href: https://docs.example\n- Other: []\n")
    page = site.open("/?view=services")
    choose(page, "developer", "Move to Bookmarks")
    saved(page)
    assert [list(b)[0] for b in site.read("bookmarks")[0]["Developer"]] == ["GitHub", "Docs"]
    assert len(site.read("bookmarks")) == 1 and order(page) == ["Other"]


def test_what_was_written_beside_it_goes_along(site):
    site.write(
        "services", "- Docs:\n  - Manual:\n      href: https://docs.example\n  note: mine\n- Other: []\n"
    )
    page = site.open("/?view=services")
    choose(page, "Docs", "Move to Bookmarks")
    saved(page)
    assert site.read("bookmarks")[1] == {
        "Docs": [{"Manual": [{"href": "https://docs.example"}]}],
        "note": "mine",
    }
    page.click("#undo")
    saved(page)
    assert site.read()[0] == {"Docs": [{"Manual": {"href": "https://docs.example"}}], "note": "mine"}


def test_undo_there_puts_it_back_in_its_place(site, sites):
    """Undone in the other file, with the first one changed since."""
    choose(sites, "Websites", "Move to Bookmarks")
    tile(sites, "Router").focus()
    sites.keyboard.press("Delete")
    nav(sites, "bookmarks").click()
    sites.click("#undo")
    assert order(sites) == ["Developer"]
    nav(sites, "services").click()
    assert names(sites) == [["Media", ["Plex", "Radio"]], WEBSITES, ["Empty", []], ["Network", []]]
    saved(sites)
    assert "Websites" not in site.text("bookmarks") and "Reddit" in site.text()


def test_one_that_holds_settings_stays(site):
    site.write("services", "- Odd:\n    style: row\n- Other:\n  - Docs:\n      href: https://docs.example\n")
    page = site.open("/?view=services")
    page.locator(".group [aria-haspopup=menu]").first.click()
    expect(page.get_by_role("menuitem", name="Move to Bookmarks")).to_be_disabled()


def test_still_put_in_order_in_the_sidebar(sites):
    a, b = row(sites, "Network").bounding_box(), row(sites, "Media").bounding_box()
    sites.mouse.move(a["x"] + 30, a["y"] + 12)
    sites.mouse.down()
    sites.mouse.move(b["x"] + 30, b["y"] + 6, steps=14)
    sites.wait_for_timeout(120)
    sites.mouse.up()
    sites.wait_for_timeout(60)
    assert order(sites) == ["Network", "Media", "Websites", "Empty"]
