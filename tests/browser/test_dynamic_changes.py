"""The holding tank in the page: what goes missing or moves waits to be decided,
and a decision that changes a file is an edit like any other."""

import re

from playwright.sync_api import expect

from .conftest import saved
from .lab import NAS, SERVICES, dynamic, running, settings
from .test_dashboard import shown


def test_what_goes_missing_waits_to_be_decided(site, lab):
    lab.ready()
    page = dynamic(site)
    # Garage has no type: by machine, it is on the dashboard.
    page.locator("#dash-views label", has_text="Machine").click()
    expect(page.locator("#tank-count")).to_be_hidden()
    page.click("#tank-open")
    expect(page.locator("#tank-body")).to_contain_text("Nothing is waiting")
    page.click("#tank [data-close]")

    lab.gone("garage")
    page.reload()
    expect(page.locator("#tank-count")).to_have_text("1")
    missing = page.locator(".dash-tile", has_text="Garage")
    expect(missing).to_have_class(re.compile("is-down"))
    expect(missing.locator(".dash-state")).to_have_text("Down")
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text("Garage is gone from nas")
    item.get_by_role("button", name="Keep").click()
    expect(page.locator("#tank-body")).to_contain_text("Nothing is waiting")
    expect(page.locator("#tank-done .tank-item")).to_contain_text("Kept as it was")
    page.click("#tank [data-close]")
    expect(page.locator("#tank-count")).to_be_hidden()
    expect(missing).to_be_visible()


def test_removing_what_is_in_the_file_takes_it_out_of_the_file(site, lab):
    lab.ready()
    page = dynamic(site)
    lab.gone("plex")
    page.reload()
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text("Films is gone from nas")
    expect(item).to_contain_text("Removing it takes it out of services.yaml too.")
    item.get_by_role("button", name="Remove").click()
    expect(page.get_by_role("status")).to_contain_text("Removed Films from services.yaml")
    saved(page)
    assert "Films" not in site.text() and "Sonarr" in site.text()
    page.click("#tank [data-close]")
    expect(page.locator(".dash-tile", has_text="Films")).to_have_count(0)
    assert [group for group, _ in shown(page)] == ["Downloads", "Network"]


def test_an_address_that_moved_is_put_right_in_the_file(site, lab):
    site.write("services", SERVICES.replace(":8989", ":7000"))
    lab.ready()
    page = dynamic(site)
    expect(page.locator("#tank-count")).to_have_text("1")
    expect(page.locator(".dash-tile", has_text="Sonarr")).to_have_attribute("href", "http://nas.test:7000")
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text(
        "services.yaml says http://nas.test:7000, and it now answers at http://nas.test:8989."
    )
    item.get_by_role("button", name="Update the file").click()
    saved(page)
    assert site.read()[0]["Media"][1]["Sonarr"]["href"] == "http://nas.test:8989"
    page.click("#tank [data-close]")
    expect(page.locator(".dash-tile", has_text="Sonarr")).to_have_attribute("href", "http://nas.test:8989")
    page.click("#tank-open")
    item.get_by_role("button", name="Update the file").wait_for(state="detached")
    assert lab.http.get(lab.url).json()["waiting"] == 0


def test_a_new_app_shows_up_by_itself_or_waits(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    page.click("text=Ask first >> nth=0")
    page.fill("#dyn-set-stopped_days", "30")
    page.keyboard.press("Tab")
    expect(page.locator("#dyn-set-stopped_days")).to_have_value("30")
    page.click("#settings [data-close] >> nth=1")
    assert lab.http.get(lab.url).json()["options"]["additions"] == "ask"
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page.reload()
    expect(page.locator(".dash-tile", has_text="Radarr")).to_have_count(0)
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item", has_text="Radarr was found on nas")
    item.get_by_role("button", name="Add").click()
    page.click("#tank [data-close]")
    expect(page.locator(".dash-tile", has_text="Radarr")).to_have_attribute("href", "http://nas.test:7878")
