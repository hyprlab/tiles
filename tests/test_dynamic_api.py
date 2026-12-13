"""The Dynamic Dashboard from the page's side: machines, sections, what is said
of an app, and the tank, with the machines stood in for."""

from dynamic import gather
from tests.dynamic_lab import listed

TOKEN = "t" * 32
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 80


def test_before_anything_is_set_up(lab):
    found = lab.get()
    assert found["ready"] is False and found["machines"] == [] and found["waiting"] == 0
    # Each view starts with what is found: types, and machines.
    assert lab.names() == {"Media": ["Films"], "Smart home": ["Printer"]}
    assert lab.names("machine") == {"Elsewhere": ["Films", "Printer"]}


def test_a_machine_is_added_once_it_answers(lab, nas):
    (machine,) = nas["machines"]
    assert (
        machine["name"] == "nas"
        and machine["url"] == "http://10.0.0.5:5599"
        and machine["address"] == "10.0.0.5"
    )
    assert machine["ok"] is True and machine["count"] == 3 and "token" not in machine
    by_name = {app["name"]: app for app in nas["apps"]}
    assert set(by_name) == {"Films", "Mine", "PostgreSQL", "Printer"}
    films = by_name["Films"]
    assert films["key"] == "c:%s:plex" % machine["id"] and films["icon"] == "plex.svg"
    assert films["static"] == {"kind": "services", "group": "Media", "name": "Films"}
    assert films["state"] == {"up": True, "text": "Running"} and films["category"] == "media"
    assert (
        by_name["Mine"]["icon"].startswith("/api/dynamic/icon/") and by_name["PostgreSQL"]["hidden"] is True
    )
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
    mine = next(app for app in nas["apps"] if app["name"] == "Mine")
    answer = client.get(mine["icon"])
    assert answer.data == PNG and answer.mimetype == "image/png"
    assert "sandbox" in answer.headers["Content-Security-Policy"]
    assert client.get("/api/dynamic/icon/nothing.png").status_code == 404


def test_what_goes_missing_waits_in_the_tank(lab, nas):
    lab.running = [each for each in lab.running if each["name"] != "mine"]
    lab.round()
    assert lab.get()["waiting"] == 0
    (fresh,) = lab.round(later=11 * 60)
    assert fresh["kind"] == "missing" and lab.get()["waiting"] == 1
    mine = next(app for app in lab.get("/setup")["apps"] if app["name"] == "Mine")
    assert (
        mine["missing"] is True
        and mine["state"] == {"up": False, "text": "Missing"}
        and mine["hidden"] is False
    )
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Mine is gone from nas" and [a["id"] for a in item["actions"]] == [
        "remove",
        "keep",
    ]
    assert lab.post(f"/tank/{item['id']}", {"action": "use"}).status_code == 400
    answer = lab.post(f"/tank/{item['id']}", {"action": "remove"}).get_json()
    assert answer["item"]["outcome"] == "Removed" and answer["waiting"] == [] and len(answer["done"]) == 1
    assert "Mine" not in str(lab.names()) and lab.get()["waiting"] == 0
    assert lab.post(f"/tank/{item['id']}", {"action": "remove"}).status_code == 400


def test_a_missing_app_that_is_in_the_file_says_so(lab, nas):
    lab.running = [each for each in lab.running if each["name"] != "plex"]
    lab.round()
    lab.round(later=11 * 60)
    (item,) = lab.get("/tank")["waiting"]
    assert (
        item["static"] == {"kind": "services", "group": "Media", "name": "Films"}
        and item["file"] == "services.yaml"
    )


def test_a_silent_machine_keeps_its_apps_as_they_were(lab, nas):
    lab.down = True
    lab.round()
    lab.round(later=11 * 60)
    found = lab.get("/setup")
    assert found["machines"][0]["ok"] is False and found["machines"][0]["error"] == "Nothing answers."
    assert next(app for app in found["apps"] if app["name"] == "Mine")["state"] == {
        "up": None,
        "text": "No word",
    }
    assert [item["kind"] for item in lab.get("/tank")["waiting"]] == ["machine"]
    lab.down = False
    lab.round()
    assert lab.get("/tank")["waiting"] == []


def test_a_new_app_arrives_as_the_options_say(lab, nas):
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    assert [item["title"] for item in lab.get("/tank")["done"]] == ["Sonarr was found on nas"]
    assert (
        lab.post("/options", {"additions": "ask", "stopped_days": 200}).get_json()["options"]["stopped_days"]
        == 90
    )
    assert lab.post("/options", {"additions": "sometimes"}).status_code == 400
    lab.running = [*lab.running, listed("radarr", "radarr", 7878)]
    lab.round()
    assert "Radarr" not in str(lab.names())
    (item,) = lab.get("/tank")["waiting"]
    lab.post(f"/tank/{item['id']}", {"action": "add"})
    assert "Radarr" in str(lab.names())


def test_removing_a_machine_removes_what_it_had(lab, nas):
    ident = nas["machines"][0]["id"]
    found = lab.get("/setup")
    assert [each["name"] for each in found["kept"]["machine"]] == ["nas", "Elsewhere"]
    assert lab.post("/ready").get_json()["ready"] is True and found["docker"] is False
    removed = lab.delete(f"/machines/{ident}")
    assert removed["machines"] == [] and {app["name"] for app in removed["apps"]} == {"Films", "Printer"}
    assert lab.get("/tank") == {"waiting": [], "done": []}
