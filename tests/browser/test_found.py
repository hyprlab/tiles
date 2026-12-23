"""What was found on the machines, in the page: waiting in the bin when it is new,
entries kept up to date with it, and nothing taken out of the file without being
told. Putting it in a section is in test_found_panel.py."""

import re

from playwright.sync_api import expect

from .conftest import saved, tile, until
from .lab import NAS, leave_address, remove_match, running, settings


def test_something_new_waits_in_the_bin_and_is_added_from_there(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page.reload()
    expect(page.locator("#tank-dot")).to_be_visible()
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text("Radarr was found on nas")
    item.get_by_role("button", name="Add to a group").click()
    page.locator(".menu button", has_text="Media").click()
    # It is open in the panel, to be named and given an icon as wanted.
    expect(page.locator("#f-name")).to_have_value("Radarr")
    saved(page)
    assert "Radarr:" in site.text() and "http://nas.test:7878" in site.text()
    expect(page.locator("#tank-dot")).to_be_hidden()
    until(page, lambda: next(e for e in lab.setup()["entries"] if e["name"] == "Radarr")["keep"])


def test_an_entry_kept_up_to_date_follows_its_container_and_can_be_put_back(site, lab):
    lab.connect()
    lab.post("/options", {"follow": True})
    page = site.open("/?view=services")
    tile(page, "Sonarr").click()
    page.locator("#found-link").get_by_role("switch", name="Follow it when it moves").check()
    until(page, lambda: next(e for e in lab.setup()["entries"] if e["name"] == "Sonarr")["keep"])
    lab.has(
        "nas.test",
        [
            running("sonarr", "lscr.io/linuxserver/sonarr", 8990) if each["name"] == "sonarr" else each
            for each in NAS
        ],
    )
    lab.scan()
    assert "http://nas.test:8990" in site.text()
    page.click("#tank-open")
    done = page.locator("#tank-done .tank-item", has_text="Sonarr was updated")
    expect(done).to_contain_text("Address: http://nas.test:8989 is now http://nas.test:8990")
    done.get_by_role("button", name="Put it back").click()
    expect(page.locator("#tank-done .tank-item", has_text="Sonarr")).to_contain_text("Put back")
    assert "http://nas.test:8989" in site.text()


def test_what_goes_missing_waits_and_removing_it_takes_it_out_of_the_file(site, lab):
    lab.connect()
    page = site.open("/?view=dashboard")
    lab.gone("plex")
    page.reload()
    expect(page.locator("#tank-dot")).to_be_visible()
    expect(page.locator(".dash-tile", has_text="Films")).to_have_class(re.compile("is-down"))
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text("Films is gone from nas")
    item.get_by_role("button", name="Remove the entry").click()
    expect(page.locator("#tank-waiting")).to_have_count(0)
    expect(page.locator("#tank-body")).not_to_contain_text("Nothing is waiting")
    assert "Films" not in site.text() and "Sonarr" in site.text()
    page.click("#tank-close")
    expect(page.locator(".dash-tile", has_text="Films")).to_have_count(0)


def test_the_panel_says_what_an_entry_is(site, lab):
    lab.connect()
    lab.post("/options", {"follow": True})
    page = site.open("/?view=services")
    page.locator("[data-iid]", has_text="Films").click()
    box = page.locator("#found-link")
    # What it is, where, and how it is doing, a line each. nas.test is no IP address.
    expect(box.locator(".found-facts dt:visible")).to_have_text(["Container", "Host", "Status"])
    expect(box.locator(".found-facts dd:visible")).to_have_text(["plex", "nas", "Running"])
    box.get_by_role("switch", name="Follow it when it moves").check()
    until(page, lambda: lab.setup()["entries"][0]["keep"])
    page.locator("[data-iid]", has_text="Router").click()
    expect(box).to_be_hidden()


def test_the_panel_says_the_ip_address_and_port_it_answers_at(site, lab):
    lab.post("/machines", {"url": "nas.test", "token": "t" * 48, "address": "10.0.0.5"})
    page = site.open("/?view=services")
    page.locator("[data-iid]", has_text="Sonarr").click()
    facts = page.locator("#found-link .found-facts")
    expect(facts.locator("dt")).to_have_text(["Container", "Host", "IP and port", "Status"])
    expect(facts.locator("dd").nth(2)).to_have_text("10.0.0.5:8989")
    # Matching one by hand says the same.
    tile(page, "Router").click()
    page.click("#found-match")
    page.get_by_role("menuitem", name="Garage, on nas").click()
    leave_address(page)
    expect(page.get_by_role("status")).to_contain_text("Router is matched to garage (10.0.0.5:5000)")


def test_nothing_follows_until_matched_services_are_updated_automatically(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Sonarr").click()
    follow = page.locator("#found-link").get_by_role("switch", name="Follow it when it moves")
    expect(follow).to_be_disabled()
    expect(follow).not_to_be_checked()
    expect(page.locator("#found-keep-row")).to_have_attribute(
        "data-tip", re.compile("Settings > Notifications")
    )
    settings(page, "notifications")
    automatic = page.get_by_role("switch", name="Update matched services automatically")
    expect(automatic).not_to_be_checked()
    automatic.check()
    until(page, lambda: lab.setup()["options"]["follow"] is True)
    page.keyboard.press("Escape")
    tile(page, "Sonarr").click()
    expect(follow).to_be_enabled()


def test_with_no_machine_the_bin_leads_to_settings(site, lab):
    page = site.open("/?view=services")
    page.click("#tank-open")
    page.locator(".tank-start").get_by_role("button", name="Connect").click()
    expect(page.locator("#settings-machines")).to_be_visible()


def test_a_new_service_is_matched_to_something_found_before_it_is_saved(site, lab):
    lab.connect()
    lab.post("/options", {"follow": True})
    page = site.open("/?view=services")
    page.click("#add-item")
    page.locator("#found-none").get_by_role("button", name="Match to…").click()
    page.locator(".menu button", has_text="Garage").click()
    # What it left empty is filled in from what it is.
    expect(page.locator("#f-name")).to_have_value("Garage")
    expect(page.locator("#f-href")).to_have_value("http://nas.test:5000")
    box = page.locator("#found-link")
    expect(box.locator(".found-facts dd:visible")).to_have_text(["garage", "nas", "Running"])
    follow = box.get_by_role("switch", name="Follow it when it moves")
    notify = box.get_by_role("switch", name="Notifications")
    expect(follow).to_be_checked()
    expect(notify).to_be_disabled()
    follow.uncheck()
    notify.uncheck()
    assert "Garage" not in site.text()
    page.click("#draft-save")
    saved(page)
    assert "Garage:" in site.text()

    def garage():
        return next((e for e in lab.setup()["entries"] if e["name"] == "Garage"), {})

    until(page, lambda: garage().get("how") == "linked")
    assert garage()["keep"] is False and garage()["notify"] is False
    expect(box.locator(".found-facts dd").first).to_have_text("garage")


def test_a_new_service_can_be_said_not_to_be_what_it_was_matched_to(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    page.click("#add-item")
    page.locator("#found-none").get_by_role("button", name="Match to…").click()
    page.locator(".menu button", has_text="Garage").click()
    expect(page.locator("#f-name")).to_have_value("Garage")
    remove_match(page)
    expect(page.locator("#found-link")).to_be_hidden()
    expect(page.locator("#found-none")).to_be_visible()
    page.click("#draft-save")
    saved(page)
    until(page, lambda: any(e["name"] == "Garage" for e in lab.setup()["entries"]))
    assert next(e for e in lab.setup()["entries"] if e["name"] == "Garage")["how"] != "linked"
