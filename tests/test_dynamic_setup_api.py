"""The Dynamic Dashboard's two views from the page's side: their sections, where
an app is put in each, and what is new in their bins."""

import json


def test_each_view_starts_from_what_is_found_and_keeps_what_is_changed(lab, nas):
    kept = nas["kept"]
    assert [each["name"] for each in kept["type"]] == ["Media", "Smart home"]
    assert [each["name"] for each in kept["machine"]] == ["nas", "Elsewhere"]
    # Mine is of no known type: in the Type view's bin, and on its machine in the other.
    assert lab.binned() == ["Mine"] and lab.binned("machine") == []
    assert lab.names("machine")["nas"] == ["Films", "Mine"]
    renamed = [{**kept["type"][0], "name": "Films and TV"}, *kept["type"][1:]]
    assert lab.post("/sections", {"view": "type", "sections": renamed}).status_code == 200
    assert lab.names()["Films and TV"] == ["Films"] and "Media" not in lab.names()
    assert lab.post("/sections", {"view": "nonsense", "sections": []}).status_code == 400
    assert (
        lab.post("/sections", {"view": "type", "sections": [{"id": "bin", "name": "Bin"}]}).status_code == 400
    )
    # As it starts again.
    lab.post("/sections", {"view": "type", "reset": True})
    assert "Media" in lab.names()


def test_an_app_is_put_in_a_section_of_one_view_only(lab, nas):
    mine = next(app for app in nas["apps"] if app["name"] == "Mine")
    films = next(app for app in nas["apps"] if app["name"] == "Films")
    media = nas["kept"]["type"][0]["id"]
    found = lab.post("/apps", {"key": mine["key"], "place": {"type": media}}).get_json()
    now = next(app for app in found["apps"] if app["key"] == mine["key"])
    assert now["place"]["type"] == media and now["pinned"] == {"place": {"type": media}}
    assert lab.names()["Media"] == ["Films", "Mine"] and lab.names("machine")["nas"] == ["Films", "Mine"]
    # Left out of one view: in its bin, and off the dashboard there.
    lab.post("/apps", {"key": films["key"], "place": {"machine": "bin"}})
    assert lab.binned("machine") == ["Films"] and lab.names()["Media"] == ["Films", "Mine"]
    # Put back where it would go by itself, nothing is kept about it.
    lab.post("/apps", {"key": films["key"], "place": {"machine": nas["kept"]["machine"][0]["id"]}})
    assert "place" not in next(app for app in lab.get("/setup")["apps"] if app["name"] == "Films")["pinned"]
    assert lab.post("/apps", {"key": mine["key"], "place": {"type": "gone"}}).status_code == 400
    assert lab.post("/apps", {"key": mine["key"], "place": "type"}).status_code == 400
    # Starting a view over forgets where apps were put in it, and only in it.
    lab.post("/sections", {"view": "type", "reset": True})
    assert lab.binned() == ["Mine"]


def test_what_is_said_of_an_app_wins_and_can_be_taken_back(lab, nas):
    mine = next(app for app in nas["apps"] if app["name"] == "Mine")
    found = lab.post("/apps", {"key": mine["key"], "name": "My app", "category": "media"}).get_json()
    now = next(app for app in found["apps"] if app["key"] == mine["key"])
    assert (now["name"], now["auto"]["name"], now["pinned"]["name"]) == ("My app", "Mine", "My app")
    assert lab.names()["Media"] == ["Films", "My app"]
    lab.post("/apps", {"key": mine["key"], "hidden": True})
    assert "My app" not in str(lab.names()) and lab.binned() == []
    lab.post("/apps", {"key": mine["key"], "name": "", "category": "", "hidden": None})
    assert lab.binned() == ["Mine"]
    assert lab.post("/apps", {"key": mine["key"], "href": "javascript:alert(1)"}).status_code == 400
    assert lab.post("/apps", {"key": "c:nothing"}).status_code == 400
    database = next(app for app in nas["apps"] if app["name"] == "PostgreSQL")
    assert database["hidden"] is True
    lab.post("/apps", {"key": database["key"], "hidden": False})
    assert "PostgreSQL" in lab.names("machine")["nas"]


def test_sections_are_added_for_the_types_in_the_bin(lab, nas):
    mine = next(app for app in nas["apps"] if app["name"] == "Mine")
    lab.post("/apps", {"key": mine["key"], "category": "productivity"})
    kept = lab.post("/sections", {"view": "type", "sections": nas["kept"]["type"]}).get_json()["kept"]
    assert lab.binned() == ["Mine"]
    found = lab.post("/sections", {"view": "type", "add": "types"}).get_json()
    assert [each["name"] for each in found["kept"]["type"]] == [
        *(each["name"] for each in kept["type"]),
        "Productivity",
    ]
    assert lab.binned() == []


def test_new_apps_in_a_bin_are_counted_until_they_are_seen(lab, nas):
    assert lab.get()["unsorted"] == 0
    lab.post("/ready")
    lab.running = [
        *lab.running,
        {**lab.running[1], "id": "o" * 12, "name": "other", "image": "someone/other"},
    ]
    lab.round()
    assert lab.get()["unsorted"] == 1
    assert lab.post("/seen").get_json()["unsorted"] == 0


def test_a_machine_added_later_gets_a_section_in_a_changed_view(lab, nas):
    lab.post("/sections", {"view": "machine", "sections": nas["kept"]["machine"]})
    lab.post("/machines", {"url": "10.0.0.6", "token": "t" * 32})
    names = [each["name"] for each in lab.get("/setup")["kept"]["machine"]]
    assert names[-1] == "Elsewhere" and len(names) == 3


def test_what_is_only_in_homepage_can_wait_to_be_put_somewhere(lab, nas):
    def where(name):
        return next(app for app in lab.get("/setup")["apps"] if app["name"] == name)["place"]

    assert nas["homepage_sorted"] is True and where("Printer")["machine"] != "bin"
    off = lab.post("/homepage", {"sorted": False}).get_json()
    assert off["homepage_sorted"] is False
    assert where("Printer") == {"type": "bin", "machine": "bin"}
    # What is on a machine goes on by itself all the same.
    assert lab.names()["Media"] == ["Films"]
    # Put somewhere by hand, it stays there, whichever way it is.
    media = nas["kept"]["type"][0]["id"]
    printer = next(app for app in off["apps"] if app["name"] == "Printer")
    lab.post("/apps", {"key": printer["key"], "place": {"type": media}})
    assert where("Printer") == {"type": media, "machine": "bin"}
    lab.post("/homepage", {"sorted": True})
    assert where("Printer")["type"] == media and where("Printer")["machine"] != "bin"


def test_a_new_app_no_section_takes_follows_the_one_most_like_it(lab, nas):
    mine = next(app for app in nas["apps"] if app["name"] == "Mine")
    smart = nas["kept"]["type"][1]["id"]
    lab.post("/apps", {"key": mine["key"], "place": {"type": smart}})
    lab.running = [
        *lab.running,
        {**lab.running[1], "id": "n" * 12, "name": "mine-admin", "image": "else/where"},
    ]
    lab.round()
    assert lab.names()["Smart home"] == ["Mine", "Mine Admin", "Printer"]
    assert lab.binned() == []


def test_a_changed_type_view_gets_a_section_for_a_new_type_once(lab, nas):
    lab.post("/sections", {"view": "type", "sections": nas["kept"]["type"]})
    lab.running = [*lab.running, {**lab.running[1], "id": "g" * 12, "name": "minecraft", "image": "x/craft"}]
    lab.round()
    assert lab.names()["Games"] == ["Minecraft"]
    # Removed, it is not offered again.
    kept = lab.get("/setup")["kept"]["type"]
    lab.post("/sections", {"view": "type", "sections": [each for each in kept if each["name"] != "Games"]})
    lab.round()
    assert "Games" not in lab.names() and "Minecraft" in lab.binned()


def test_a_machine_that_looks_around_brings_its_networks_devices(lab, nas, monkeypatch):
    from dynamic import machines
    from tests.test_dynamic_devices import FOUND

    monkeypatch.setattr(
        machines, "discover", lambda machine, docker: {"gateway": "10.0.0.1", "devices": FOUND}
    )
    ident = nas["machines"][0]["id"]
    assert lab.post("/machines", {"id": ident, "discover": True}).status_code == 200
    lab.round()
    found = {app["name"]: app for app in lab.get("/setup")["apps"] if app["source"] == "device"}
    assert found["pfSense"]["category"] == "network" and not found["pfSense"]["hidden"]
    assert found["Living Room"]["hidden"] and found["pfSense"]["state"]["text"] == "On the network"
    assert lab.get()["machines"][0]["around"] == {"ok": True, "error": "", "count": len(FOUND)}
    lab.post("/options", {"detail": "everything"})
    assert not next(app for app in lab.get("/setup")["apps"] if app["name"] == "Living Room")["hidden"]


def test_a_language_model_types_what_nothing_else_could(lab, nas, monkeypatch):
    from dynamic import advice

    def ask(chosen, key, apps, categories, looked):
        if key == "bad":
            raise advice.Unanswered("Claude didn't take that API key.")
        return {app["key"]: "home" for app in apps if app["name"] == "Mine"}

    monkeypatch.setattr(advice, "ask", ask)
    assert lab.binned() == ["Mine"]
    lab.post("/options", {"ai_provider": "anthropic"})
    lab.post("/ai-key", {"key": "bad"})
    lab.round()
    model = lab.get()
    assert model["advice"] == {"key": True, "error": "Claude didn't take that API key."}
    assert "bad" not in json.dumps(model) and lab.binned() == ["Mine"]
    lab.post("/ai-key", {"key": "sk-good"})
    lab.round()
    mine = next(app for app in lab.get("/setup")["apps"] if app["name"] == "Mine")
    assert (mine["category"], mine["typed"]) == ("home", "ai") and lab.binned() == []
    assert lab.post("/ai-key", {"key": "has spaces"}).status_code == 400


def test_an_entry_that_is_a_found_device_is_shown_once_as_the_entry(lab, nas, config, monkeypatch):
    from dynamic import advice, advice_pairs, machines
    from tests.dynamic_lab import SERVICES
    from tests.test_dynamic_devices import FOUND

    monkeypatch.setattr(
        machines, "discover", lambda machine, docker: {"gateway": "10.0.0.1", "devices": FOUND}
    )
    more = (
        '    - ntopng: {href: "https://10.0.0.1:3000"}\n'
        '    - Gateway: {href: "https://10.0.0.1:8443", icon: mdi-router}\n'
        "    - Upstairs Vizio TV: {}\n"
        '    - Vizio remote: {href: "https://vizio.example.com"}\n'
    )
    (config / "services.yaml").write_text(SERVICES + more)

    def ask(chosen, key, devices, entries, listed):
        upstairs = lambda device: "s:services:Upstairs Vizio TV" if device["name"] == "VIZIO TV 1862" else ""  # noqa: E731
        return {
            each["key"]: {"entry": upstairs(each), "sig": advice_pairs.signature(each, listed)}
            for each in devices
        }

    monkeypatch.setattr(advice_pairs, "ask", ask)
    monkeypatch.setattr(advice, "ask", lambda *args: {})
    lab.post("/machines", {"id": nas["machines"][0]["id"], "discover": True})
    lab.round()
    shown = {app["name"]: app for app in lab.get("/setup")["apps"]}
    assert "pfSense" not in shown and shown["ntopng"].get("ip") is None
    gateway = shown["Gateway"]
    assert (gateway["icon"], gateway["ip"], gateway["level"]) == ("mdi-router", "10.0.0.1", "infrastructure")
    assert "VIZIO TV 1862" in shown
    lab.post("/options", {"ai_provider": "ollama"})
    lab.round(later=advice.EVERY + 1)
    shown = {app["name"]: app for app in lab.get("/setup")["apps"]}
    assert "VIZIO TV 1862" not in shown and shown["Upstairs Vizio TV"]["ip"] == "10.0.0.38"
