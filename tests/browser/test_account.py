"""The account: reached from the name in the sidebar, its profile, and its
password."""

import re

import pytest
import requests
from playwright.sync_api import expect

from .conftest import ACCOUNT, PHONE, SERVICES, answer_icons, start_server


@pytest.fixture
def restored(server):
    """The shared account, put back as setup made it."""
    yield
    assert server["http"].post(server["url"] + "/api/account", json={"username": ACCOUNT["username"]}).ok


def test_the_name_in_the_sidebar_opens_the_account(page):
    who = page.locator(".user")
    expect(page.locator("#account-sub")).to_have_text("@ada")
    still = who.evaluate("el => getComputedStyle(el).backgroundColor")
    who.hover()
    expect(who).not_to_have_css("background-color", still)
    who.click()
    expect(page.locator("#settings-modal")).to_be_visible()
    expect(page.locator("#settings-section-title")).to_have_text("Account")
    expect(page.locator("#settings-tab-account")).to_have_attribute("aria-selected", "true")
    expect(page.locator("#account-form [name=username]")).to_have_value("ada")


def test_on_a_phone_the_name_opens_the_account_pane(site):
    page = site.open(viewport=PHONE)
    page.click(".topbar-menu")
    page.click(".user")
    expect(page.locator("#settings-account")).to_be_visible()


def test_saving_the_profile(site, page, restored):
    page.click(".user")
    form = page.locator("#account-form")
    save = form.get_by_role("button", name="Save")
    expect(save).to_be_disabled()
    form.locator("[name=name]").fill("Ada Lovelace")
    form.locator("[name=email]").fill("not an address")
    save.click()
    expect(form.locator(".error")).to_have_text("That doesn't look like an email address.")
    form.locator("[name=email]").fill("ada@example.com")
    expect(form.locator(".error")).to_have_text("")
    save.click()
    expect(page.locator("#account-name")).to_have_text("Ada Lovelace")
    expect(page.locator("#account-sub")).to_have_text("ada@example.com")
    expect(page.locator("#account-avatar")).to_have_text("A")
    expect(save).to_be_disabled()
    page.reload()
    expect(page.locator("#account-name")).to_have_text("Ada Lovelace")


def test_changing_the_password(browser, tmp_path):
    """On a server of its own: a new password ends the suite's shared session."""
    config = tmp_path / "config"
    config.mkdir()
    (config / "services.yaml").write_text(SERVICES)
    process, url = start_server(config)
    http = requests.Session()
    token = re.search(r'name="csrf" content="([^"]+)"', http.get(url + "/setup").text).group(1)
    assert http.post(url + "/setup", json=ACCOUNT, headers={"X-CSRF": token}).ok
    context = browser.new_context()
    try:
        answer_icons(context)
        context.add_cookies([{"name": "session", "value": http.cookies.get("session"), "url": url}])
        page = context.new_page()
        page.goto(url)
        page.wait_for_selector(".tile")
        page.click(".user")
        form = page.locator("#password-form")
        change = form.get_by_role("button", name="Change password")
        form.locator("[name=current]").fill("wrong one")
        form.locator("[name=new]").fill("password2")
        expect(change).to_be_disabled()
        form.locator("[name=confirm]").fill("password2")
        change.click()
        expect(form.locator(".error")).to_have_text("Your current password is wrong.")
        form.locator("[name=current]").fill(ACCOUNT["password"])
        change.click()
        expect(page.locator(".toast")).to_have_text("Password changed.")
        expect(form.locator("[name=current]")).to_have_value("")
        # This browser carries on; the session the account was made in has ended.
        page.reload()
        expect(page.locator("#account-name")).to_have_text("ada")
        assert http.get(url + "/", allow_redirects=False).status_code == 302
    finally:
        context.close()
        process.terminate()
        process.wait(timeout=10)
