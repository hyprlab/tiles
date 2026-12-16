"""The dashboard keeps up by itself, and catches up the moment it is looked at
again: what is up, and the file if it changed meanwhile."""

from playwright.sync_api import expect

SERVICES = """---
- Network:
    - Switch: {href: "http://10.0.0.2", ping: 10.0.0.2}
"""
UP = {"ping": {"10.0.0.2": {"up": True, "text": "2 ms"}}, "site": {}, "container": {}}
DOWN = {"ping": {"10.0.0.2": {"up": False, "text": "No answer"}}, "site": {}, "container": {}}


def watched(site):
    """The dashboard on a clock the test moves, and the status asks it makes."""
    site.write("services", SERVICES)
    page = site.open("/?view=dashboard")
    asked, answers = [], [UP]

    def answer(route):
        asked.append(route.request.url)
        route.fulfill(json=answers[-1])

    page.route("**/api/dashboard/status*", answer)
    page.clock.install()
    page.reload()
    expect(page.locator(".dash-tile", has_text="Switch").locator(".dash-chip")).to_have_text("2 ms")
    return page, asked, answers


def back(page, event="visibilitychange"):
    target = "document" if event == "visibilitychange" else "window"
    page.evaluate(f"{target}.dispatchEvent(new Event('{event}'))")


def test_back_in_view_it_asks_again_at_once(site):
    page, asked, answers = watched(site)
    answers.append(DOWN)
    site.write("services", SERVICES + "    - Printer: {href: 'http://printer.lan'}\n")
    page.clock.fast_forward(6000)
    before = len(asked)
    back(page)
    switch = page.locator(".dash-tile", has_text="Switch")
    expect(switch.locator(".dash-chip")).to_have_text("Down")
    expect(page.locator(".dash-tile", has_text="Printer")).to_be_visible()
    assert len(asked) == before + 1 and asked[-1].endswith("?within=5")
    # Focus coming back with it, or a moment later, doesn't ask twice.
    back(page, "focus")
    page.wait_for_timeout(300)
    assert len(asked) == before + 1


def test_back_from_another_window_it_asks_again(site):
    page, asked, answers = watched(site)
    answers.append(DOWN)
    page.clock.fast_forward(6000)
    back(page, "focus")
    expect(page.locator(".dash-tile", has_text="Switch").locator(".dash-chip")).to_have_text("Down")


def test_answers_are_shown_as_they_come(site):
    site.write("services", SERVICES + "    - Plex: {href: 'http://plex.lan', ping: plex.lan}\n")
    page = site.open("/?view=dashboard")
    lines = [
        '{"ping": {}, "site": {}, "container": {}}',
        '{"ping": {"10.0.0.2": {"up": true, "text": "4 ms"}}, "site": {}, "container": {}}',
        '{"ping": {"plex.lan": {"up": false, "text": "No answer"}}, "site": {}, "container": {}}',
    ]
    page.route("**/api/dashboard/status*", lambda route: route.fulfill(body="\n".join(lines) + "\n"))
    page.click("#dash-recheck")
    expect(page.locator(".dash-tile", has_text="Switch").locator(".dash-chip")).to_have_text("4 ms")
    # One answer doesn't take away another's.
    expect(page.locator(".dash-tile", has_text="Plex").locator(".dash-chip")).to_have_text("Down")
