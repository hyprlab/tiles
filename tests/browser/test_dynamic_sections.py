"""The setup's sections: laid out, changed, and what each holds."""

from playwright.sync_api import expect

from .lab import NAS, dynamic, running, settings
from .test_dashboard import shown


def test_sections_are_laid_out_and_changed(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    expect(page.locator("#dyn-set-summary")).to_have_text("1 machine asked every minute.")
    page.click("#dyn-set-open")
    page.click("#setup-next")
    page.click("#setup-ways [data-preset=machine]")
    names = page.locator(".setup-section-top .input")
    expect(names).to_have_count(2)
    assert [names.nth(i).input_value() for i in range(2)] == ["nas", "Other"]
    page.get_by_role("button", name="Undo").click()
    expect(names).to_have_count(4)
    page.click("#setup-ways [data-preset=homepage]")
    expect(names).to_have_count(3)
    assert [names.nth(i).input_value() for i in range(3)] == ["Media", "Network", "Other"]
    page.get_by_role("button", name="Undo").click()
    expect(names).to_have_count(4)

    page.click("#setup-add-section")
    expect(names).to_have_count(5)
    page.keyboard.type("Workshop")
    added = page.locator(".setup-section", has=page.locator(".setup-rules:visible"))
    added.get_by_role("textbox", name="Words in a name").fill("garage")
    expect(added.locator(".setup-count")).to_have_text("1 app")
    expect(added.locator(".setup-summary")).to_have_text("Words: garage")
    expect(added.get_by_role("group", name="In this section")).to_contain_text("Garage")
    added.get_by_role("group", name="Kinds of app").get_by_label("Downloads").check()
    expect(added.locator(".setup-count")).to_have_text("1 app")
    added.get_by_role("button", name="Move up").click()
    added.get_by_role("button", name="Move up").click()
    expect(added.locator(".setup-count")).to_have_text("2 apps")
    page.locator(
        ".setup-section", has=page.locator('input[aria-label="Section name"] >> nth=0')
    ).first.wait_for()
    page.click("#dynamic-setup [data-close]")
    assert shown(page) == [["Media", ["Films"]], ["Workshop", ["Garage", "Sonarr"]], ["Network", ["Router"]]]


def test_what_a_section_holds_is_ticked_and_can_be_changed_there(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    media = page.locator(".setup-section").first
    media.get_by_role("button", name="What it holds").click()
    inside = media.get_by_role("group", name="In this section")
    others = media.get_by_role("group", name="Other apps")
    kind = media.get_by_role("group", name="Kinds of app").get_by_label("Media", exact=True)
    expect(kind).to_be_checked()
    expect(media.locator(".setup-count")).to_have_text("1 app")
    expect(inside.locator("input:checked")).to_have_count(1)
    expect(inside).to_contain_text("Films")
    expect(others.locator(".check", has_text="Garage")).to_contain_text("Other")
    # Ticking an app puts it here; unticking takes it out, whatever brought it in.
    others.get_by_role("searchbox").fill("gar")
    expect(others.locator(".check:visible")).to_have_count(1)
    others.locator(".check", has_text="Garage").locator("input").check()
    expect(media.locator(".setup-count")).to_have_text("2 apps")
    expect(inside.locator("input:checked")).to_have_count(2)
    inside.locator(".check", has_text="Films").locator("input").uncheck()
    expect(media.locator(".setup-count")).to_have_text("1 app")
    expect(inside.locator(".check")).to_have_count(1)
    expect(others.locator(".check", has_text="Films")).to_contain_text("Other")
    expect(kind).to_be_checked()
    page.click("#dynamic-setup [data-close]")
    assert shown(page)[0] == ["Media", ["Garage"]]


def test_other_shows_what_it_holds_and_where_each_came_from(site, lab):
    lab.ready()
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    other = page.locator(".setup-section").last
    other.get_by_role("button", name="What it holds").click()
    garage = other.get_by_role("group", name="In this section").locator(".check", has_text="Garage")
    # It fits nowhere else, so it can only leave by being ticked somewhere else.
    expect(garage.locator("input")).to_be_disabled()
    expect(other).to_contain_text("every app that fits no other section")
    films = other.get_by_role("group", name="Other apps").locator(".check", has_text="Films")
    expect(films.locator(".chip")).to_have_text("services.yaml")
    expect(garage.locator(".chip")).to_have_count(0)
    films.locator("input").check()
    films = other.get_by_role("group", name="In this section").locator(".check", has_text="Films")
    expect(films.locator("input")).to_be_enabled()
    films.locator("input").uncheck()
    expect(other.get_by_role("group", name="In this section").locator(".check")).to_have_count(1)
    page.click("#setup-next")
    expect(page.locator(".setup-app", has_text="Films").locator(".chip")).to_have_text("services.yaml")
    expect(page.locator(".setup-app", has_text="Films")).to_contain_text("nas, plex, under Media")


def test_homepage_sections_can_take_apps_by_type_too(site, lab):
    lab.has("nas.test", [*NAS, running("radarr", "lscr.io/linuxserver/radarr", 7878)])
    lab.ready("homepage")
    page = dynamic(site)
    settings(page)
    page.click("#dyn-set-open")
    page.click("#setup-next")
    names = page.locator(".setup-section-top .input")
    assert [names.nth(i).input_value() for i in range(3)] == ["Media", "Network", "Other"]
    expect(page.locator("#setup-types-hint")).to_contain_text("1 app in Other has a type")
    page.click("#setup-add-types")
    expect(page.get_by_role("status")).to_contain_text("Added 1 section by type")
    expect(page.locator("#setup-add-types")).to_be_hidden()
    assert [names.nth(i).input_value() for i in range(4)] == ["Media", "Network", "Downloads", "Other"]
    page.get_by_role("button", name="Undo").click()
    expect(names).to_have_count(3)
