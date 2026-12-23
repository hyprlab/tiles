"""Settings > Machines: the machines asked, the command for another machine's
connector and the token in it, and when to ask about what goes missing."""

import re

from playwright.sync_api import expect

from .lab import machines, settings


def token_shown(page) -> str:
    return re.search(r"TILES_TOKEN=([0-9a-f]{48})", page.locator("#connector-command").inner_text()).group(1)


def test_the_command_says_everything_the_other_machine_needs(site, lab):
    page = machines(site)
    page.click("#machine-add")
    command = page.locator("#connector-command")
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
    page.fill("#connector-port", "5600")
    expect(command).to_contain_text('TILES_CONNECTOR_PORT: "5600"')
    page.click("text=docker run")
    expect(command).to_contain_text("-e TILES_CONNECTOR_PORT=5600")
    page.fill("#connector-url", "nowhere.test")
    page.keyboard.press("Enter")
    expect(page.locator("#connector-error")).to_contain_text("Nothing answers at https://nowhere.test:5600")
    page.fill("#connector-port", "")
    expect(command).to_contain_text("-e TILES_CONNECTOR_PORT=5599")


def test_the_button_turns_while_a_machine_is_being_connected(site, lab):
    page = machines(site)
    page.click("#machine-add")
    held = []
    page.route("**/api/dynamic/machines", lambda route: held.append(route))
    page.fill("#connector-url", "nas.test")
    button = page.locator("#connector-connect")
    button.click()
    expect(button).to_have_text("Connecting")
    expect(button).to_have_attribute("aria-busy", "true")
    expect(button).to_be_disabled()
    expect(button.locator("svg.spin")).to_be_visible()
    held[0].continue_()
    expect(page.locator("#machine-rows .row")).to_contain_text("nas")
    expect(page.locator("#dyn-set-summary")).to_have_text("1 machine connected")
    expect(page.get_by_role("status")).to_have_text(
        "Connected. What it runs is in Found services, beside your services."
    )
    page.click("#machine-add")
    expect(button).to_have_text("Connect")
    expect(button).to_be_enabled()
    expect(button.locator("svg")).to_have_count(0)


def test_the_token_stays_until_a_machine_has_connected_with_it(site, lab):
    page = machines(site)
    page.click("#machine-add")
    first = token_shown(page)
    # Settings is closed and the page loaded again, with the command already pasted somewhere.
    page.reload()
    settings(page)
    page.click("#machine-add")
    assert token_shown(page) == first
    page.fill("#connector-url", "nas.test")
    page.click("#connector-connect")
    expect(page.locator("#machine-rows .row")).to_contain_text("nas")
    page.click("#machine-add")
    assert token_shown(page) != first


def test_connecting_works_on_a_plain_http_address(site, lab):
    """There the browser gives a page neither the clipboard nor randomUUID."""
    page = machines(site)
    page.evaluate(
        """() => { Object.defineProperty(navigator, "clipboard", { value: undefined });
                   Object.defineProperty(crypto, "randomUUID", { value: undefined }); }"""
    )
    page.click("#machine-add")
    # The button is in the corner of the command it copies.
    box, copy = (
        page.locator("#connector-command").bounding_box(),
        page.locator("#connector-copy").bounding_box(),
    )
    assert copy["x"] + copy["width"] <= box["x"] + box["width"] and box["y"] <= copy["y"] < box["y"] + 20
    page.evaluate("document.addEventListener('copy', () => { window.copied = getSelection().toString(); })")
    page.get_by_role("button", name="Copy").click()
    expect(page.get_by_role("status")).to_have_text("Copied")
    assert page.evaluate("window.copied").startswith("docker rm -f tiles-connector")
    assert page.evaluate("getSelection().toString()") == ""


def test_a_machine_finds_the_devices_on_its_network_and_is_removed(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.connect()
    lab.finds("nas.test", FOUND)
    page = machines(site)
    row = page.locator("#machine-rows .row")
    row.get_by_role("switch", name="Find devices").check()
    expect(row).to_contain_text("10 devices on its network")
    row.get_by_role("button", name="Remove").click()
    expect(page.locator("#machine-rows")).to_be_hidden()
    expect(page.locator("#dyn-set-summary")).to_have_text("0 machines connected")


def test_settings_says_what_machines_are_for_and_how_many_are_connected(site, lab):
    page = machines(site)
    pane = page.locator("#settings-machines")
    expect(pane.locator(".setting").first.locator("p.text").first).to_have_text(
        "Connect Tiles to your Docker servers so it can monitor them and their networks for changes. Each "
        "machine runs a small connector used to communicate with Tiles. This connector is read-only."
    )
    expect(page.locator("#dyn-set-summary")).to_have_text("0 machines connected")
    expect(pane).not_to_contain_text("Open the setup")
    page.keyboard.press("Escape")
    lab.connect()
    settings(page)
    expect(page.locator("#dyn-set-summary")).to_have_text("1 machine connected")
    expect(page.locator("#machine-rows .row")).to_contain_text("nas")


def test_notifications_have_a_pane_of_their_own(site):
    page = site.open("/?view=dashboard")
    settings(page)
    expect(page.locator("#settings-machines")).not_to_contain_text("When to notify")
    expect(page.locator("#settings-machines")).not_to_contain_text("ntfy")
    page.click("#settings-tab-notifications")
    pane = page.locator("#settings-notifications")
    expect(page.locator("#settings-section-title")).to_have_text("Notifications")
    expect(pane.locator("h4").first).to_have_text("When to notify")
    # Straight from the heading to the waits.
    expect(pane.locator(".setting").first.locator("> p.text")).to_have_count(0)
    expect(pane).not_to_contain_text("Tell me somewhere else")
    # Both other ways of telling are off at first, and show nothing until turned on.
    app, email = (
        page.get_by_role("switch", name="Send notifications to another app"),
        page.get_by_role("switch", name="Email notifications"),
    )
    expect(app).not_to_be_checked()
    expect(email).not_to_be_checked()
    expect(page.locator("#dyn-set-notify_url")).to_be_hidden()
    expect(page.locator("#dyn-set-smtp_host")).to_be_hidden()
    expect(page.locator("#dyn-set-test-email")).to_be_hidden()
    # The three numbers stand in one column, whatever their units.
    lefts = {round(field.bounding_box()["x"]) for field in pane.locator(".with-unit .input").all()}
    assert len(lefts) == 1
    expect(page.locator("#dyn-set-quiet_days")).to_be_enabled()
    # Kept at once, and still there when the pane is opened again.
    app.check()
    page.fill("#dyn-set-notify_url", "http://127.0.0.1:9/tiles-test")
    page.locator("#dyn-set-notify_url").press("Tab")
    page.keyboard.press("Escape")
    settings(page, "notifications")
    expect(app).to_be_checked()
    expect(page.locator("#dyn-set-notify_url")).to_have_value("http://127.0.0.1:9/tiles-test")
    # Off again, what it needs goes, and is still there for the next time.
    app.uncheck()
    expect(page.locator("#dyn-set-notify_url")).to_be_hidden()
    app.check()
    expect(page.locator("#dyn-set-notify_url")).to_have_value("http://127.0.0.1:9/tiles-test")


def test_notifications_can_be_emailed_through_a_mail_server(site):
    page = site.open("/?view=dashboard")
    settings(page, "notifications")
    page.get_by_role("switch", name="Email notifications").check()
    test, said = page.locator("#dyn-set-test-email"), page.locator("#dyn-set-test-said")
    test.click()
    expect(said).to_contain_text("Fill in the mail server")
    expect(page.locator("#dyn-set-smtp_port")).to_have_value("587")
    for key, value in (
        ("smtp_host", "127.0.0.1"),
        ("smtp_port", "1"),
        ("smtp_from", "tiles@example.com"),
        ("smtp_to", "me@example.com"),
        ("smtp_password", "hunter2"),
    ):
        page.fill(f"#dyn-set-{key}", value)
        page.locator(f"#dyn-set-{key}").press("Tab")
    page.locator('#settings-notifications input[name="smtp_security"][value="none"] + span').click()
    # The password is kept, and never comes back to the page.
    password = page.locator("#dyn-set-smtp_password")
    expect(password).to_have_attribute("placeholder", "Saved")
    expect(password).to_have_value("")
    test.click()
    expect(said).to_have_text("Nothing answered at that server and port.")
    expect(said).to_have_class("note is-error")
    page.fill("#dyn-set-smtp_from", "nobody")
    page.locator("#dyn-set-smtp_from").press("Tab")
    expect(page.locator(".toast")).to_contain_text("That isn't an email address to send from.")


def test_a_machine_asked_without_encryption_says_so(site, lab):
    lab.post("/machines", {"url": "http://nas.test", "token": "t" * 48})
    page = machines(site)
    row = page.locator("#machine-rows .row")
    expect(row.locator(".machine-plain")).to_contain_text("Not encrypted.")
    # Connected again the usual way, it is the same machine, over HTTPS.
    page.click("#machine-add")
    page.fill("#connector-url", "nas.test")
    page.click("#connector-connect")
    expect(page.locator("#machine-rows .row")).to_have_count(1)
    expect(row).to_contain_text("https://nas.test:5599")
    expect(row.locator(".machine-plain")).to_have_count(0)


def test_this_machine_can_be_opened_at_its_ip_address_instead_of_a_name(site, lab):
    here = {"id": "local", "name": "This machine", "address": "lab.example.com", "ip": "10.0.0.9", "ok": True}
    page = site.open("/?view=dashboard")
    sent = []

    def answer(route):
        if route.request.method == "POST":
            sent.append(route.request.post_data_json)
            here["address"] = sent[-1]["address"]
        said = {"machines": [{**here, "count": 2}], "entries": [], "unplaced": [], "ignored": []}
        route.fulfill(json={**said, "options": {}, "waiting": 0, "docker": True, "ip": "10.0.0.9"})

    page.route(re.compile("/api/dynamic/(setup|machines)$"), answer)
    settings(page)
    row = page.locator("#machine-rows .row")
    expect(row).to_contain_text("10.0.0.9, 2 containers, opened at lab.example.com")
    row.get_by_role("button", name="Open its apps at 10.0.0.9").click()
    expect(row).to_contain_text("2 containers, opened at 10.0.0.9")
    expect(row.get_by_role("button", name="Open its apps at")).to_have_count(0)
    assert sent == [{"id": "local", "address": "10.0.0.9"}]
