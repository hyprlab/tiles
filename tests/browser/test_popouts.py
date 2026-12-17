"""Every popout has a triangle to what it belongs to: a menu to its button, or to
the pointer, and a card to its chip."""

from playwright.sync_api import expect

from .conftest import tile
from .lab import found

TIP = """el => { const s = getComputedStyle(el, '::before'), box = el.getBoundingClientRect();
  return { side: el.dataset.arrow, content: s.content, at: parseFloat(el.style.getPropertyValue('--arrow-at')),
           left: box.left, top: box.top, right: box.right, overflow: getComputedStyle(el).overflow }; }"""


def middle(box):
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def test_a_menu_points_at_its_button_or_the_pointer(page):
    more = page.locator(".group-head .iconbtn[aria-haspopup=menu]").first
    more.hover()
    button = more.bounding_box()
    more.click()
    tip = page.locator(".menu").evaluate(TIP)
    assert tip["side"] == "below" and tip["content"] == '""'
    assert abs(tip["left"] + tip["at"] - middle(button)[0]) < 1
    page.keyboard.press("Escape")
    expect(page.locator(".menu")).to_have_count(0)
    films = tile(page, "Plex").bounding_box()
    page.mouse.click(films["x"] + 60, films["y"] + 10, button="right")
    tip = page.locator(".menu").evaluate(TIP)
    assert tip["side"] in ("below", "above") and abs(tip["left"] + tip["at"] - (films["x"] + 60)) < 15


def test_a_card_points_at_its_chip(site, lab):
    lab.connect()
    page = found(site)
    garage = page.locator("#bin-found .app-chip", has_text="Garage")
    garage.hover()
    peek = page.locator("#app-peek")
    expect(peek).to_be_visible()
    tip = peek.evaluate(TIP)
    assert tip["side"] == "left" and tip["overflow"] == "visible"
    assert abs(tip["top"] + tip["at"] - middle(garage.bounding_box())[1]) < 1


def test_a_segmented_control_is_rounded_one_pixel_more_than_its_choices(page):
    page.click("[data-settings]")
    page.click("#settings-tab-appearance")
    radii = page.evaluate(
        """() => [...document.querySelectorAll('.seg')].filter((seg) => seg.offsetParent).map((seg) => {
             const inner = seg.querySelector('button, span');
             const r = (el) => parseFloat(getComputedStyle(el).borderTopLeftRadius);
             return [r(seg), r(inner)];
           })"""
    )
    assert radii and all(outer == inner + 1 for outer, inner in radii)


def test_the_default_view_is_named_plainly(page):
    page.click("[data-settings]")
    page.click("#settings-tab-appearance")
    field = page.locator("#settings-appearance label.field", has=page.locator("#opens-on"))
    expect(field.locator(".label")).to_have_text("Default view after login")
    expect(field.locator(".hint")).to_have_count(0)
    expect(page.locator("#settings-appearance h4", has_text="layout")).to_have_text("Edit mode layout")
    expect(page.locator("#settings-appearance .setting").last.locator("p.text")).to_have_count(0)
