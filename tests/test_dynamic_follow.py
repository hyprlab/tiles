"""An entry of services.yaml following what it is: only what it had from it changes."""

from dynamic import follow, inventory
from tests.test_dynamic_apps import MACHINES, app_of


def entry(href, icon="", ping=""):
    return {"key": "s:services:X", "name": "X", "group": "G", "href": href, "icon": icon, "ping": ping}


def now(href, icon="", ip=""):
    return {"href": href, "icon": icon, "ip": ip}


def test_a_container_on_another_port_is_followed_path_and_all():
    seen = now("http://10.0.0.5:8989")
    moved = now("http://10.0.0.5:8990")
    assert follow.changes(entry("http://10.0.0.5:8989/web"), seen, moved) == {
        "href": "http://10.0.0.5:8990/web"
    }
    # Behind a proxy, the entry's address is its own.
    assert follow.changes(entry("https://sonarr.example.com"), seen, moved) == {}
    assert follow.changes(entry("http://10.0.0.5:8989"), seen, seen) == {}


def test_an_icon_follows_only_when_it_was_the_one_it_had():
    seen, logo = now("http://a:1", "sonarr.svg"), now("http://a:1", "sonarr-dark.svg")
    assert follow.changes(entry("http://a:1", "sonarr.svg"), seen, logo) == {"icon": "sonarr-dark.svg"}
    assert follow.changes(entry("http://a:1", "mdi-tv"), seen, logo) == {}


def test_a_device_is_followed_by_its_address_in_numbers_only():
    seen = now("http://10.0.0.20", ip="10.0.0.20")
    assert follow.changes(
        entry("http://10.0.0.20:8080/ui"), seen, now("https://10.0.0.21", ip="10.0.0.21")
    ) == {"href": "http://10.0.0.21:8080/ui"}
    # Another of its pages answering first is no move.
    assert (
        follow.changes(entry("http://10.0.0.20"), seen, now("https://10.0.0.20:8443", ip="10.0.0.20")) == {}
    )


def test_an_entry_first_seen_at_a_port_nothing_answers_at_takes_the_containers():
    assert follow.changes(
        entry("http://10.0.0.5:7000/x"), None, now("http://10.0.0.5:7878"), "http://10.0.0.5:7878"
    ) == {"href": "http://10.0.0.5:7878/x"}
    assert follow.changes(entry("http://10.0.0.5:7000"), None, now("http://10.0.0.5:7878")) == {}


def test_what_was_put_in_an_entry_by_hand_is_that_entry_first():
    plex, other = app_of("plex", "plex", [(32400, 32400)]), app_of("films", "acme/films", [(9000, 9000)])
    listed = [
        {
            **entry("http://10.0.0.5:32400"),
            "key": "s:services:Films",
            "name": "Films",
            "slugs": ["films"],
            "container": "",
        }
    ]
    by_rules = inventory.pair(listed, [plex, other], [], {}, MACHINES)
    assert by_rules.rows[0]["found"]["key"] == "c:m1:plex" and [a["key"] for a in by_rules.unplaced] == [
        "c:m1:films"
    ]
    linked = inventory.pair(
        listed, [plex, other], [], {"c:m1:films": {"entry": "s:services:Films"}}, MACHINES
    )
    assert linked.rows[0]["how"] == "linked" and linked.rows[0]["found"]["key"] == "c:m1:films"
    refused = inventory.pair(listed, [plex], [], {"c:m1:plex": {"not": ["s:services:Films"]}}, MACHINES)
    assert refused.rows[0]["found"] is None and [a["key"] for a in refused.unplaced] == ["c:m1:plex"]


def test_a_devices_address_in_numbers_is_pinged_and_followed():
    seen, moved = now("", ip="10.0.0.20"), now("", ip="10.0.0.21")
    assert follow.changes(entry("", ping="10.0.0.20"), seen, moved) == {"ping": "10.0.0.21"}
    # An entry with no way to tell whether it answers is given one; one pinging elsewhere keeps it.
    assert follow.changes(entry(""), seen, seen) == {"ping": "10.0.0.20"}
    assert follow.changes(entry("", ping="nas.lan"), seen, moved) == {}
    assert follow.changes(entry("http://10.0.0.20"), seen, seen) == {}


NAS = {"10.0.0.5", "nas"}


def test_an_entry_matched_by_hand_differs_only_when_it_is_somewhere_else():
    def differs(href, ping="", page="http://10.0.0.5:8989"):
        return follow.differs(entry(href, ping=ping), page, "10.0.0.5", NAS, [8989, 9898])

    assert differs("http://10.0.0.9:8989/web") == {"href": "http://10.0.0.5:8989/web"}
    assert differs("http://10.0.0.5:8990") == {"href": "http://10.0.0.5:8989"}
    assert differs("https://sonarr.example.com/") == {"href": "http://10.0.0.5:8989/"}
    # Its machine by name, or another of its ports, is the same place.
    assert differs("http://NAS:8989", "nas") == differs("http://10.0.0.5:9898", "10.0.0.5") == {}
    assert differs("", "10.0.0.9") == {"ping": "10.0.0.5"}
    # Nothing to compare: no address, one only Homepage can read, or nowhere found.
    assert differs("") == differs("http://{{HOMEPAGE_VAR_NAS}}:1", "{{HOMEPAGE_VAR_NAS}}") == {}
    assert differs("http://10.0.0.9:8989", page="") == {}


def test_an_entry_matched_by_hand_to_a_device_keeps_its_port_and_path():
    def differs(href, ping=""):
        hosts = {"10.0.0.20", "printer.lan", "printer"}
        return follow.differs(entry(href, ping=ping), "https://10.0.0.20", "10.0.0.20", hosts)

    assert differs("http://10.0.0.7:8080/ui", "10.0.0.7") == {
        "href": "http://10.0.0.20:8080/ui",
        "ping": "10.0.0.20",
    }
    assert differs("http://Old.lan/ui") == {"href": "http://10.0.0.20/ui"}
    assert differs("http://printer.lan:631", "printer") == {}
