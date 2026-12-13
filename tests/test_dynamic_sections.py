"""Which section each app goes in, and the ways there are to start."""

import pytest

from dynamic import layouts, sections

NAS = {"id": "m1", "name": "nas", "address": "10.0.0.5"}


def shown(name, **more):
    return {"name": name, "category": "", "machine": "", "hidden": False, **more}


def test_an_app_goes_in_the_first_section_that_fits():
    found = sections.cleaned(
        [
            {"id": "a", "name": "Films", "match": {"categories": ["media"], "words": ["tube"]}},
            {"id": "b", "name": "NAS", "match": {"machines": ["m1"], "stacks": ["arr"]}},
        ]
    )
    assert [each["id"] for each in found] == ["a", "b", "other"]
    place = lambda **app: sections.place(shown("X", **app), found, app.pop("pinned", ""))  # noqa: E731
    assert place(category="media", machine="m1") == "a"
    assert place(machine="m1") == "b" and place(stack="arr") == "b"
    # A group in services.yaml is no rule: Import from Homepage makes manual sections of them.
    assert place(static={"group": "Media"}) == "other"
    assert sections.place(shown("MeTube"), found) == "a" and place() == "other"
    assert place(category="media", hint="nas") == "b"
    # Only a manual section can be put in by hand: an automatic one takes what fits.
    assert sections.place(shown("X", category="media"), found, "b") == "a"
    assert sections.place(shown("X", category="media"), found, "gone") == "a"


def test_a_manual_section_holds_what_is_put_in_it_and_comes_first():
    found = sections.cleaned(
        [
            {"id": "a", "name": "Films", "match": {"categories": ["media"]}},
            {"id": "m", "name": "Mine", "manual": True, "match": {"categories": ["media"]}},
            {"id": "other", "name": "Unassigned", "manual": True},
        ]
    )
    assert [(each["id"], each["manual"]) for each in found] == [("m", True), ("a", False), ("other", False)]
    assert found[0]["match"]["categories"] == []
    assert sections.place(shown("Plex", category="media"), found) == "a"
    assert sections.place(shown("Plex", category="media"), found, "m") == "m"


def test_automatic_sections_are_added_for_what_is_in_other():
    kept = sections.cleaned(
        [
            {"id": "ai", "name": "AI", "match": {"words": ["comfy"]}},
            {"id": "work", "name": "Work", "match": {"words": ["notes"]}},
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
    found = layouts.by_type(kept, apps_now)
    assert [(each["name"], each["match"]["categories"]) for each in found] == [
        ("AI", ["ai"]),
        ("Work", []),
        ("Media", ["media"]),
        ("Unassigned", []),
    ]
    assert kept[0]["match"]["categories"] == []


def test_homepages_groups_become_manual_sections():
    kept = sections.cleaned([{"id": "media", "name": "Media", "match": {"categories": ["media"]}}])
    apps_now = [
        shown("Films", key="f", static={"group": "Media"}),
        shown("Router", key="r", static={"group": "Network"}),
        shown("Secret", key="s", static={"group": "Hidden"}, hidden=True),
        shown("Garage", key="g"),
    ]
    found, put = layouts.from_homepage(kept, apps_now)
    found = sections.cleaned(found)
    assert [(each["name"], each["manual"]) for each in found] == [
        ("Media", True),
        ("Network", True),
        ("Media", False),
        ("Unassigned", False),
    ]
    assert put == {"f": found[0]["id"], "r": found[1]["id"]}
    # Again, the same manual sections are used.
    again, _ = layouts.from_homepage(found, apps_now)
    assert len(again) == 4


def test_a_section_made_for_a_type_keeps_the_name_it_is_given():
    found = sections.cleaned(
        [
            {"id": "a", "name": "Films", "type": "media"},
            {"id": "b", "name": "Kept", "type": "nonsense"},
            {"id": "c", "name": "Mine", "type": "media", "manual": True},
        ]
    )
    assert [(each["name"], each["type"]) for each in found] == [
        ("Mine", ""),
        ("Films", "media"),
        ("Kept", ""),
        ("Unassigned", ""),
    ]
    first = layouts.presets([shown("Plex", category="media")], [])["purpose"][0]
    assert (first["name"], first["type"]) == ("Media", "media")


def test_sections_are_checked_before_they_are_kept():
    for bad in ("x", [{"name": ""}], [{"id": "a", "name": "A"}, {"id": "a", "name": "B"}]):
        with pytest.raises(ValueError):
            sections.cleaned(bad)


def test_there_are_two_ways_to_start():
    found = [
        shown("Plex", category="media", machine="m1"),
        shown("Notes", category="", static={"group": "Work"}),
        shown("Films", category="", static={"group": "Media"}),
        shown("Printer", category="home", machine="m1", static={"group": "Home"}),
        shown("GitHub", category="web", static={"group": "Dev"}),
        shown("Redis", category="infrastructure", machine="m1", hidden=True),
    ]
    ways = layouts.presets(found, [NAS])
    names = {way: [each["name"] for each in listed] for way, listed in ways.items()}
    # Either way, what fits none of them goes in the last section, not its group.
    assert names == {
        "purpose": ["Media", "Smart home", "On the web", "Unassigned"],
        "machine": ["nas", "Unassigned"],
    }
    assert ways["purpose"][0]["match"] == {"categories": ["media"], "machines": [], "stacks": [], "words": []}
    # What was put in a manual section makes no automatic section of its own.
    kept = sections.cleaned([{"id": "fav", "name": "Favorites", "manual": True}])
    found[0]["section"] = "fav"
    ways = layouts.presets(found, [NAS], kept)
    assert [each["name"] for each in ways["purpose"]] == ["Smart home", "On the web", "Unassigned"]


def test_the_last_section_is_called_unassigned_whatever_it_was_called():
    assert [each["name"] for each in sections.cleaned([{"id": "other", "name": "Other"}])] == ["Unassigned"]
