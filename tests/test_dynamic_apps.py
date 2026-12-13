"""What a container is called, where its page is, and which section it goes in."""

import pytest

from dynamic import apps, catalog, entries, sections

NAS = {"id": "m1", "name": "nas", "address": "10.0.0.5"}
MACHINES = {"m1": NAS}


def container(name, image, ports=(), labels=None, state="running"):
    listed = [{"public": public, "private": private, "local": False} for public, private in ports]
    found = {"id": "abc123abc123", "name": name, "image": image, "state": state, "health": "", "status": ""}
    return {**found, "network": "bridge", "ports": listed, "labels": labels or {}}


def app_of(*args, seen=None, **more):
    found = container(*args, **more)
    return apps.from_container(NAS, found, apps.key_of("m1", found), seen)


@pytest.mark.parametrize(
    "image, slugs",
    [
        ("lscr.io/linuxserver/plex:latest", ["plex"]),
        ("vaultwarden/server:1.32", ["vaultwarden"]),
        ("localhost:5000/team/thing@sha256:abc", ["thing", "team"]),
        ("sha256:0123456789abcdef", []),
        ("0123456789ab", []),
    ],
)
def test_an_image_says_what_it_is(image, slugs):
    assert catalog.image_slugs(image) == slugs


def test_a_known_app_gets_its_name_its_port_and_its_kind():
    found = app_of("plex", "lscr.io/linuxserver/plex", [(8080, 8080), (32400, 32400)])
    assert (found["name"], found["category"], found["href"]) == ("Plex", "media", "http://10.0.0.5:32400")
    assert found["slugs"][0] == "plex" and found["background"] is False
    aliased = app_of("pm", "portainer/portainer-ce:latest", [(8000, 8000), (9443, 9443)])
    assert (aliased["name"], aliased["href"]) == ("Portainer", "https://10.0.0.5:9443")


def test_an_unknown_app_goes_by_its_own_name():
    compose = {"com.docker.compose.project": "garage", "com.docker.compose.service": "web"}
    found = app_of("garage-web-1", "garage:dev", [(5000, 5000)], labels=compose)
    assert (found["key"], found["name"], found["stack"]) == ("c:m1:garage/web", "Garage", "garage")
    named = app_of("uptime_kuma", "acme/thing", [(3001, 3001)])
    assert (named["key"], named["name"], named["category"]) == (
        "c:m1:uptime_kuma",
        "Uptime Kuma",
        "monitoring",
    )


def test_what_has_no_page_or_only_serves_the_others_stays_in_the_background():
    assert app_of("db", "postgres:16", [(5432, 5432)])["background"] is True
    assert app_of("worker", "acme/worker")["background"] is True
    assert app_of("db", "postgres:16", [(5432, 5432)], labels={"tiles.hide": "false"})["background"] is False
    assert app_of("plex", "plex", [(32400, 32400)], labels={"tiles.hide": "true"})["background"] is True
    only_here = container("x", "acme/x")
    only_here["ports"] = [{"public": 8080, "private": 80, "local": True}]
    assert apps.from_container(NAS, only_here, "c:m1:x")["href"] == ""


def test_labels_and_proxies_say_where_it_is():
    said = {"homepage.href": "https://films.lan", "homepage.name": "Films", "homepage.group": "Media"}
    found = app_of("plex", "plex", [(32400, 32400)], labels=said)
    assert (found["name"], found["href"], found["hint"]) == ("Films", "https://films.lan", "Media")
    traefik = {
        "traefik.http.routers.a.rule": "Host(`a.lan`) && PathPrefix(`/`)",
        "traefik.http.routers.a.tls": "true",
    }
    assert app_of("a", "acme/a", labels=traefik)["href"] == "https://a.lan"
    assert (
        app_of("a", "acme/a", labels={"traefik.http.routers.a.rule": "Host(`a.lan`)"})["href"]
        == "http://a.lan"
    )
    assert app_of("a", "acme/a", labels={"caddy": "a.lan, b.lan"})["href"] == "https://a.lan"
    unraid = {"net.unraid.docker.webui": "http://[IP]:[PORT:8989]/"}
    assert app_of("sonarr", "sonarr", [(8989, 8989)], labels=unraid)["href"] == "http://10.0.0.5:8989/"


def test_what_was_seen_answering_wins_over_a_guess():
    seen = {"private": 9000, "scheme": "https"}
    found = app_of("x", "acme/x", [(8080, 80), (9001, 9000)], seen=seen)
    assert found["href"] == "https://10.0.0.5:9001"
    assert app_of("x", "acme/x", [(8080, 80)], seen=seen)["href"] == "http://10.0.0.5:8080"


def test_a_container_being_replaced_is_still_one_app():
    labels = {"com.docker.compose.project": "p", "com.docker.compose.service": "s"}
    named = container("films", "plex", labels=labels)
    leaving = {**container("0123456789ab_films", "plex", labels=labels), "state": "exited"}
    found, live = apps.from_machine(NAS, [named, leaving], {})
    assert [app["key"] for app in found] == ["c:m1:films"] and live["c:m1:films"]["up"] is True
    # Two that someone named apart are two, whatever Compose project they say they are of.
    other = container("films-test", "plex", labels=labels)
    assert [app["key"] for app in apps.from_machine(NAS, [named, other], {})[0]] == [
        "c:m1:films",
        "c:m1:films-test",
    ]
    made_up = container("p-s-2", "plex", labels={**labels, "com.docker.compose.container-number": "2"})
    assert apps.key_of("m1", made_up) == "c:m1:p/s/2"


SERVICES = {
    "groups": [
        {
            "name": "Media",
            "type": "services",
            "services": [
                {"name": "Films", "config": {"href": "http://10.0.0.5:32400", "icon": "plex.svg"}},
                {"name": "Sonarr", "config": {"href": "https://sonarr.example.com", "description": "Series"}},
                {
                    "name": "More",
                    "config": [{"Radarr": {"href": "http://10.0.0.5:7000", "container": "radarr"}}],
                },
            ],
        },
        {
            "name": "Elsewhere",
            "type": "services",
            "services": [{"name": "Portainer", "config": {"href": "https://10.0.0.9:9443"}}],
        },
        {"name": "Odd", "type": "raw", "raw": 3},
    ]
}


@pytest.mark.parametrize(
    "name, icon, href, kind",
    [
        ("Portainer on Haswell", "", "https://10.0.0.4:9443", "system"),
        ("Films", "plex.svg", "http://10.0.0.5", "media"),
        ("Films", "sh-jellyfin-#aa00ff", "http://10.0.0.5", "media"),
        ("ASUS AX3000 WiFi AP", "mdi-router", "http://10.0.0.2", "network"),
        ("Front door PTZ", "", "http://10.0.0.9", "home"),
        ("TrueNAS", "", "https://nas.lan", "servers"),
        ("Red Hat Bugzilla", "mdi-redhat", "https://bugzilla.redhat.com/", "web"),
        ("Router admin", "", "http://192.168.1.1", "network"),
        ("Journal", "", "https://journal.example.lan", ""),
        ("Journal", "", "http://10.0.0.7:8080", ""),
    ],
)
def test_an_entry_is_given_a_type_by_its_name_icon_words_and_address(name, icon, href, kind):
    model = {
        "groups": [
            {
                "name": "G",
                "type": "services",
                "services": [{"name": name, "config": {"icon": icon, "href": href}}],
            }
        ]
    }
    assert entries.static_apps("services", model)[0]["category"] == kind


def test_a_domain_of_ones_own_is_not_the_web():
    listed = [
        ("Plex", "https://plex.example.com"),
        ("Journal", "https://journal.example.com"),
        ("Docs", "https://docs.python.org"),
    ]
    model = {
        "groups": [
            {
                "name": "G",
                "type": "services",
                "services": [{"name": n, "config": {"href": h}} for n, h in listed],
            }
        ]
    }
    assert [each["category"] for each in entries.static_apps("services", model)] == ["media", "", "web"]


def test_an_entry_with_no_container_is_on_the_machine_its_address_names():
    model = {
        "groups": [
            {
                "name": "G",
                "type": "services",
                "services": [
                    {"name": "Printer", "config": {"href": "http://10.0.0.5:631"}},
                    {"name": "Router", "config": {"href": "http://10.0.0.1"}},
                ],
            }
        ]
    }
    found = {app["name"]: app for app in apps.merge(entries.static_apps("services", model), [], MACHINES)}
    assert found["Printer"]["machine"] == "m1" and "machine" not in found["Router"]


def test_the_files_entries_are_apps_too():
    found = entries.static_apps("services", SERVICES)
    assert [each["key"] for each in found] == [
        "s:services:Films",
        "s:services:Sonarr",
        "s:services:Radarr",
        "s:services:Portainer",
    ]
    assert (
        found[1]["category"] == "downloads"
        and found[2]["group"] == "Media"
        and found[2]["container"] == "radarr"
    )


def test_an_entry_and_its_container_are_one_app():
    running = [
        app_of("plex", "plex", [(32400, 32400)]),
        app_of("sonarr", "sonarr", [(8989, 8989)]),
        app_of("radarr", "radarr", [(7878, 7878)]),
        app_of("portainer", "portainer/portainer-ce", [(9443, 9443)]),
    ]
    found = apps.merge(entries.static_apps("services", SERVICES), running, MACHINES)
    merged = {app["key"]: app for app in found}
    # The same name on another machine is another app.
    assert sorted(merged) == [
        "c:m1:plex",
        "c:m1:portainer",
        "c:m1:radarr",
        "c:m1:sonarr",
        "s:services:Portainer",
    ]
    # By its address, by its name behind a proxy, and by the container it names.
    films, sonarr, radarr = merged["c:m1:plex"], merged["c:m1:sonarr"], merged["c:m1:radarr"]
    assert (films["name"], films["icon"]) == ("Films", "plex.svg")
    assert sonarr["href"] == "https://sonarr.example.com" and sonarr["description"] == "Series"
    assert radarr["static"] == {"kind": "services", "group": "Media", "name": "Radarr"}
    # The file's address is on this machine, and nothing is published there now.
    assert radarr["fix"] == "http://10.0.0.5:7878" and films["fix"] == ""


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
