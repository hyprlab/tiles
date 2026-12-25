"""Settings > Punchdown: the link that connects it, and what it may do."""

import re

import requests
from playwright.sync_api import expect

from .lab import settings


def test_connecting_and_disconnecting(site):
    page = site.open("/?view=services")
    settings(page, "punchdown")
    page.click("#punchdown-make")
    link = page.locator("#punchdown-link")
    expect(link).to_have_text(re.compile(r"^http://[\d.]+:\d+/#tiles_[\w-]{40,}$"))
    expect(page.locator("#punchdown-row")).to_contain_text("Not connected yet")
    token = link.inner_text().partition("#")[2]
    found = requests.post(
        site.url + "/api/connect/v1/hello",
        json={"url": "http://punchdown.test:8114"},
        headers={"Authorization": f"Bearer {token}"},
        timeout=5,
    )
    assert found.json()["may_change"] is True
    # Opened again, it says who is connected, and the link is gone.
    page.click("#settings-tab-machines")
    page.click("#settings-tab-punchdown")
    row = page.locator("#punchdown-row")
    expect(row).to_contain_text("Connected")
    expect(row.get_by_role("link")).to_have_attribute("href", "http://punchdown.test:8114")
    expect(link).to_be_hidden()
    page.get_by_text("Let Punchdown change services here").click()
    page.click("#settings-tab-machines")
    page.click("#settings-tab-punchdown")
    expect(page.locator("#punchdown-may-change")).not_to_be_checked()
    page.locator("#punchdown-may-change").check()
    row.get_by_role("button", name="Disconnect").click()
    expect(row).to_be_hidden()
    expect(page.locator("#punchdown-make")).to_have_text("Make a connection link")
