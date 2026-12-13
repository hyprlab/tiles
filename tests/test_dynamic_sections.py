"""Which section each app goes in, and the ways there are to start."""

import pytest

from dynamic import sections

NAS = {"id": "m1", "name": "nas", "address": "10.0.0.5"}


def shown(name, **more):
    return {"name": name, "category": "", "machine": "", "hidden": False, **more}


def test_an_app_goes_in_the_first_section_that_fits():
    found = sections.cleaned(
        [
            {"id": "a", "name": "Films", "match": {"categories": ["media"], "words": ["tube"]}},
            {"id": "b", "name": "NAS", "match": {"machines": ["m1"], "groups": ["media"], "stacks": ["arr"]}},
        ]
    )
    assert [each["id"] for each in found] == ["a", "b", "other"]
    place = lambda **app: sections.place(shown("X", **app), found, app.pop("pinned", ""))  # noqa: E731
    assert place(category="media", machine="m1") == "a"
    assert (
        place(machine="m1") == "b" and place(stack="arr") == "b" and place(static={"group": "Media"}) == "b"
    )
    assert sections.place(shown("MeTube"), found) == "a" and place() == "other"
    assert place(category="media", hint="nas") == "b"
    assert sections.place(shown("X", category="media"), found, "b") == "b"
    assert sections.place(shown("X", category="media"), found, "gone") == "a"


def test_a_group_from_the_files_is_the_surest_rule():
    found = sections.cleaned(
        [
            {"id": "net", "name": "Network", "match": {"categories": ["network"]}},
            {"id": "infra", "name": "Infrastructure", "match": {"groups": ["Infrastructure"]}},
        ]
    )
    router = shown("ASUS WiFi AP", category="network", static={"group": "Infrastructure"})
    assert sections.place(router, found) == "infra"
    assert sections.place(shown("pfSense", category="network"), found) == "net"


def test_automatic_sections_are_added_for_what_is_in_other():
    kept = sections.cleaned(
        [
            {"id": "ai", "name": "AI", "match": {"groups": ["AI"]}},
            {"id": "work", "name": "Work", "match": {"groups": ["Work"]}},
        ]
    )
    apps_now = [
        shown("Ollama", category="ai", section="other"),
        shown("Plex", category="media", section="other"),
        shown("Jellyfin", category="media", section="other"),
        shown("Notes", category="", section="other"),
        shown("Redis", category="infrastructure", section="other", hidden=True),
        shown("Comfy", category="ai", section="ai", static={"group": "AI"}),
    ]
    found = sections.by_type(kept, apps_now)
    assert [(each["name"], each["match"]["categories"], each["match"]["groups"]) for each in found] == [
        ("AI", ["ai"], ["AI"]),
        ("Work", [], ["Work"]),
        ("Media", ["media"], []),
        ("Other", [], []),
    ]
    assert kept[0]["match"]["categories"] == []


def test_sections_are_checked_before_they_are_kept():
    for bad in ("x", [{"name": ""}], [{"id": "a", "name": "A"}, {"id": "a", "name": "B"}]):
        with pytest.raises(ValueError):
            sections.cleaned(bad)


def test_there_are_three_ways_to_start():
    found = [
        shown("Plex", category="media", machine="m1"),
        shown("Notes", category="", static={"group": "Work"}),
        shown("Films", category="", static={"group": "Media"}),
        shown("Printer", category="home", machine="m1", static={"group": "Home"}),
        shown("GitHub", category="web", static={"group": "Dev"}),
        shown("Redis", category="infrastructure", machine="m1", hidden=True),
    ]
    ways = sections.presets(found, [NAS])
    names = {way: [each["name"] for each in listed] for way, listed in ways.items()}
    # By machine, what is on none of them goes in the last section, not its group.
    assert names == {
        "purpose": ["Media", "Smart home", "On the web", "Work", "Other"],
        "machine": ["nas", "Other"],
        "homepage": ["Work", "Media", "Home", "Dev", "Other"],
    }
    assert ways["purpose"][0]["match"]["categories"] == ["media"] and ways["purpose"][0]["match"][
        "groups"
    ] == ["Media"]
