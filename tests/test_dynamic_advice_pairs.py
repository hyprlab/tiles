"""Asking a language model which entry a found device is, when the rules can't tell."""

import types

from dynamic import advice, advice_pairs

ENTRIES = [
    {"key": "s:services:Saginaw", "source": "services", "name": "Saginaw", "href": "", "group": "Servers"},
    {"key": "s:services:Seccam", "source": "services", "name": "Seccam", "href": "", "group": "Servers"},
    {"key": "s:services:Router", "source": "services", "name": "Router", "href": "http://10.0.0.1"},
    {"key": "s:services:Plex", "source": "services", "name": "Plex", "href": "https://plex.example.com"},
    {
        "key": "s:bookmarks:Docs",
        "source": "bookmarks",
        "name": "Docs",
        "href": "https://docs.x.io",
        "typed": "address",
    },
    {
        "key": "s:services:pfSense",
        "source": "services",
        "name": "pfSense",
        "href": "",
        "level": "infrastructure",
    },
]


def found(name, ip):
    return {"key": f"d:{ip}", "source": "device", "name": name, "ip": ip, "description": "", "href": ""}


DEVICES = [
    found("Amcrest camera", "10.0.0.40"),
    found("Device at 10.0.0.41", "10.0.0.41"),
    found("Pve", "10.0.0.2"),
]


def test_only_devices_with_a_name_are_asked_about_and_only_entries_they_could_be():
    devices, entries, listed = advice_pairs.wanted([*ENTRIES, *DEVICES], {})
    assert [each["name"] for each in devices] == ["Amcrest camera", "Pve"]
    # Not one at an address in numbers, on the internet, or already a device.
    assert [each["name"] for each in entries] == ["Saginaw", "Seccam", "Plex"]
    asked = {"d:10.0.0.40": {"entry": "", "sig": advice_pairs.signature(DEVICES[0], listed)}}
    assert [each["name"] for each in advice_pairs.wanted([*ENTRIES, *DEVICES], asked)[0]] == ["Pve"]
    # A new entry is something either could be: both are asked again.
    more = [*ENTRIES, {**ENTRIES[0], "key": "s:services:NVR", "name": "NVR"}, *DEVICES]
    assert len(advice_pairs.wanted(more, asked)[0]) == 2
    assert advice_pairs.wanted([*DEVICES], {}) == ([], [], "")


def test_the_pairs_answered_are_read_each_entry_once(monkeypatch):
    sent = {}
    answer = '{"answers": [{"n": 0, "entry": 1}, {"n": 1, "entry": 1}, {"n": 9, "entry": 0}, {"n": 1, "entry": 77}]}'

    def post(url, json, headers, timeout):
        sent.update(json)
        return types.SimpleNamespace(ok=True, json=lambda: {"message": {"content": answer}})

    monkeypatch.setattr(advice.requests, "post", post)
    devices, entries, listed = advice_pairs.wanted([*ENTRIES, *DEVICES], {})
    said = advice_pairs.ask({"ai_provider": "ollama"}, "", devices, entries, listed)
    assert said == {
        "d:10.0.0.40": {"entry": "s:services:Seccam", "sig": advice_pairs.signature(devices[0], listed)},
        "d:10.0.0.2": {"entry": "", "sig": advice_pairs.signature(devices[1], listed)},
    }
    text = sent["messages"][0]["content"]
    assert "0. Amcrest camera | 10.0.0.40" in text and "E1. Seccam | Servers" in text
    assert advice_pairs.ask({"ai_provider": "off"}, "", devices, entries, listed) == {}
