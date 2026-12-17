"""The machines and what is found on them, from the page's side: which entry of
services.yaml is which container, what no entry is, and the bin, with the
machines stood in for."""

from dynamic import gather
from tests.dynamic_lab import listed

TOKEN = "t" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 80


def test_before_anything_is_set_up(lab):
    found = lab.get()
    assert found["machines"] == [] and found["waiting"] == 0
    films = lab.entries()["Films"]
    assert films["group"] == "Media" and films["found"] is None and films["keep"] is False


def test_a_machine_is_added_once_it_answers(lab, nas):
    (machine,) = nas["machines"]
    assert (machine["name"], machine["url"], machine["address"]) == (
        "nas",
        "https://10.0.0.5:5599",
        "10.0.0.5",
    )
    assert machine["ok"] is True and machine["count"] == 3 and "token" not in machine
    films = lab.entries()["Films"]
    assert films["how"] == "linked"  # paired by its address, and remembered
    assert films["found"]["key"] == "c:%s:plex" % machine["id"] and films["found"]["where"] == "nas"
    assert films["state"] == {"up": True, "text": "Running"}
    by_name = {app["name"]: app for app in nas["unplaced"]}
    assert set(by_name) == {"Mine", "PostgreSQL"}
    assert by_name["Mine"]["icon"].startswith("/api/dynamic/icon/") and by_name["Mine"]["file_icon"] == ""
    assert by_name["PostgreSQL"]["background"] is True and by_name["Mine"]["background"] is False
    # What was there to begin with is no news, and each app was looked at once.
    assert lab.get("/tank") == {"waiting": [], "done": []}
    assert sorted(lab.looked) == ["mineminemine", "plexplexplex"]
    lab.round()
    assert len(lab.looked) == 2


def test_an_app_that_is_slow_to_start_is_looked_at_again(lab, nas):
    lab.running = [*lab.running, listed("slow", "acme/slow", 9000)]
    lab.starting = {"slowslowslow"}
    for _ in range(3):
        lab.round()
    assert lab.looked.count("slowslowslow") == 3
    lab.starting = set()
    lab.round()
    lab.round()
    assert lab.looked.count("slowslowslow") == 4
    # One that never answers is left alone after a while.
    lab.running = [*lab.running, listed("mute", "acme/mute", 9001)]
    lab.starting = {"mutemutemute"}
    for _ in range(gather.TRIES + 3):
        lab.round()
    assert lab.looked.count("mutemutemute") == gather.TRIES


def test_a_machine_that_does_not_answer_is_not_added(lab):
    lab.down = True
    answer = lab.post("/machines", {"url": "10.0.0.5", "token": TOKEN})
    assert answer.status_code == 400 and answer.get_json() == {"error": "Nothing answers."}
    for bad in (
        {"url": "", "token": TOKEN},
        {"url": "ftp://x", "token": TOKEN},
        {"url": "10.0.0.5", "token": "short"},
    ):
        assert lab.post("/machines", bad).status_code == 400
    assert (
        lab.post("/machines", {"id": "local"}).get_json()["error"].startswith("Docker's socket isn't mounted")
    )
    assert lab.get()["machines"] == []


def test_the_found_icon_is_served_as_a_picture_and_nothing_else(lab, nas, client):
    mine = next(app for app in nas["unplaced"] if app["name"] == "Mine")
    answer = client.get(mine["icon"])
    assert answer.data == PNG and answer.mimetype == "image/png"
    assert "sandbox" in answer.headers["Content-Security-Policy"]
    assert client.get("/api/dynamic/icon/nothing.png").status_code == 404


def test_something_new_waits_in_the_bin_until_it_is_placed_or_ignored(lab, nas):
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989), listed("redis", "redis:7")]
    lab.round()
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Sonarr was found on nas" and [a["id"] for a in item["actions"]] == ["ignore"]
    # What tells it apart: its image and address (its container is called what it is).
    assert item["facts"] == ["sonarr", "10.0.0.5:8989"]
    assert lab.get()["waiting"] == 1 and "Sonarr" in lab.unplaced()
    answer = lab.post(f"/tank/{item['id']}", {"action": "ignore"}).get_json()
    assert answer["item"]["outcome"] == "Ignored" and answer["waiting"] == []
    setup = lab.get("/setup")
    assert "Sonarr" not in lab.unplaced() and [app["name"] for app in setup["ignored"]] == ["Sonarr"]
    restored = lab.post("/ignore", {"key": item["key"], "ignored": False}).get_json()
    assert "Sonarr" in [app["name"] for app in restored["unplaced"]]
    lab.round()
    assert lab.get("/tank")["waiting"] == []  # put back, it is no news


def test_a_placed_app_becomes_an_entry_kept_up_to_date(lab, nas, config):
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    key = next(app["key"] for app in lab.get("/setup")["unplaced"] if app["name"] == "Sonarr")
    made = lab.post("/place", {"key": key}).get_json()
    assert made == {
        "name": "Sonarr",
        "entry": "s:services:Sonarr",
        "config": {"href": "http://10.0.0.5:8989", "icon": "sonarr.svg"},
    }
    # Offered, nothing is kept until the page has written it.
    assert lab.get("/tank")["waiting"] != [] and "Sonarr" in lab.unplaced()
    assert lab.post("/place", {"key": "c:nope"}).status_code == 400
    # The page puts it in a group, saves, and says so.
    services = config / "services.yaml"
    services.write_text(
        services.read_text() + '    - Sonarr: {href: "http://10.0.0.5:8989", icon: sonarr.svg}\n'
    )
    assert lab.post("/placed", {"key": key, "entry": "Sonarr"}).status_code == 400
    assert lab.post("/placed", {"key": key, "entry": made["entry"]}).status_code == 200
    assert lab.get("/tank")["waiting"] == [] and lab.get("/tank")["done"] == []
    lab.round()
    sonarr = lab.entries()["Sonarr"]
    assert sonarr["how"] == "linked" and sonarr["keep"] is True and sonarr["state"]["text"] == "Running"


def test_a_new_entry_matched_in_the_panel_keeps_what_was_chosen(lab, nas, config):
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    key = next(app["key"] for app in lab.get("/setup")["unplaced"] if app["name"] == "Sonarr")
    services = config / "services.yaml"
    services.write_text(services.read_text() + '    - Shows: {href: "http://10.0.0.5:8989"}\n')
    body = {"key": key, "entry": "s:services:Shows", "keep": False, "notify": False}
    assert lab.post("/placed", body).status_code == 200
    lab.round()
    shows = lab.entries()["Shows"]
    assert shows["how"] == "linked" and shows["keep"] is False and shows["notify"] is False


def test_something_found_that_is_added_by_hand_leaves_the_bin(lab, nas, config):
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    assert lab.get("/tank")["waiting"] != []
    services = config / "services.yaml"
    services.write_text(services.read_text() + '    - Sonarr: {href: "http://10.0.0.5:8989"}\n')
    lab.round()
    assert lab.entries()["Sonarr"]["found"] is not None
    assert lab.get("/tank")["waiting"] == [] and lab.get("/tank")["done"] == []


def test_an_entry_kept_up_to_date_follows_its_container(lab, nas, config):
    services = config / "services.yaml"
    assert lab.post("/keep", {"entry": "s:services:Films", "keep": True}).status_code == 200
    lab.round()
    lab.running = [listed("plex", "plex", 32401), *lab.running[1:]]
    lab.round()
    # Until matched services are updated automatically, the change waits.
    assert lab.get()["options"]["follow"] is False and "32400" in services.read_text()
    assert [item["title"] for item in lab.get("/tank")["waiting"]] == ["Films has changed"]
    assert lab.post("/options", {"follow": True}).get_json()["options"]["follow"] is True
    lab.round()
    assert "http://10.0.0.5:32401" in services.read_text() and lab.get("/tank")["waiting"] == []
    (item,) = lab.get("/tank")["done"]
    assert item["title"] == "Films was updated" and item["text"] == (
        "Address: http://10.0.0.5:32400 is now http://10.0.0.5:32401"
    )
    assert [a["id"] for a in item["actions"]] == ["undo"]
    lab.post(f"/tank/{item['id']}", {"action": "undo"})
    assert "http://10.0.0.5:32400" in services.read_text() and lab.entries()["Films"]["keep"] is False
    assert lab.post(f"/tank/{item['id']}", {"action": "undo"}).status_code == 400


def test_a_change_to_an_entry_not_kept_up_to_date_waits_to_be_agreed_to(lab, nas, config):
    services = config / "services.yaml"
    lab.round()
    lab.running = [listed("plex", "plex", 32401), *lab.running[1:]]
    lab.round()
    assert "32400" in services.read_text()
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Films has changed" and [a["id"] for a in item["actions"]] == ["fix", "keep"]
    lab.post(f"/tank/{item['id']}", {"action": "fix"})
    assert "http://10.0.0.5:32401" in services.read_text()
    lab.round()
    assert lab.get("/tank")["waiting"] == []


def test_what_goes_missing_waits_and_removing_it_takes_it_out_of_the_file(lab, nas, config):
    services = config / "services.yaml"
    lab.running = [each for each in lab.running if each["name"] != "plex"]
    lab.round()
    assert lab.get()["waiting"] == 0 and lab.entries()["Films"]["state"] == {"up": False, "text": "Missing"}
    lab.round(later=11 * 60)
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Films is gone from nas" and item["static"]["group"] == "Media"
    assert lab.post(f"/tank/{item['id']}", {"action": "use"}).status_code == 400
    answer = lab.post(f"/tank/{item['id']}", {"action": "remove"}).get_json()
    assert answer["item"]["outcome"] == "Removed from services.yaml" and answer["waiting"] == []
    assert "Films" not in services.read_text() and "Printer" in services.read_text()


def test_a_container_that_is_no_entry_goes_quietly(lab, nas):
    lab.running = [each for each in lab.running if each["name"] != "mine"]
    lab.round()
    lab.round(later=11 * 60)
    assert lab.get("/tank")["waiting"] == [] and "Mine" not in lab.unplaced()


def test_an_entry_can_be_told_it_is_not_what_it_was_taken_for(lab, nas):
    assert lab.entries()["Films"]["found"] is not None
    lab.post("/unlink", {"entry": "s:services:Films"})
    assert lab.entries()["Films"]["found"] is None and "Plex" in lab.unplaced()
    assert lab.post("/unlink", {"entry": "s:services:Films"}).status_code == 400


def test_a_silent_machine_keeps_its_apps_as_they_were(lab, nas):
    lab.down = True
    lab.round()
    lab.round(later=11 * 60)
    found = lab.get("/setup")
    assert found["machines"][0]["ok"] is False and found["machines"][0]["error"] == "Nothing answers."
    assert lab.entries()["Films"]["state"] == {"up": None, "text": "Not answering"}
    assert [item["kind"] for item in lab.get("/tank")["waiting"]] == ["machine"]
    lab.down = False
    lab.round()
    assert lab.get("/tank")["waiting"] == []


def test_the_options_are_checked(lab):
    assert lab.post("/options", {"stopped_days": 200}).get_json()["options"]["stopped_days"] == 90
    assert lab.post("/options", {"detail": "sometimes"}).status_code == 400


def test_removing_a_machine_removes_what_it_had(lab, nas):
    ident = nas["machines"][0]["id"]
    assert lab.get("/setup")["docker"] is False
    removed = lab.delete(f"/machines/{ident}")
    assert removed["machines"] == [] and removed["unplaced"] == []
    assert all(each["found"] is None for each in removed["entries"])
    assert lab.get("/tank") == {"waiting": [], "done": []}


def test_dismissing_takes_it_off_the_list_and_never_changes_the_file(lab, nas, config):
    services = config / "services.yaml"
    before = services.read_text()
    lab.running = [each for each in lab.running if each["name"] != "plex"]
    lab.round()
    lab.round(later=11 * 60)
    (gone,) = lab.get("/tank")["waiting"]
    # Set aside as kept: the entry stays, and it isn't asked about again.
    assert lab.delete(f"/tank/{gone['id']}") == {"waiting": [], "done": []}
    assert lab.get()["waiting"] == 0 and services.read_text() == before
    lab.round(later=11 * 60)
    assert lab.get("/tank")["waiting"] == []
    # One found stays in what isn't in services.yaml; it just isn't news any more.
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    (found,) = lab.get("/tank")["waiting"]
    lab.delete(f"/tank/{found['id']}")
    lab.round()
    assert lab.get("/tank")["waiting"] == [] and "Sonarr" in lab.unplaced()
    assert lab.client.delete(f"/api/dynamic/tank/{found['id']}").status_code == 400


def test_what_was_seen_to_is_cleared_and_what_waits_stays(lab, nas):
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989), listed("radarr", "radarr", 7878)]
    lab.round()
    first, _ = lab.get("/tank")["waiting"]
    lab.post(f"/tank/{first['id']}", {"action": "ignore"})
    assert len(lab.get("/tank")["done"]) == 1
    shown = lab.delete("/tank")
    assert shown["done"] == [] and len(shown["waiting"]) == 1


def test_connecting_a_machine_again_keeps_it_with_its_new_token(lab, nas):
    (before,) = nas["machines"]
    again = lab.post("/machines", {"url": "10.0.0.5", "token": "n" * 48}).get_json()
    (machine,) = again["machines"]
    assert machine["id"] == before["id"] and machine["name"] == "nas"
    assert lab.dyn.get("machines", [])[0]["token"] == "n" * 48
    # Another port is another machine.
    lab.post("/machines", {"url": "10.0.0.5", "port": 5600, "token": "m" * 48})
    assert len(lab.get()["machines"]) == 2
