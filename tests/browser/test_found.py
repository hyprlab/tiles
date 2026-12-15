"""What was found on the machines, in the page: put in a group of services.yaml
by hand, waiting in the bin when it is new, entries kept up to date with it, and
nothing taken out of the file without being told."""

import re

from playwright.sync_api import expect

from .conftest import saved, until
from .lab import NAS, SERVICES, carry, running, services


def test_what_was_found_is_put_in_a_group_by_hand(site, lab):
    lab.connect()
    page = services(site)
    found = page.locator("#bin-found")
    # Films and Sonarr are in the file already; the database only serves the others.
    expect(found.locator(".app-chip-name")).to_have_text(["Garage"])
    expect(page.locator("#bin-hidden-count")).to_have_text("1")
    expect(page.locator("#bin-hidden-box > .note")).to_have_count(0)
    films = page.locator(".setup-section[data-name=Media]").locator(".app-chip", has_text="Films")
    expect(films).to_have_class(re.compile("is-linked"))
    films.hover()
    expect(page.locator("#app-peek")).to_contain_text("Plex, on nas")
    media = page.locator(".setup-section[data-name=Media]")
    garage, films = (
        found.locator(".app-chip", has_text="Garage"),
        media.locator(".app-chip", has_text="Films"),
    )
    carry(page, garage, films)
    expect(page.get_by_role("status")).to_contain_text("Added Garage to Media")
    expect(page.locator("#bin-empty")).to_be_visible()
    # Undone, it is found again; nothing was written meanwhile.
    page.locator(".toast button", has_text="Undo").click()
    expect(found.locator(".app-chip-name")).to_have_text(["Garage"])
    carry(page, garage, films)
    # Listed by name here; written only once Done is confirmed.
    expect(media.locator(".app-chip-name")).to_have_text(["Films", "Garage", "Sonarr"])
    expect(page.locator("#setup-note")).to_contain_text("1 change to write when you press Done")
    page.wait_for_timeout(900)
    assert "Garage" not in site.text()
    page.click("#setup-next")
    expect(page.locator("#ask-title")).to_have_text("Write your changes to services.yaml?")
    page.click("#ask-no")
    expect(page.locator("#setup-window")).to_be_visible()
    assert "Garage" not in site.text()
    page.click("#setup-next")
    expect(page.locator("#ask-text")).to_have_text(
        "1 change will be written to services.yaml. A backup is kept in Settings > Backups."
    )
    expect(page.locator("#ask-yes")).to_have_text("Write changes")
    page.click("#ask-yes")
    expect(page.locator("#setup-window")).to_be_hidden()
    saved(page)
    # At the end of its group in the file, so at its foot on the dashboard; kept up to date.
    text = site.text()
    assert text.index("Sonarr:") < text.index("Garage:") < text.index("- Network:")
    assert "href: http://nas.test:5000" in text
    until(page, lambda: next(e for e in lab.setup()["entries"] if e["name"] == "Garage")["keep"])


def test_a_ring_says_an_entry_is_matched_evenly_on_every_side(site, lab):
    lab.connect()
    page = services(site)
    films = page.locator(".setup-section[data-name=Media]").locator(".app-chip", has_text="Films")
    expect(films).to_have_class(re.compile("is-linked"))
    # Its ring is a border, the same on every side at any screen scale, not a shadow.
    ring = films.locator(".plate").evaluate(
        "p => { const s = getComputedStyle(p); return ['Top', 'Right', 'Bottom', 'Left']"
        ".map((side) => s[`border${side}Width`]).concat(s.boxShadow); }"
    )
    assert ring == ["2px", "2px", "2px", "2px", "none"]
    # What it means is said above.
    expect(page.locator(".sort-key")).to_contain_text("A ring means the entry is matched")


def test_closing_the_setup_lets_go_of_what_was_not_written(site, lab):
    lab.connect()
    page = services(site)
    before = site.text()
    media = page.locator(".setup-section[data-name=Media]")
    carry(
        page,
        page.locator("#bin-found .app-chip", has_text="Garage"),
        media.locator(".app-chip", has_text="Films"),
    )
    expect(media.locator(".app-chip-name")).to_have_text(["Films", "Garage", "Sonarr"])
    page.keyboard.press("Escape")
    expect(page.locator("#ask-title")).to_have_text("Discard your changes?")
    page.click("#ask-no")
    expect(page.locator("#setup-window")).to_be_visible()
    page.click("#setup-window [data-close]")
    page.click("#ask-yes")
    expect(page.locator("#setup-window")).to_be_hidden()
    expect(page.locator("[data-iid]", has_text="Garage")).to_have_count(0)
    # Nothing is written, then or after; opened again, it is found as before.
    page.wait_for_timeout(900)
    assert site.text() == before
    page.click("#setup-open")
    expect(page.locator("#bin-found .app-chip-name")).to_have_text(["Garage"])
    expect(page.locator("#setup-note")).not_to_contain_text("to write")


def test_something_new_waits_in_the_bin_and_is_added_from_there(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.scan()
    page.reload()
    expect(page.locator("#tank-count")).to_have_text("1")
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text("Radarr was found on nas")
    item.get_by_role("button", name="Add to a group").click()
    page.locator(".menu button", has_text="Media").click()
    # It is open in the panel, to be named and given an icon as wanted.
    expect(page.locator("#f-name")).to_have_value("Radarr")
    saved(page)
    assert "Radarr:" in site.text() and "http://nas.test:7878" in site.text()
    expect(page.locator("#tank-count")).to_be_hidden()


def test_an_entry_kept_up_to_date_follows_its_container_and_can_be_put_back(site, lab):
    lab.connect()
    page = services(site)
    page.locator(".app-chip", has_text="Sonarr").click()
    page.locator(".menu button", has_text="Keep it up to date").click()
    page.click("#setup-window [data-close]")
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
    expect(page.locator("#tank-count")).to_have_text("1")
    expect(page.locator(".dash-tile", has_text="Films")).to_have_class(re.compile("is-down"))
    page.click("#tank-open")
    item = page.locator("#tank-waiting .tank-item")
    expect(item).to_contain_text("Films is gone from nas")
    item.get_by_role("button", name="Remove the entry").click()
    expect(page.locator("#tank-body")).to_contain_text("Nothing is waiting")
    assert "Films" not in site.text() and "Sonarr" in site.text()
    page.click("#tank [data-close]")
    expect(page.locator(".dash-tile", has_text="Films")).to_have_count(0)


def test_the_panel_says_what_an_entry_is(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    page.locator("[data-iid]", has_text="Films").click()
    box = page.locator("#found-link")
    expect(box).to_contain_text("Plex, on nas: Running")
    box.get_by_role("switch", name="Keep it up to date").check()
    until(page, lambda: lab.setup()["entries"][0]["keep"])
    page.locator("[data-iid]", has_text="Router").click()
    expect(box).to_be_hidden()


def test_the_bar_opens_the_setup_where_it_is_wanted(site, lab):
    page = site.open("/?view=dashboard")
    page.click("#setup-open")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Add machines")
    page.click("#setup-window [data-close]")
    lab.connect()
    page.reload()
    page.click("#setup-open")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Your services")


GROWING = """() => new Promise((done) => {
  const box = document.querySelector("#setup-window"), widths = [];
  const end = performance.now() + 600;
  (function look() {
    widths.push(Math.round(box.getBoundingClientRect().width));
    if (performance.now() < end) requestAnimationFrame(look); else done(widths);
  })();
  document.querySelector("#setup-next").click();
})"""


def test_the_setup_grows_to_its_second_step_smoothly(site, lab):
    lab.connect()
    page = site.open(
        "/?view=dashboard", viewport={"width": 1600, "height": 900}, reduced_motion="no-preference"
    )
    page.click("#setup-open")
    page.click("#setup-back")
    # Back on the first step, it has shrunk the same way.
    page.wait_for_function("document.querySelector('#setup-window').getBoundingClientRect().width === 820")
    widths = page.evaluate(GROWING)
    assert widths[0] == 820 and widths[-1] == 1480
    # On its way there, not at once.
    assert len({w for w in widths if 820 < w < 1480}) >= 3


def test_a_dot_is_green_when_up_red_when_down_and_absent_when_unknown(site, lab):
    site.write(
        "services",
        SERVICES + "  - Dead:\n      href: http://127.0.0.1:1\n      siteMonitor: http://127.0.0.1:1\n",
    )
    lab.connect()
    lab.later(6)
    page = services(site)
    dot = "el => getComputedStyle(el, '::after').backgroundColor"
    up, down = page.locator(".app-chip", has_text="Films"), page.locator(".app-chip", has_text="Dead")
    expect(down).to_have_attribute("data-up", "false")
    assert down.evaluate(dot) == "rgb(179, 54, 45)"
    assert up.evaluate(dot) == "rgb(46, 139, 79)"
    assert page.locator(".app-chip", has_text="Router").evaluate(dot) == "rgba(0, 0, 0, 0)"
    down.hover()
    expect(page.locator("#app-peek .peek-state")).to_have_text("Can't be reached")
