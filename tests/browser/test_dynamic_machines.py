"""The setup's first step: the command for another machine's connector, and the
token in it."""

import re

from playwright.sync_api import expect

from .lab import dynamic, settings


def token_shown(page) -> str:
    return re.search(r"TILES_TOKEN=([0-9a-f]{48})", page.locator("#setup-command").inner_text()).group(1)


def test_the_command_says_everything_the_other_machine_needs(site, lab):
    page = dynamic(site)
    page.click(".blank .btn")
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
    page = dynamic(site)
    page.click(".blank .btn")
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
    page = dynamic(site)
    page.click(".blank .btn")
    page.click("#setup-another")
    first = token_shown(page)
    # The window is closed and the page loaded again, with the command already pasted somewhere.
    page.click("#dynamic-setup [data-close]")
    page.reload()
    page.click(".blank .btn")
    page.click("#setup-another")
    assert token_shown(page) == first
    page.fill("#setup-url", "nas.test")
    page.click("#setup-connect")
    expect(page.locator("#setup-machines .row")).to_contain_text("nas")
    page.click("#setup-another")
    assert token_shown(page) != first


def test_the_setup_works_on_a_plain_http_address(site, lab):
    """There the browser gives a page neither the clipboard nor randomUUID."""
    page = dynamic(site)
    expect(page.locator(".blank p")).to_contain_text("always asks you before removing anything")
    page.click(".blank .btn")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Add machines")
    expect(page.locator(".setup-step:visible > .text")).to_contain_text("This machine is asked directly.")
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
    page.click("#setup-next")
    names = page.locator("#sort-sections .setup-section-top .input")
    # Before any machine is asked, the types of what is in services.yaml: Films by its name.
    expect(names).to_have_count(3)
    page.click("#sort-add")
    expect(names).to_have_count(4)


def test_a_machine_finds_the_devices_on_its_network(site, lab):
    from tests.test_dynamic_devices import FOUND

    lab.ready()
    lab.finds("nas.test", FOUND)
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    row = page.locator("#setup-machines .row")
    row.get_by_role("switch", name="Find devices").check()
    expect(row).to_contain_text("10 devices on its network")
    page.click("#setup-next")
    expect(page.locator(".app-chip", has_text="pfSense")).to_be_visible()
    # What people use waits under Hidden until more is asked for.
    page.locator("#bin-hidden-box summary").click()
    expect(page.locator("#bin-hidden .app-chip", has_text="Living Room")).to_be_visible()
    page.locator(".app-chip", has_text="pfSense").hover()
    expect(page.locator("#app-peek")).to_contain_text("Part of the network")
    page.click("#dynamic-setup [data-close]")
    settings(page)
    page.get_by_text("Everything found").click()
    page.keyboard.press("Escape")
    expect(page.locator(".dash-tile", has_text="Living Room")).to_be_visible()


def test_an_ai_model_is_chosen_and_its_key_never_shown(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    expect(page.locator("#dyn-ai")).to_be_hidden()
    page.get_by_text("Claude", exact=True).click()
    expect(page.locator("#dyn-ai")).to_be_visible()
    expect(page.locator("#dyn-ai-url-field")).to_be_hidden()
    expect(page.locator("#dyn-set-ai_model")).to_have_attribute("placeholder", "claude-opus-5-5")
    page.fill("#dyn-ai-key", "sk-ant-test")
    page.keyboard.press("Tab")
    expect(page.locator("#dyn-ai-key")).to_have_attribute("placeholder", "Kept. Type another to replace it")
    expect(page.locator("#dyn-ai-key")).to_have_value("")
    page.get_by_text("Ollama", exact=True).click()
    expect(page.locator("#dyn-ai-key-field")).to_be_hidden()
    expect(page.locator("#dyn-set-ai_url")).to_have_attribute("placeholder", "http://localhost:11434")
