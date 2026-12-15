"""Customize's fields keep only what someone chose in the open panel: a browser
putting the page's fields back as they were, or a color nobody picked, changes
nothing."""

from playwright.sync_api import expect

PUT_BACK = """() => document.querySelectorAll('#styler [data-style]').forEach((el) =>
  el.dispatchEvent(new Event('input', { bubbles: true })))"""
SLATE = {"items": "cards", "color": "slate", "theme": "dark"}
COLORS = {"page", "text", "accent", "card", "group"}


def saved_style(server):
    """What Customize has kept, without the defaults."""
    return server["http"].get(server["url"] + "/api/dashboard").json()["chosen"]


def test_fields_put_back_while_the_panel_is_closed_change_nothing(site, server):
    assert server["http"].post(server["url"] + "/api/dashboard", json={"style": SLATE, "replace": True}).ok
    page = site.open("/?view=dashboard")
    expect(page.locator("#main")).to_have_attribute("data-tone", "dark")
    page.evaluate(PUT_BACK)
    page.wait_for_timeout(700)
    assert page.locator("#main").evaluate("m => getComputedStyle(m).backgroundColor") == "rgb(15, 23, 42)"
    assert saved_style(server) == SLATE


def test_an_unchosen_color_shows_the_one_in_use_and_is_not_kept(site, server):
    assert server["http"].post(server["url"] + "/api/dashboard", json={"style": SLATE, "replace": True}).ok
    page = site.open("/?view=dashboard")
    page.click("#customize")
    page_color = page.locator('#styler [data-style="page"]')
    # Read from the style, not a canvas a browser may answer with noise.
    expect(page_color).to_have_value("#0f172a")
    # The others only say again what is in use; no color was chosen.
    page.evaluate(PUT_BACK)
    page.wait_for_timeout(700)
    assert not COLORS & saved_style(server).keys()
    # Picked, it is kept.
    page_color.evaluate(
        "el => { el.value = '#123456'; el.dispatchEvent(new Event('input', { bubbles: true })); }"
    )
    page.click("#styler-close")
    expect(page.locator("#main")).to_have_css("background-color", "rgb(18, 52, 86)")
    page.wait_for_timeout(700)
    saved = saved_style(server)
    assert saved["page"] == "#123456" and not (COLORS - {"page"}) & saved.keys()
