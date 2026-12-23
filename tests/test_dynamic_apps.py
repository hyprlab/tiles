"""What a container is called, where its page is, and which section it goes in."""

import pytest

from dynamic import apps, catalog, entries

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
    # The port of its page on the machine, which may not be the one inside.
    assert app_of("sonarr", "linuxserver/sonarr", [(18989, 8989)])["published"] == 18989
    assert app_of("db", "postgres:16")["published"] is None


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


def test_the_files_entries_have_keys_of_their_own():
    found = entries.static_apps(SERVICES)
    assert [each["key"] for each in found] == [
        "s:services:Films",
        "s:services:Sonarr",
        "s:services:Radarr",
        "s:services:Portainer",
    ]
    assert found[2]["group"] == "Media" and found[2]["container"] == "radarr"


def test_an_entry_is_found_again_in_the_file_to_change_or_take_out():
    model = {
        "groups": [
            {
                "name": "A",
                "type": "services",
                "services": [{"name": "Ghost", "config": {"href": "http://a"}}],
            },
            {
                "name": "B",
                "type": "services",
                "services": [{"name": "Ghost", "config": {"href": "http://b"}}],
            },
        ]
    }
    assert entries.settings_of(model, "s:services:Ghost#2") == {"href": "http://b"}
    assert entries.settings_of(model, "s:services:Nope") is None
    assert entries.take_out(model, "s:services:Ghost#2") and model["groups"][1]["services"] == []
    assert not entries.take_out(model, "s:services:Ghost#2")


def test_an_entry_and_its_container_are_paired_by_the_surest_test_first():
    running = [
        app_of("plex", "plex", [(32400, 32400)]),
        app_of("sonarr", "sonarr", [(8989, 8989)]),
        app_of("radarr", "radarr", [(7878, 7878)]),
        app_of("portainer", "portainer/portainer-ce", [(9443, 9443)]),
    ]
    listed = entries.static_apps(SERVICES)
    # By its address, by its name behind a proxy, and by the container it names;
    # the same name on another machine is another app.
    assert apps.pairs(listed, running, MACHINES) == {
        "s:services:Films": "c:m1:plex",
        "s:services:Sonarr": "c:m1:sonarr",
        "s:services:Radarr": "c:m1:radarr",
    }
    refused = {("s:services:Sonarr", "c:m1:sonarr")}
    assert "s:services:Sonarr" not in apps.pairs(listed, running, MACHINES, refused)
    # The file's address is on this machine, and nothing is published there now.
    by_key = {each["key"]: each for each in listed}
    assert apps.moved(by_key["s:services:Radarr"], running[2], MACHINES) == "http://10.0.0.5:7878"
    assert apps.moved(by_key["s:services:Films"], running[0], MACHINES) == ""
