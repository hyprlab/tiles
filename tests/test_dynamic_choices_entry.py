"""Three choices about an entry that is a container or device, each its own:
whether the dashboard shows its state, whether Notifications tells you about it,
and whether it follows what it is, which needs its notifications on."""

from dynamic import machines
from tests.dynamic_lab import SERVICES, listed
from tests.test_dynamic_devices import device, page

FILMS = "s:services:Films"
PRINTER = "s:services:Office printer"


def choose(lab, choice, on, entry=FILMS):
    return lab.post(f"/{choice}", {"entry": entry, choice: on})


def gone(lab):
    lab.running = [each for each in lab.running if each["name"] != "plex"]
    lab.round()
    lab.round(later=11 * 60)


def test_showing_its_state_is_its_own_choice(lab, nas):
    assert lab.entries()["Films"]["show"] is True
    assert choose(lab, "show", False).status_code == 200
    films = lab.entries()["Films"]
    # Still known, and still told of: only the dashboard leaves it out.
    assert films["show"] is False and films["notify"] is True and films["state"]["text"] == "Running"
    gone(lab)
    assert [item["title"] for item in lab.get("/tank")["waiting"]] == ["Films is gone from nas"]


def test_with_notifications_off_its_going_missing_is_not_told(lab, nas):
    choose(lab, "notify", False)
    gone(lab)
    assert lab.get("/tank")["waiting"] == []
    assert lab.entries()["Films"]["show"] is True
    choose(lab, "notify", True)
    lab.round()
    assert [item["title"] for item in lab.get("/tank")["waiting"]] == ["Films is gone from nas"]


def test_turning_notifications_off_takes_away_what_waits(lab, nas):
    gone(lab)
    assert len(lab.get("/tank")["waiting"]) == 1
    choose(lab, "notify", False)
    lab.round()
    assert lab.get("/tank")["waiting"] == []


def moves(lab):
    lab.round()
    lab.running = [listed("plex", "plex", 32401), *lab.running[1:]]
    lab.round()
    return [item["title"] for item in lab.get("/tank")["waiting"]]


def test_a_move_is_offered_only_with_notifications_on(lab, nas):
    choose(lab, "notify", False)
    assert moves(lab) == []
    choose(lab, "notify", True)
    lab.round()
    assert lab.get("/tank")["waiting"][0]["title"] == "Films has changed"


def test_following_it_needs_its_notifications(lab, nas):
    lab.post("/options", {"follow": True})
    choose(lab, "notify", False)
    choose(lab, "keep", True)
    films = lab.entries()["Films"]
    assert films["keep"] is True and films["notify"] is True
    answer = choose(lab, "notify", False)
    assert answer.status_code == 400 and "Follow it when it moves is on" in answer.get_json()["error"]
    choose(lab, "keep", False)
    assert choose(lab, "notify", False).status_code == 200


def test_its_notifications_are_its_own_while_nothing_is_updated_automatically(lab, nas):
    choose(lab, "keep", True)
    assert choose(lab, "notify", False).status_code == 200
    assert lab.entries()["Films"]["notify"] is False


def test_the_choices_stay_when_it_follows_its_container(lab, nas):
    choose(lab, "show", False)
    choose(lab, "keep", True)
    lab.round()
    films = lab.entries()["Films"]
    assert films["show"] is False and films["keep"] is True


def test_an_entry_that_is_nothing_found_has_no_such_choices(lab, nas):
    assert choose(lab, "show", False, "s:services:Printer").status_code == 400


# ————— A device —————


def _the_printer() -> dict:
    return device("10.0.0.20", "", ["ipp"], ["Canon MF220"], web=[page(80, "Remote UI", "http")])


def _printer(lab, nas, config, monkeypatch) -> dict:
    """An entry that is a printer on the network; what the machine sees, to change."""
    (config / "services.yaml").write_text(SERVICES + '    - Office printer: {href: "http://10.0.0.20/ui"}\n')
    said = {"gateway": "10.0.0.1", "network": "10.0.0.0/24", "devices": [_the_printer()]}
    monkeypatch.setattr(machines, "discover", lambda machine, docker: said)
    lab.post("/machines", {"id": nas["machines"][0]["id"], "discover": True})
    assert lab.entries()["Office printer"]["found"]["name"] == "Canon MF220"
    return said


def _unseen(lab) -> list:
    return [item for item in lab.get("/tank")["waiting"] if item["key"].startswith("d:")]


def _not_seen_for_a_day(lab, said):
    said["devices"] = []
    lab.round(later=601)
    assert _unseen(lab) == []
    lab.round(later=24 * 3600)


def test_a_device_not_seen_for_a_day_is_told_and_back_settles_it(lab, nas, config, monkeypatch):
    said = _printer(lab, nas, config, monkeypatch)
    _not_seen_for_a_day(lab, said)
    (item,) = _unseen(lab)
    assert item["title"] == "Office printer hasn't been seen for 24 hours"
    assert "It wasn't on 10.0.0.0/24" in item["text"]
    said["devices"] = [_the_printer()]
    lab.round(later=601)
    assert _unseen(lab) == [] and lab.get("/tank")["done"][0]["outcome"] == "Sorted itself out"


def test_with_notifications_off_a_device_not_seen_is_not_told(lab, nas, config, monkeypatch):
    said = _printer(lab, nas, config, monkeypatch)
    _not_seen_for_a_day(lab, said)
    assert len(_unseen(lab)) == 1
    assert choose(lab, "notify", False, PRINTER).status_code == 200
    lab.round()
    assert _unseen(lab) == []
