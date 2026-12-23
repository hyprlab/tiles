"""An entry matched by hand to something else, or to what was another entry's."""

FILMS, PRINTER = "s:services:Films", "s:services:Printer"


def key_of(lab, name):
    said = lab.get("/setup")
    everything = [*said["unplaced"], *(each["found"] for each in said["entries"] if each["found"])]
    return next(app["key"] for app in everything if app["container"] == name)


def now(lab):
    return {each["name"]: (each["found"] or {}).get("container") for each in lab.get()["entries"]}


def test_a_new_match_takes_the_place_of_the_old_and_keeps_what_was_chosen(lab, nas):
    lab.post("/keep", {"entry": FILMS, "keep": False})
    lab.post("/notify", {"entry": FILMS, "notify": False})
    lab.post("/show", {"entry": FILMS, "show": False})
    assert lab.post("/placed", {"entry": FILMS, "key": key_of(lab, "mine")}).status_code == 200
    # It stays so: what it was is at its address, and still isn't taken to be it.
    for _ in range(2):
        assert now(lab) == {"Films": "mine", "Printer": None}
        lab.round()
    films = lab.entries()["Films"]
    assert (films["keep"], films["notify"], films["show"]) == (False, False, False)
    assert "Plex" in lab.unplaced()
    # And back again.
    lab.post("/placed", {"entry": FILMS, "key": key_of(lab, "plex")})
    lab.round()
    assert now(lab)["Films"] == "plex" and lab.entries()["Films"]["keep"] is False


def test_what_was_another_entrys_is_moved(lab, nas):
    lab.post("/placed", {"entry": PRINTER, "key": key_of(lab, "plex")})
    lab.round()
    assert now(lab) == {"Films": None, "Printer": "plex"}
    # One that was nothing is kept up to date, as any matched by hand.
    assert lab.entries()["Printer"]["keep"] is True


def test_an_entry_for_what_another_is_only_when_asked_for(lab, nas):
    key = key_of(lab, "plex")
    assert lab.post("/place", {"key": key}).status_code == 400
    assert lab.post("/place", {"key": key, "again": True}).get_json()["name"] == "Plex"
