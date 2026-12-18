"""Service status chips in the panel: Ping and Site monitor are switches, each showing
its field filled in for you, and either can be changed by hand."""

from playwright.sync_api import expect

from .conftest import keep, tile, until

SERVICES = """---
- Media:
    - Plex: {href: "http://10.0.0.5:32400"}
    - Books: {href: "https://books.example.com", ping: books.example.com}
- Network:
    - Router: {href: "http://router.lan"}
"""


def opened(site, name):
    site.write("services", SERVICES)
    page = site.open("/?view=services")
    tile(page, name).click()
    return page


def test_turned_on_each_is_filled_in(site):
    page = opened(site, "Plex")
    ping, monitor = page.get_by_role("switch", name="Ping"), page.get_by_role("switch", name="Site monitor")
    expect(ping).not_to_be_checked()
    # Nothing found is this entry, so there is no state of its own to show.
    expect(page.locator("#state-row")).to_be_hidden()
    # Each says what it checks, beside it.
    page.locator("label", has=monitor).hover()
    expect(page.locator("#status-tip")).to_contain_text("web request")
    expect(page.locator("#f-ping")).to_be_hidden()
    ping.check()
    expect(page.locator("#f-ping")).to_have_value("10.0.0.5")
    monitor.check()
    expect(page.locator("#f-siteMonitor")).to_have_value("http://10.0.0.5:32400")
    keep(page)
    plex = site.read()[0]["Media"][0]["Plex"]
    assert plex["ping"] == "10.0.0.5" and plex["siteMonitor"] == "http://10.0.0.5:32400"
    # The site monitor has its own field, so it isn't among the other settings.
    expect(page.locator("#more-keys")).to_have_text("")


def test_the_switches_are_the_kits(site):
    """Drawn as every other switch is, not dressed as a text field."""
    page = opened(site, "Plex")
    for name in ("Ping", "Site monitor"):
        switch = page.get_by_role("switch", name=name)
        expect(switch).to_have_css("border-top-width", "0px")
        expect(switch).to_have_css("padding-left", "0px")
        expect(switch).to_have_css("height", "20px")


def test_with_no_ip_address_known_it_is_typed(site):
    page = opened(site, "Router")
    page.get_by_role("switch", name="Ping").check()
    field = page.locator("#f-ping")
    expect(field).to_be_visible()
    expect(field).to_have_value("")
    expect(field).to_be_focused()
    field.fill("10.0.0.1")
    keep(page)
    assert site.read()[1]["Network"][0]["Router"]["ping"] == "10.0.0.1"


def test_a_host_name_is_kept_and_turning_it_off_takes_it_out(site):
    page = opened(site, "Books")
    ping = page.get_by_role("switch", name="Ping")
    expect(ping).to_be_checked()
    expect(page.locator("#f-ping")).to_have_value("books.example.com")
    ping.uncheck()
    expect(page.locator("#f-ping")).to_be_hidden()
    keep(page)
    assert "ping" not in site.read()[0]["Media"][1]["Books"]


def test_the_container_state_is_shown_until_turned_off(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Sonarr").click()
    state = page.get_by_role("switch", name="Container state")
    expect(state).to_be_checked()
    page.locator("#state-row").hover()
    expect(page.locator("#status-tip")).to_contain_text("container on nas")
    state.uncheck()
    until(page, lambda: next(e for e in lab.setup()["entries"] if e["name"] == "Sonarr")["show"] is False)
    page.goto(site.url + "/?view=dashboard")
    sonarr = page.locator(".dash-tile", has_text="Sonarr")
    expect(sonarr).to_be_visible()
    expect(sonarr.locator(".dash-state")).to_have_text("")
    # Shown again, it says how the container is doing.
    lab.post("/show", {"entry": "s:services:Sonarr", "show": True})
    page.reload()
    expect(page.locator(".dash-tile", has_text="Sonarr").locator(".dash-state")).to_have_text("Running")


def test_notifications_stay_on_while_it_follows_it(site, lab):
    lab.connect()
    lab.post("/options", {"follow": True})
    page = site.open("/?view=services")
    tile(page, "Sonarr").click()
    box = page.locator("#found-link")
    follow, notify = (
        box.get_by_role("switch", name="Follow it when it moves"),
        box.get_by_role("switch", name="Notifications"),
    )

    def sonarr():
        return next(e for e in lab.setup()["entries"] if e["name"] == "Sonarr")

    notify.uncheck()
    until(page, lambda: sonarr()["notify"] is False)
    # Following it turns Notifications on, and holds it there.
    follow.check()
    expect(notify).to_be_checked()
    expect(notify).to_be_disabled()
    until(page, lambda: sonarr()["keep"] and sonarr()["notify"])
    # Only once it stops following it can Notifications be turned off.
    follow.uncheck()
    expect(notify).to_be_enabled()
    expect(notify).to_be_checked()
    notify.uncheck()
    until(page, lambda: not sonarr()["keep"] and sonarr()["notify"] is False)


def test_a_container_that_is_gone_says_so_on_its_chip(site, lab):
    lab.connect()
    lab.gone("sonarr")
    page = site.open("/?view=dashboard")
    chip = page.locator(".dash-tile", has_text="Sonarr").locator(".dash-chip")
    expect(chip).to_have_text("Container down")
    page.locator(".dash-cell", has_text="Sonarr").hover()
    peek = page.locator("#dash-peek")
    expect(peek.locator("dt")).to_contain_text(["Container", "Host", "Status"])
    expect(peek.locator("dd", has_text="Missing")).to_have_attribute("data-up", "false")


def test_checked_again_a_container_is_asked_of_its_machine(site, lab):
    lab.connect()
    page = site.open("/?view=dashboard")
    page.locator(".dash-cell", has_text="Sonarr").hover()
    peek = page.locator("#dash-peek")
    expect(peek).to_be_visible()
    with page.expect_request("**/api/dynamic/scan") as scan:
        peek.get_by_role("button", name="Refresh status").click()
    assert scan.value.method == "POST"
    expect(peek.locator(".peek-action")).not_to_have_attribute("aria-busy", "true")
    expect(peek.locator("dd", has_text="Running")).to_be_visible()


def test_one_watched_only_by_its_site_monitor_can_be_kept_quiet(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Router").click()
    quiet = page.locator("#found-none").get_by_role("switch", name="Notifications")
    # With nothing to tell of, there is nothing to turn off.
    expect(page.locator("#found-none")).to_be_visible()
    expect(quiet).to_be_hidden()
    page.get_by_role("switch", name="Site monitor").check()
    expect(quiet).to_be_checked()
    keep(page)
    quiet.uncheck()
    until(
        page,
        lambda: next(row for row in lab.setup()["entries"] if row["name"] == "Router")["notify"] is False,
    )
    page.reload()
    tile(page, "Router").click()
    expect(quiet).not_to_be_checked()
