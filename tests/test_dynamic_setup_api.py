"""The Dynamic Dashboard's sections from the page's side: the ways to start,
what is said of an app, and Homepage's groups as manual sections."""


def test_sections_start_from_a_way_of_laying_out(lab, nas):
    assert list(nas["presets"]) == ["purpose", "machine"]
    found = lab.post("/sections", {"preset": "purpose"}).get_json()
    assert [each["name"] for each in found["kept"]] == ["Media", "Smart home", "Unassigned"]
    assert lab.names() == {"Media": ["Films"], "Smart home": ["Printer"], "Unassigned": ["Mine"]}
    assert lab.post("/sections", {"preset": "nonsense"}).status_code == 400
    kept = [{"id": "x", "name": "Mine", "match": {"words": ["mine"]}}, *found["kept"]]
    assert lab.post("/sections", {"sections": kept}).status_code == 200
    assert lab.names()["Mine"] == ["Mine"]


def test_what_is_said_of_an_app_wins_and_can_be_taken_back(lab, nas):
    lab.post("/sections", {"preset": "purpose"})
    kept = lab.get("/setup")["kept"]
    lab.post("/sections", {"sections": [{"id": "mine", "name": "Mine", "manual": True}, *kept]})
    mine = next(app for app in nas["apps"] if app["name"] == "Mine")
    media = "mine"
    said = {"key": mine["key"], "name": "My app", "description": "Mine alone", "section": media}
    found = lab.post("/apps", said).get_json()
    now = next(app for app in found["apps"] if app["key"] == mine["key"])
    assert (now["name"], now["description"], now["section"]) == ("My app", "Mine alone", media)
    assert now["auto"]["name"] == "Mine" and now["pinned"]["name"] == "My app"
    assert lab.names()["Mine"] == ["My app"]
    # An automatic section takes only what its rules say.
    films = next(app for app in nas["apps"] if app["name"] == "Films")
    lab.post(
        "/apps",
        {"key": films["key"], "section": next(each["id"] for each in kept if each["name"] == "Media")},
    )
    assert lab.names()["Media"] == ["Films"] and "section" not in lab.get("/setup")["apps"][0]["pinned"]
    lab.post("/apps", {"key": mine["key"], "hidden": True})
    assert "My app" not in str(lab.names())
    lab.post("/apps", {"key": mine["key"], "name": "", "description": "", "section": "", "hidden": None})
    assert lab.names()["Unassigned"] == ["Mine"]
    assert lab.post("/apps", {"key": mine["key"], "href": "javascript:alert(1)"}).status_code == 400
    assert lab.post("/apps", {"key": "c:nothing"}).status_code == 400
    database = next(app for app in nas["apps"] if app["name"] == "PostgreSQL")
    lab.post("/apps", {"key": database["key"], "hidden": False})
    assert "PostgreSQL" in lab.names()["Unassigned"]


def test_homepage_is_imported_into_manual_sections_and_can_be_undone(lab, nas, client):
    lab.post("/sections", {"preset": "purpose"})
    answer = client.post("/api/dynamic/import", json={}).get_json()
    assert answer["undo"]["moved"] == 2
    assert [(each["name"], each["manual"]) for each in answer["kept"]][:2] == [
        ("Media", True),
        ("Network", True),
    ]
    shown = [(each["name"], [app["name"] for app in each["apps"]]) for each in lab.get()["sections"]]
    assert shown[:2] == [("Media", ["Films"]), ("Network", ["Printer"])]
    # One by one: back to the automatic sections.
    printer = next(app for app in answer["apps"] if app["name"] == "Printer")
    lab.post("/apps", {"key": printer["key"], "section": ""})
    assert lab.get()["sections"][1]["apps"] == [] and "Printer" in str(lab.names())
    # All at once, as the page's Undo does it.
    lab.post("/sections", {"sections": answer["undo"]["sections"]})
    lab.post("/apps", {"apps": answer["undo"]["apps"]})
    assert all(not each["manual"] for each in lab.get("/setup")["kept"])
    assert all("section" not in app["pinned"] for app in lab.get("/setup")["apps"])
