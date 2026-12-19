"""Services made bookmarks, and bookmarks services."""

import pytest
from playwright.sync_api import expect

from .conftest import drag, names, saved, tile, until

SITES = """- Websites:
  - Hacker News:
      href: https://news.ycombinator.com
      icon: hn.svg
      siteMonitor: https://news.ycombinator.com
  - Reddit:
      href: https://reddit.com
- Media:
  - Plex:
      href: http://plex.lan
      widget:
        type: plex
        key: abc
  - Lamp:
      ping: 10.0.0.9
"""


@pytest.fixture
def sites(site):
    site.write("services", SITES)
    return site.open("/?view=services")


def nav(page, kind):
    return page.locator(f".nav-primary [data-kind={kind}]")


def carry(page, name, *over):
    """Pick it up, go over each of these in turn, resting on a file until its groups
    are listed, and let go on the last."""
    box = tile(page, name).bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 20)
    page.mouse.down()
    page.mouse.move(box["x"] + 32, box["y"] + 28, steps=4)
    for target in over:
        to = target().bounding_box()
        page.mouse.move(to["x"] + to["width"] / 2, to["y"] + to["height"] / 2, steps=10)
        title = {"services": "Sections", "bookmarks": "Categories"}.get(target().get_attribute("data-kind"))
        if title and target is not over[-1]:
            expect(page.locator("#sections-title")).to_have_text(title)
    page.mouse.up()
    page.wait_for_timeout(80)


def test_drop_a_service_on_bookmarks(site, sites):
    drag(sites, tile(sites, "Hacker News"), nav(sites, "bookmarks"))
    assert names(sites) == [["Websites", ["Reddit"]], ["Media", ["Plex", "Lamp"]]]
    expect(sites.locator(".toast")).to_contain_text("Moved Hacker News to Websites in Bookmarks.")
    saved(sites)
    # With all it had, in the shape a bookmark has in the file.
    assert site.read("bookmarks")[1] == {
        "Websites": [
            {
                "Hacker News": [
                    {
                        "icon": "hn.svg",
                        "href": "https://news.ycombinator.com",
                        "siteMonitor": "https://news.ycombinator.com",
                    }
                ]
            }
        ]
    }
    assert "Hacker News" not in site.text()
    # And back, as it was. The next click is not swallowed.
    nav(sites, "bookmarks").click()
    assert names(sites) == [["Developer", ["GitHub"]], ["Websites", ["Hacker News"]]]
    drag(sites, tile(sites, "Hacker News"), nav(sites, "services"))
    saved(sites)
    assert site.read()[0]["Websites"][1] == {
        "Hacker News": {
            "icon": "hn.svg",
            "href": "https://news.ycombinator.com",
            "siteMonitor": "https://news.ycombinator.com",
        }
    }


def test_drop_on_a_category_of_bookmarks(site, sites):
    rows = sites.locator("#sections .navitem")
    carry(sites, "Reddit", lambda: nav(sites, "bookmarks"), lambda: rows.filter(has_text="Developer"))
    saved(sites)
    assert [list(each)[0] for each in site.read("bookmarks")[0]["Developer"]] == ["GitHub", "Reddit"]
    # The sidebar is this file's again.
    expect(rows.locator(".navitem-name")).to_have_text(["Websites", "Media"])


def test_back_over_services_is_back_to_its_sections(sites):
    rows = sites.locator("#sections .navitem")
    media = rows.filter(has_text="Media")
    carry(sites, "Reddit", lambda: nav(sites, "bookmarks"), lambda: nav(sites, "services"), lambda: media)
    assert names(sites) == [["Websites", ["Hacker News"]], ["Media", ["Plex", "Lamp", "Reddit"]]]


def test_several_at_once_and_what_cannot_go(site, sites):
    tile(sites, "Hacker News").click(modifiers=["Control"])
    tile(sites, "Lamp").click(modifiers=["Shift"])
    drag(sites, tile(sites, "Reddit"), nav(sites, "bookmarks"))
    assert names(sites) == [["Websites", []], ["Media", ["Plex", "Lamp"]]]
    expect(sites.locator(".toast")).to_contain_text(
        "Moved 2 services to Websites in Bookmarks. Plex has a widget"
    )
    expect(sites.locator("#marks")).to_be_hidden()
    saved(sites)
    assert "abc" not in site.text("bookmarks")
    # Both files go back together, from either.
    nav(sites, "bookmarks").click()
    assert names(sites)[1] == ["Websites", ["Hacker News", "Reddit"]]
    sites.click("#undo")
    assert names(sites) == [["Developer", ["GitHub"]]]
    saved(sites)
    assert [list(each)[0] for each in site.read()[0]["Websites"]] == ["Hacker News", "Reddit"]
    sites.click("#redo")
    saved(sites)
    assert site.read()[0]["Websites"] == []
    assert len(site.read("bookmarks")[1]["Websites"]) == 2


def test_one_that_cannot_go_says_why(sites):
    for name, why in (("Plex", "has a widget"), ("Lamp", "has no address")):
        drag(sites, tile(sites, name), nav(sites, "bookmarks"))
        expect(sites.locator(".toast--error")).to_contain_text(f"{name} {why}")
    assert names(sites)[1] == ["Media", ["Plex", "Lamp"]]
    expect(sites.locator("#undo")).to_be_disabled()


def test_undo_after_changing_it_there(site, sites):
    """What was done there since doesn't stand in the way, nor is it there twice."""
    drag(sites, tile(sites, "Reddit"), nav(sites, "bookmarks"))
    nav(sites, "bookmarks").click()
    tile(sites, "Reddit").click()
    sites.fill("#f-name", "Front page")
    sites.click("#draft-save")
    saved(sites)
    nav(sites, "services").click()
    sites.click("#undo")
    assert names(sites)[0] == ["Websites", ["Hacker News", "Reddit"]]
    saved(sites)
    assert "Front page" not in site.text("bookmarks") and "Reddit" in site.text()
    assert "Websites" not in site.text("bookmarks")
    sites.click("#redo")
    saved(sites)
    assert "Reddit" not in site.text()
    assert "Front page" in site.text("bookmarks")


def test_it_never_leaves_one_file_before_it_is_in_the_other(site, sites):
    sites.route(
        "**/api/bookmarks", lambda route: route.fulfill(status=500, json={"error": "The disk is full"})
    )
    drag(sites, tile(sites, "Reddit"), nav(sites, "bookmarks"))
    sites.wait_for_selector("html[data-work=held]")
    sites.wait_for_timeout(300)
    assert "Reddit" in site.text() and "Reddit" not in site.text("bookmarks")
    sites.unroute("**/api/bookmarks")
    sites.click("#save-state")
    saved(sites)
    assert "Reddit" not in site.text() and "Reddit" in site.text("bookmarks")


def test_the_receiving_file_is_written_first(sites):
    sent = []
    sites.on("request", lambda r: sent.append(r.url.rsplit("/", 1)[1]) if r.method == "POST" else None)
    drag(sites, tile(sites, "Reddit"), nav(sites, "bookmarks"))
    until(sites, lambda: len(sent) >= 2)
    assert sent[:2] == ["bookmarks", "config"]
    saved(sites)
    sent.clear()
    sites.click("#undo")
    until(sites, lambda: len(sent) >= 2)
    assert sent[:2] == ["config", "bookmarks"]


def test_from_the_menu_into_a_first_bookmarks_file(site):
    site.write("services", SITES)
    (site.config / "bookmarks.yaml").unlink()
    page = site.open("/?view=services")
    tile(page, "Reddit").click(button="right")
    page.get_by_role("menuitem", name="Move to…").click()
    page.get_by_role("menuitem", name="Bookmarks The category").click()
    expect(page.locator("#inspector")).to_be_hidden()
    saved(page)
    assert site.read("bookmarks") == [{"Websites": [{"Reddit": [{"href": "https://reddit.com"}]}]}]


def test_a_draft_goes_as_it_is_on_the_page(site, sites):
    tile(sites, "Reddit").click()
    sites.fill("#f-description", "The front page")
    drag(sites, tile(sites, "Reddit"), nav(sites, "bookmarks"))
    saved(sites)
    assert "The front page" in site.text("bookmarks")
    assert "Reddit" not in site.text()


def test_a_bookmark_in_a_shape_of_its_own_stays(site):
    site.write(
        "bookmarks", "- Reading:\n  - Odd:\n    - href: https://a.example\n    - href: https://b.example\n"
    )
    page = site.open("/?view=bookmarks")
    drag(page, tile(page, "Odd"), nav(page, "services"))
    expect(page.locator(".toast--error")).to_contain_text("written in a way only bookmarks.yaml can have")
    assert names(page) == [["Reading", ["Odd"]]]


def test_something_found_only_goes_to_a_section(lab):
    page = lab.site.open("/?view=services")
    page.evaluate("import('/static/js/drag.js').then((m) => m.lift('found'))")
    box = nav(page, "bookmarks").bounding_box()
    page.mouse.move(box["x"] + 20, box["y"] + 10, steps=3)
    expect(nav(page, "bookmarks")).not_to_have_class("navitem is-drop")
