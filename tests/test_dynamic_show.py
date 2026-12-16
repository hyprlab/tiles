"""Whether the dashboard shows how an entry's container is doing: a choice of its
own, apart from Ping and the HTTP monitor. The container is watched either way."""

FILMS = "s:services:Films"


def test_the_state_is_shown_until_turned_off(lab, nas):
    assert lab.entries()["Films"]["show"] is True
    assert lab.post("/show", {"entry": FILMS, "show": False}).status_code == 200
    films = lab.entries()["Films"]
    # Still watched: its state is known, and only not shown.
    assert films["show"] is False and films["state"] == {"up": True, "text": "Running"}
    lab.post("/show", {"entry": FILMS, "show": True})
    assert lab.entries()["Films"]["show"] is True


def test_it_stays_with_the_entry_when_it_follows_its_container(lab, nas):
    lab.post("/show", {"entry": FILMS, "show": False})
    lab.post("/keep", {"entry": FILMS, "keep": True})
    lab.round()
    films = lab.entries()["Films"]
    assert films["show"] is False and films["keep"] is True


def test_an_entry_that_is_nothing_found_has_no_state_to_show(lab, nas):
    answer = lab.post("/show", {"entry": "s:services:Printer", "show": False})
    assert answer.status_code == 400
