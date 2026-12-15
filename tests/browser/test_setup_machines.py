"""The setup's first step: the command for another machine's connector, and the
token in it."""

import re

from playwright.sync_api import expect

from .lab import settings, setup


def token_shown(page) -> str:
    return re.search(r"TILES_TOKEN=([0-9a-f]{48})", page.locator("#setup-command").inner_text()).group(1)


def test_the_command_says_everything_the_other_machine_needs(site, lab):
    page = setup(site)
    page.click("#setup-another")
    command = page.locator("#setup-command")
    token = token_shown(page)
    lines = command.inner_text().splitlines()
    assert lines[:2] == [
        "docker rm -f tiles-connector 2>/dev/null",
        "docker run -d --name tiles-connector --restart unless-stopped \\",
    ]
    assert [line.strip(" \\") for line in lines[2:]] == [
        "--pull always --network host",
        "-v /var/run/docker.sock:/var/run/docker.sock:ro",
        f"-e TILES_TOKEN={token}",
        "-e TILES_CONNECTOR_PORT=5599",
        "-e TILES_DISCOVER=1",
        "hyprlab/tiles:latest python -m dynamic.connector",
    ]
    # Without looking around its network, the command doesn't let it.
    page.get_by_label("Also find the devices on its network").uncheck()
    expect(command).not_to_contain_text("TILES_DISCOVER")
    page.get_by_label("Also find the devices on its network").check()
    page.get_by_text("Compose", exact=True).click()
    for line in (
        f"TILES_TOKEN: {token}",
        'TILES_CONNECTOR_PORT: "5599"',
        'TILES_DISCOVER: "1"',
        "pull_policy: always",
        "network_mode: host",
    ):
        expect(command).to_contain_text(line)
    # Another port, typed beside the address, is in the command and is where it is asked.
    page.fill("#setup-port", "5600")
    expect(command).to_contain_text('TILES_CONNECTOR_PORT: "5600"')
    page.click("text=docker run")
    expect(command).to_contain_text("-e TILES_CONNECTOR_PORT=5600")
    page.fill("#setup-url", "nowhere.test")
    page.keyboard.press("Enter")
    expect(page.locator("#setup-connect-error")).to_contain_text(
        "Nothing answers at http://nowhere.test:5600"
    )
    page.fill("#setup-port", "")
    expect(command).to_contain_text("-e TILES_CONNECTOR_PORT=5599")


def test_the_button_turns_while_a_machine_is_being_connected(site, lab):
    page = setup(site)
    page.click("#setup-another")
    held = []
    page.route("**/api/dynamic/machines", lambda route: held.append(route))
    page.fill("#setup-url", "nas.test")
    button = page.locator("#setup-connect")
    button.click()
    expect(button).to_have_text("Connecting")
    expect(button).to_have_attribute("aria-busy", "true")
    expect(button).to_be_disabled()
    expect(button.locator("svg.spin")).to_be_visible()
    held[0].continue_()
    expect(page.locator("#setup-machines .row")).to_contain_text("nas")
    page.click("#setup-another")
    expect(button).to_have_text("Connect")
    expect(button).to_be_enabled()
    expect(button.locator("svg")).to_have_count(0)


def test_the_token_stays_until_a_machine_has_connected_with_it(site, lab):
    page = setup(site)
    page.click("#setup-another")
    first = token_shown(page)
    # The window is closed and the page loaded again, with the command already pasted somewhere.
    page.click("#setup-window [data-close]")
    page.reload()
    page.click("#tank-open")
    page.click("#tank-setup")
    page.click("#setup-back")
    page.click("#setup-another")
    assert token_shown(page) == first
    page.fill("#setup-url", "nas.test")
    page.click("#setup-connect")
    expect(page.locator("#setup-machines .row")).to_contain_text("nas")
    page.click("#setup-another")
    assert token_shown(page) != first


def test_the_setup_works_on_a_plain_http_address(site, lab):
    """There the browser gives a page neither the clipboard nor randomUUID."""
    page = setup(site)
    expect(page.locator(".setup-step:visible > h3")).to_have_text("Add machines")
    page.evaluate(
        """() => { Object.defineProperty(navigator, "clipboard", { value: undefined });
                   Object.defineProperty(crypto, "randomUUID", { value: undefined }); }"""
    )
    page.click("#setup-another")
    # The button is in the corner of the command it copies.
    box, copy = page.locator("#setup-command").bounding_box(), page.locator("#setup-copy").bounding_box()
    assert copy["x"] + copy["width"] <= box["x"] + box["width"] and box["y"] <= copy["y"] < box["y"] + 20
    page.evaluate("document.addEventListener('copy', () => { window.copied = getSelection().toString(); })")
    page.get_by_role("button", name="Copy").click()
    expect(page.get_by_role("status")).to_have_text("Copied")
    assert page.evaluate("window.copied").startswith("docker rm -f tiles-connector")
    assert page.evaluate("getSelection().toString()") == ""


def test_a_machine_finds_the_devices_on_its_network(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.connect()
    lab.finds("nas.test", FOUND)
    page = setup(site, "dashboard")
    row = page.locator("#setup-machines .row")
    row.get_by_role("switch", name="Find devices").check()
    expect(row).to_contain_text("10 devices on its network")
    page.click("#setup-next")
    show, found = page.locator("#bin-show"), page.locator("#bin-found")
    # One kind at a time, the containers first: no kind is part of another.
    expect(show).to_have_value("containers")
    expect(found.locator(".app-chip", has_text="Garage")).to_be_visible()
    expect(found).not_to_contain_text("pfSense")
    show.select_option(label="Network Infrastructure")
    expect(found.locator(".app-chip", has_text="pfSense")).to_be_visible()
    expect(found).not_to_contain_text("Living Room")
    expect(found).not_to_contain_text("Garage")
    expect(page.locator("#bin-hidden-box")).to_be_hidden()
    page.locator(".app-chip", has_text="pfSense").hover()
    expect(page.locator("#app-peek")).to_contain_text("Part of the network")
    show.select_option(label="End points")
    expect(found.locator(".app-chip", has_text="Living Room")).to_be_visible()
    expect(found).not_to_contain_text("pfSense")
    # Or every kind at once, in the list they choose for.
    show.select_option(label="All")
    for name in ("Garage", "pfSense", "Living Room"):
        expect(found.locator(".app-chip", has_text=name)).to_be_visible()
    expect(page.locator(".sort-bin #bin-show option")).to_have_text(
        ["Containers", "Network Infrastructure", "End points", "All"]
    )


def test_looking_again_finds_what_is_new_on_the_network_at_once(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.connect()
    lab.finds("nas.test", FOUND[:-1])
    page = setup(site, "dashboard")
    page.locator("#setup-machines .row").get_by_role("switch", name="Find devices").check()
    page.click("#setup-next")
    page.locator("#bin-show").select_option(label="End points")
    found = page.locator("#bin-found")
    expect(found).not_to_contain_text("Living Room")
    # Not ten minutes on: the network is looked at again only because it was asked.
    lab.finds("nas.test", FOUND)
    held = []
    page.route("**/api/dynamic/refresh", lambda route: held.append(route))
    button = page.get_by_role("button", name="Re-scan machines and networks")
    expect(button).to_have_attribute("title", "Re-scan machines and networks")
    button.click()
    expect(button).to_have_attribute("aria-busy", "true")
    expect(button).to_be_disabled()
    expect(button.locator("svg.spin")).to_be_visible()
    held[0].continue_()
    expect(found.locator(".app-chip", has_text="Living Room")).to_be_visible()
    expect(button).to_have_attribute("aria-busy", "false")
    expect(button.locator("svg.spin")).to_have_count(0)


def test_the_kinds_are_shown_only_once_a_machine_looks_around(site, lab):
    lab.connect()
    page = setup(site, "dashboard")
    # Settings > Machines says what machines are for; the setup goes straight to them.
    expect(page.locator(".setup-step[data-step=machines] > p.text")).to_have_count(0)
    page.click("#setup-next")
    expect(page.locator("#sort-show")).to_be_hidden()
    page.click("#setup-window [data-close]")
    settings(page)
    expect(page.locator("#pane-machines")).not_to_contain_text("From the network")


def test_settings_says_what_machines_are_for_and_how_many_are_connected(site, lab):
    page = site.open("/?view=dashboard")
    settings(page)
    expect(page.locator("#pane-machines .setting").first.locator("p.text").first).to_have_text(
        "Connect Tiles to your Docker servers so it can monitor them and their networks for changes. Each "
        "machine runs a small connector used to communicate with Tiles. This connector is read-only."
    )
    expect(page.locator("#dyn-set-summary")).to_have_text("0 machines connected")
    page.keyboard.press("Escape")
    lab.connect()
    settings(page)
    expect(page.locator("#dyn-set-summary")).to_have_text("1 machine connected")


def test_when_to_ask_says_what_it_does_and_the_address_wait_follows_its_check(site):
    page = site.open("/?view=dashboard")
    settings(page)
    pane = page.locator("#pane-machines")
    expect(pane).to_contain_text("Tiles never takes an entry out of services.yaml by itself.")
    expect(pane).not_to_contain_text("the bin")
    check, wait = page.locator("#dyn-set-links"), page.locator("#dyn-set-quiet_days")
    expect(check).to_be_checked()
    expect(wait).to_be_enabled()
    check.uncheck()
    expect(wait).to_be_disabled()
    check.check()
    expect(wait).to_be_enabled()
