"""The setup's sections: automatic ones laid out and changed by their rules, and
manual ones filled by hand or from Homepage's groups."""

from playwright.sync_api import expect

from .lab import NAS, dynamic, settings
from .test_dashboard import shown


def sections_step(site):
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    return page


def carry(page, card, onto):
    """Pick a card up by its header and let go over the top of another. Lifted, it
    folds to its header, so where it goes is found once it is in the air."""
    a = card.locator(".setup-section-top").bounding_box()
    page.mouse.move(a["x"] + 12, a["y"] + a["height"] / 2)
    page.mouse.down()
    page.mouse.move(a["x"] + 16, a["y"] + a["height"] / 2 + 8, steps=4)
    b = onto.bounding_box()
    page.mouse.move(b["x"] + 40, b["y"] + b["height"] * 0.3, steps=16)
    page.wait_for_timeout(250)
    page.mouse.up()
    page.wait_for_timeout(60)


def names_in(page):
    names = page.locator(".setup-step:visible .setup-section-top .input")
    return [names.nth(i).input_value() for i in range(names.count())]


def test_automatic_sections_are_laid_out_and_changed(site, lab):
    lab.ready()
    page = sections_step(site)
    expect(page.locator(".setup-step:visible h3")).to_have_text("Smart sections")
    names = page.locator(".setup-step:visible .setup-section-top .input")
    expect(names).to_have_count(4)
    # Named for their type at first, and renamed like any other.
    assert names_in(page) == ["Media", "Downloads", "Network", "Unassigned"]
    expect(names.first).not_to_have_attribute("readonly", "")
    names.first.fill("Films and TV")
    expect(page.locator("#setup-auto .setup-rules:visible")).to_have_count(0)
    page.click("#setup-ways [data-preset=machine]")
    expect(names).to_have_count(2)
    assert names_in(page) == ["nas", "Unassigned"]
    page.get_by_role("button", name="Undo").click()
    expect(names).to_have_count(4)
    assert names_in(page)[0] == "Films and TV"

    page.click("#setup-add-section")
    expect(names).to_have_count(5)
    page.keyboard.type("Workshop")
    added = page.locator(".setup-section:not([data-id=other])", has=page.locator(".setup-rules:visible"))
    added.get_by_role("textbox", name="Words in a name").fill("garage")
    expect(added.locator(".setup-count")).to_have_text("1 app")
    expect(added.get_by_role("group", name="In this section now")).to_contain_text("Garage")
    added.get_by_role("group", name="Types included").get_by_label("Downloads").check()
    # Dragged by its header onto the second card, it takes that one's place.
    carry(page, added, page.locator("#setup-auto .setup-section").nth(1))
    assert names_in(page) == ["Films and TV", "Workshop", "Downloads", "Network", "Unassigned"]
    expect(added.locator(".setup-count")).to_have_text("2 apps")
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [
        ["Films and TV", ["Films"]],
        ["Workshop", ["Garage", "Sonarr"]],
        ["Network", ["Router"]],
    ]


def test_an_automatic_section_shows_what_its_rules_bring_in(site, lab):
    lab.ready()
    page = sections_step(site)
    media = page.locator("#setup-auto .setup-section").first
    expect(media.locator(".setup-rules")).to_be_hidden()
    # A click anywhere on the card but its name opens it; the chevron is at its right.
    media.locator(".setup-count").click()
    expect(media.locator(".setup-chevron")).to_have_attribute("aria-expanded", "true")
    top, chevron = (
        media.locator(".setup-section-top").bounding_box(),
        media.locator(".setup-chevron").bounding_box(),
    )
    assert chevron["x"] + chevron["width"] >= top["x"] + top["width"] - 1
    inside = media.get_by_role("group", name="In this section now")
    expect(inside.locator(".setup-member")).to_have_count(1)
    expect(inside).to_contain_text("Films")
    expect(inside.locator(".chip")).to_have_text("services.yaml")
    expect(inside.locator("input")).to_have_count(0)
    media.get_by_role("group", name="Types included").get_by_label("Media", exact=True).uncheck()
    expect(media.locator(".setup-count")).to_have_text("0 apps")
    expect(inside).to_contain_text("Nothing yet")
    media.locator(".setup-section-top").click(position={"x": 300, "y": 10})
    expect(media.locator(".setup-rules")).to_be_hidden()
    media.locator(".setup-section-top .input").click()
    expect(media.locator(".setup-rules")).to_be_hidden()
    # Unassigned is always open, with what still needs a section, and keeps its name.
    unassigned = page.locator("#setup-unassigned .setup-section")
    expect(unassigned.locator(".setup-chevron")).to_be_hidden()
    expect(unassigned.locator(".setup-grip .i")).to_have_count(0)
    expect(unassigned.locator(".setup-section-top .input")).to_have_attribute("readonly", "")
    expect(unassigned.get_by_role("group", name="Unassigned apps").locator(".setup-member")).to_contain_text(
        ["Films"]
    )
    expect(unassigned.locator("legend")).to_have_count(0)
    expect(unassigned.get_by_role("group", name="Types included")).to_have_count(0)


def test_homepage_is_imported_into_manual_sections(site, lab):
    lab.ready()
    page = sections_step(site)
    page.click("#setup-next")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Manual sections")
    expect(page.locator("#setup-manual-none")).to_be_visible()
    page.click("#setup-import")
    expect(page.get_by_role("status")).to_contain_text("Moved 3 entries from Homepage into manual sections")
    assert names_in(page) == ["Media", "Network"]
    page.get_by_role("button", name="Undo").click()
    expect(page.locator("#setup-manual-none")).to_be_visible()

    page.click("#setup-import")
    media = page.locator("#setup-manual .setup-section").first
    expect(media.locator(".setup-count")).to_have_text("2 apps")
    media.get_by_role("button", name="Show what it holds").click()
    sonarr = media.get_by_role("group", name="In this section").locator(".check", has_text="Sonarr")
    expect(sonarr).to_contain_text("otherwise in Downloads")
    # One by one, back to the automatic sections.
    sonarr.locator("input").uncheck()
    expect(media.locator(".setup-count")).to_have_text("1 app")
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [
        ["Media", ["Films"]],
        ["Network", ["Router"]],
        ["Downloads", ["Sonarr"]],
        ["Unassigned", ["Garage"]],
    ]


def test_a_manual_section_is_filled_by_hand(site, lab):
    lab.ready()
    page = sections_step(site)
    page.click("#setup-next")
    expect(page.locator(".setup-step:visible h3")).to_have_text("Manual sections")
    page.click("#setup-add-manual")
    page.keyboard.type("Favorites")
    mine = page.locator("#setup-manual .setup-section").first
    add = mine.get_by_role("group", name="Add apps")
    # The apps to add scroll with the rest of the setup, not in a box of their own.
    expect(add.locator(".setup-others")).to_have_css("overflow-y", "visible")
    add.get_by_role("searchbox").fill("gar")
    expect(add.locator(".check:visible")).to_have_count(1)
    add.locator(".check", has_text="Garage").locator("input").check()
    expect(mine.get_by_role("group", name="In this section")).to_contain_text("otherwise in Unassigned")
    expect(mine.locator(".setup-section-top .input")).to_have_value("Favorites")
    # Closed straight after typing, the name is kept all the same.
    page.click("#dynamic-setup [data-close]")
    expect(page.locator(".dash-name").first).to_have_text("Favorites")
    assert shown(page)[0] == ["Favorites", ["Garage"]]


def test_whats_left_in_other_can_have_sections_by_type(site, lab):
    lab.ready()
    page = sections_step(site)
    downloads = page.locator("#setup-auto .setup-section").nth(1)
    expect(downloads.locator(".setup-section-top .input")).to_have_value("Downloads")
    downloads.get_by_role("button", name="Remove this section").click()
    expect(page.locator("#setup-types-hint")).to_contain_text("1 app in Unassigned has a type")
    page.click("#setup-add-types")
    expect(page.get_by_role("status")).to_contain_text("Added 1 section by type")
    expect(page.locator("#setup-add-types")).to_be_hidden()
    assert names_in(page) == ["Media", "Network", "Downloads", "Unassigned"]


def test_only_stacks_of_two_apps_or_more_can_be_ticked(site, lab):
    stack = lambda found, name: {**found, "labels": {"com.docker.compose.project": name}}  # noqa: E731
    plex, sonarr, garage, db = NAS
    lab.has("nas.test", [stack(plex, "media"), stack(sonarr, "media"), stack(garage, "garage"), db])
    lab.ready()
    page = sections_step(site)
    media = page.locator("#setup-auto .setup-section").first
    media.get_by_role("button", name="Show what it holds").click()
    stacks = media.get_by_role("group", name="Docker Compose stacks")
    expect(stacks.locator("label")).to_have_text(["media"])
    expect(media.get_by_role("group", name="Groups in your files")).to_have_count(0)
