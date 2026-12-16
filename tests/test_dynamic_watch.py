"""Whether Tiles watches an entry's container: shows how it is doing on the
dashboard and tells you when it stops or goes missing, or neither. A choice of
its own, apart from Ping and the site monitor."""

FILMS = "s:services:Films"


def watch(lab, on):
    assert lab.post("/watch", {"entry": FILMS, "watch": on}).status_code == 200


def test_it_is_watched_until_turned_off(lab, nas):
    assert lab.entries()["Films"]["watch"] is True
    watch(lab, False)
    films = lab.entries()["Films"]
    # Its state is still known; the dashboard leaves it out.
    assert films["watch"] is False and films["state"] == {"up": True, "text": "Running"}
    watch(lab, True)
    assert lab.entries()["Films"]["watch"] is True


def test_unwatched_its_going_missing_is_not_told(lab, nas):
    watch(lab, False)
    lab.running = [each for each in lab.running if each["name"] != "plex"]
    lab.round()
    lab.round(later=11 * 60)
    assert lab.get("/tank")["waiting"] == []
    # Watched again, it is told at the next round.
    watch(lab, True)
    lab.round()
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Films is gone from nas"


def test_turning_it_off_takes_away_what_waits_about_it(lab, nas):
    lab.running = [each for each in lab.running if each["name"] != "plex"]
    lab.round()
    lab.round(later=11 * 60)
    assert len(lab.get("/tank")["waiting"]) == 1
    watch(lab, False)
    lab.round()
    assert lab.get("/tank")["waiting"] == []


def test_it_stays_with_the_entry_when_it_follows_its_container(lab, nas):
    watch(lab, False)
    lab.post("/keep", {"entry": FILMS, "keep": True})
    lab.round()
    films = lab.entries()["Films"]
    assert films["watch"] is False and films["keep"] is True


def test_an_entry_that_is_nothing_found_has_nothing_to_watch(lab, nas):
    answer = lab.post("/watch", {"entry": "s:services:Printer", "watch": False})
    assert answer.status_code == 400
