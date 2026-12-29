"""The panels on the right are dragged wider by their left edge, all to one width,
and the page moves over for them and stays in use."""

from playwright.sync_api import expect

from .conftest import PHONE, tile


def drag_edge(page, panel, by):
    edge = page.locator(f"{panel} .side-grip").bounding_box()
    page.mouse.move(edge["x"] + 4, 300)
    page.mouse.down()
    page.mouse.move(edge["x"] + 4 - by, 300, steps=6)
    page.mouse.up()


def width(page, panel):
    return page.locator(panel).bounding_box()["width"]


def test_a_service_and_every_other_panel_share_a_width_that_is_kept(site, lab):
    lab.connect()
    page = site.open("/?view=services")
    tile(page, "Films").click()
    expect(page.locator("#inspector")).to_be_in_viewport()
    drag_edge(page, "#inspector", 100)
    wider = width(page, "#inspector")
    assert abs(wider - 472) < 2
    # The page moved over, and another service in it is a click away.
    main = page.locator("#main").bounding_box()
    assert abs(main["x"] + main["width"] - page.locator("#inspector").bounding_box()["x"]) < 1
    assert main["width"] >= 359
    page.click("#found-open")
    expect(page.locator("#found-panel")).to_be_visible()
    assert abs(width(page, "#found-panel") - wider) < 1
    page.click("#tank-open")
    expect(page.locator("#tank")).to_be_visible()
    assert abs(width(page, "#tank") - wider) < 1
    page.goto(page.url.split("?")[0] + "?view=dashboard")
    page.click("#customize")
    expect(page.locator("#styler")).to_be_in_viewport()
    assert abs(width(page, "#styler") - wider) < 1
    page.locator("#styler .side-grip").dblclick()
    assert abs(width(page, "#styler") - 372) < 1


def test_the_edge_answers_to_the_keyboard_and_a_smaller_window(page):
    tile(page, "Plex").click()
    grip = page.locator("#inspector .side-grip")
    expect(page.locator("#inspector")).to_be_in_viewport()
    grip.focus()
    page.keyboard.press("ArrowRight")
    assert abs(width(page, "#inspector") - 372) < 1  # as narrow as it goes
    page.keyboard.press("ArrowLeft")
    assert abs(width(page, "#inspector") - 396) < 1
    expect(grip).to_have_attribute("aria-valuenow", "396")
    page.set_viewport_size(PHONE)
    expect(grip).to_be_hidden()
