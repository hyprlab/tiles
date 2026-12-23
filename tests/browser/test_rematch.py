"""Changing what a service is matched to: everything found is in the list, what is a
service's already with a green check and whose it is, and picking it moves it."""

import re

from playwright.sync_api import expect

from .conftest import saved, tile, until
from .lab import found, remove_match


def containers(lab):
    """{service: the container it is}."""
    return {row["name"]: (row["found"] or {}).get("container") for row in lab.setup()["entries"]}


def agree(page, address="leave"):
    """To the match being changed, and the address left as it is, or updated."""
    page.get_by_role("menuitem", name=f"Change the match and {address} the address").click()


def test_the_list_has_everything_found_and_checks_what_is_matched(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Router").click()
    page.click("#found-match")
    rows = page.get_by_role("menuitem")
    names = ("Garage", "PostgreSQL", "Plex", "Sonarr")
    expect(rows).to_have_text([re.compile(f"^{name}, on nas") for name in names])
    expect(rows.filter(has=page.locator(".menu-tick"))).to_have_text(
        [re.compile("^Plex"), re.compile("^Sonarr")]
    )
    assert (
        rows.nth(2).locator(".menu-tick").evaluate("el => getComputedStyle(el).color") == "rgb(46, 139, 79)"
    )
    # Found by the service it is matched to as well.
    page.keyboard.type("films")
    expect(rows).to_have_count(1)
    expect(rows).to_contain_text("Matched to Films, in Media")


def test_picking_what_is_another_services_moves_the_match(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    before = site.text()
    tile(page, "Router").click()
    page.click("#found-match")
    page.get_by_role("menuitem", name="Plex, on nas").click()
    # Asked first, with every service whose match changes, and the address with it.
    expect(page.get_by_role("button", name="Back from Change the match?")).to_be_visible()
    expect(page.locator(".menu-changes dt")).to_have_text(
        ["Router, in Network", "Films, in Media", "Address"]
    )
    expect(page.locator(".menu-changes dd")).to_have_text(
        [
            "Not matchedplex, on nas",
            "plex, on nasNot matched",
            "http://router.lanhttp://nas.test:32400",
        ]
    )
    agree(page)
    expect(page.get_by_role("status")).to_contain_text(
        "Router is matched to plex. Films is no longer matched to it."
    )
    assert containers(lab) == {"Films": None, "Sonarr": "sonarr", "Router": "plex"}
    expect(page.locator("#found-name")).to_have_text("plex")
    tile(page, "Films").click()
    expect(page.locator("#found-none")).to_be_visible()
    assert site.text() == before


def test_a_matched_service_can_be_matched_to_something_else(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Sonarr").click()
    page.get_by_role("button", name="Change match…").click()
    # What it is now comes first, and picking that changes nothing.
    now = page.get_by_role("menuitem").first
    expect(now).to_contain_text("Matched to this service")
    now.click()
    assert containers(lab)["Sonarr"] == "sonarr"
    page.click("#found-rematch")
    page.get_by_role("menuitem", name="Garage, on nas").click()
    agree(page)
    expect(page.get_by_role("status")).to_contain_text("Sonarr is matched to garage instead of sonarr")
    expect(page.locator("#found-name")).to_have_text("garage")
    # What it was is offered again, and isn't taken to be it by itself.
    lab.scan()
    assert containers(lab)["Sonarr"] == "garage"
    page.click("#found-open")
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Sonarr"])


def test_something_found_takes_the_place_of_what_a_service_was(site, lab):
    lab.connect()
    page = found(site)
    page.locator("#bin-found .app-chip", has_text="Garage").click()
    page.get_by_role("menuitem", name="Match to a service").click()
    page.get_by_role("menuitem", name="Films").click()
    agree(page)
    expect(page.get_by_role("status")).to_contain_text("Films is matched to garage instead of plex")
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Plex"])
    assert containers(lab)["Films"] == "garage"


def test_one_being_added_takes_a_match_once_it_is_saved(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    page.click("#add-item")
    page.click("#found-match")
    page.locator(".menu button", has_text="Plex, on nas").click()
    # Nothing was typed for its address, so only the match is asked about.
    expect(page.locator(".menu-changes dt")).to_have_text(["This service", "Films, in Media"])
    page.get_by_role("menuitem", name="Change the match").click()
    expect(page.locator("#f-href")).to_have_value("http://nas.test:32400")
    page.fill("#f-name", "Movies")
    assert containers(lab)["Films"] == "plex"
    page.click("#draft-save")
    saved(page)
    until(page, lambda: containers(lab).get("Movies") == "plex")
    assert containers(lab)["Films"] is None


def test_a_change_of_match_can_be_called_off(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Sonarr").click()
    before = containers(lab)
    for call_off in (
        lambda: page.get_by_role("menuitem", name="Cancel").click(),
        lambda: page.keyboard.press("Escape"),
    ):
        page.click("#found-rematch")
        page.get_by_role("menuitem", name="Plex, on nas").click()
        expect(page.locator(".menu-changes dt")).to_have_text(
            ["Sonarr, in Media", "Films, in Media", "Address"]
        )
        call_off()
        expect(page.locator(".menu")).to_have_count(0)
        assert containers(lab) == before
    # Or back to the list, to pick another.
    page.click("#found-rematch")
    page.get_by_role("menuitem", name="Plex, on nas").click()
    page.get_by_role("button", name="Back from Change the match?").click()
    page.get_by_role("menuitem", name="Garage, on nas").click()
    agree(page, "update")
    expect(page.locator("#f-href")).to_have_value("http://nas.test:5000")
    until(page, lambda: containers(lab) == {**before, "Sonarr": "garage"})


def test_a_change_at_the_same_address_is_asked_about_too(site, lab):
    lab.connect()
    lab.post(
        "/placed", {"entry": "s:services:Films", "key": "c:" + lab.setup()["machines"][0]["id"] + ":garage"}
    )
    page = site.open("/?view=services")
    tile(page, "Films").click()
    page.click("#found-rematch")
    page.get_by_role("menuitem", name="Plex, on nas").click()
    expect(page.get_by_role("menuitem")).to_have_text(["Change the match", "Cancel"])
    page.get_by_role("menuitem", name="Change the match").click()
    expect(page.get_by_role("status")).to_contain_text("Films is matched to plex instead of garage")


def test_removing_a_match_is_asked_about_first(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Films").click()
    for call_off in (
        lambda: page.get_by_role("menuitem", name="Cancel").click(),
        lambda: page.keyboard.press("Escape"),
    ):
        page.get_by_role("button", name="Remove match").click()
        expect(page.locator(".menu-heading")).to_have_text("Remove the match?")
        expect(page.locator(".menu-note p")).to_have_count(0)
        expect(page.locator(".menu-changes dt")).to_have_text(["Films, in Media"])
        expect(page.locator(".menu-changes dd")).to_have_text(["plex, on nasNot matched"])
        call_off()
        expect(page.locator(".menu")).to_have_count(0)
        assert containers(lab)["Films"] == "plex"
    remove_match(page)
    expect(page.locator("#found-none")).to_be_visible()
    # Its address and name are still alike, and it isn't matched again by itself.
    lab.scan()
    assert containers(lab)["Films"] is None
