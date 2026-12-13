"""Which section each app goes in, in each view, and how each view starts."""

import pytest

from dynamic import layouts, sections

NAS = {"id": "m1", "name": "nas"}


def app(name, **more):
    return {"name": name, "category": "", "machine": "", **more}


def test_an_app_goes_in_the_first_section_that_takes_it_or_the_bin():
    found = sections.cleaned(
        [
            {"id": "a", "name": "Films", "takes": ["media"]},
            {"id": "b", "name": "Everything", "takes": ["media", "ai"]},
        ]
    )
    place = lambda view="type", said="", **more: sections.place(app("X", **more), view, found, said)  # noqa: E731
    assert place(category="media") == "a" and place(category="ai") == "b"
    assert place() == sections.BIN and place(category="games") == sections.BIN
    # Where it was put wins, and a section its label names comes before its type.
    assert place(category="media", said="b") == "b" and place(category="media", said="bin") == "bin"
    assert place(category="media", said="gone") == "a"
    assert place(category="ai", hint="films") == "a"


def test_the_machine_view_goes_by_machine_and_takes_none_for_no_machine():
    found = [sections.section("nas", ["m1"], "n"), sections.section("Elsewhere", [sections.ELSEWHERE], "e")]
    assert sections.place(app("X", machine="m1"), "machine", found) == "n"
    assert sections.place(app("X"), "machine", found) == "e"
    assert sections.place(app("X", machine="m2"), "machine", found) == sections.BIN


def test_each_view_starts_from_what_is_found():
    found = [app("Plex", category="media"), app("Router", category="network"), app("Notes")]
    assert [(each["id"], each["name"], each["takes"]) for each in layouts.defaults("type", found, [NAS])] == [
        ("type-media", "Media", ["media"]),
        ("type-network", "Network", ["network"]),
    ]
    assert [each["name"] for each in layouts.defaults("machine", found, [NAS])] == ["nas", "Elsewhere"]


def test_sections_are_added_for_types_and_machines():
    kept = [sections.section("Films", ["media"]), sections.section("Network", [])]
    found = layouts.with_types(kept, {"network", "ai"})
    assert [(each["name"], each["takes"]) for each in found] == [
        ("Films", ["media"]),
        ("Network", ["network"]),
        ("AI", ["ai"]),
    ]
    assert kept[1]["takes"] == []
    machines = layouts.defaults("machine", [], [NAS])
    added = layouts.with_machine(machines, {"id": "m2", "name": "pi"})
    assert [each["name"] for each in added] == ["nas", "pi", "Elsewhere"]
    assert layouts.with_machine(added, {"id": "m2", "name": "pi"}) == added


def test_sections_are_checked_before_they_are_kept():
    for bad in (
        "x",
        [{"name": ""}],
        [{"id": "a", "name": "A"}, {"id": "a", "name": "B"}],
        [{"id": "bin", "name": "B"}],
    ):
        with pytest.raises(ValueError):
            sections.cleaned(bad)
    assert sections.cleaned([{"name": "A", "takes": ["x", 3, ""]}])[0]["takes"] == ["x", "3"]
