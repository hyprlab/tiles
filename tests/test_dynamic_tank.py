"""The bin: what is new waits to be placed, what an entry is waits when it goes
missing or stops, and nothing is taken out of the file without being told."""

import pytest

from dynamic.tank import DAY, MINUTE, Tank
from dynamic.tank_words import described

OPTIONS = {"missing_minutes": 10, "stopped_days": 7, "quiet_days": 3}
MACHINES = {"m1": {"id": "m1", "name": "nas"}}
FILMS = {
    "key": "s:services:Films",
    "group": "Media",
    "name": "Films",
    "href": "http://10.0.0.5:80",
    "icon": "",
}


def app(name, href="http://10.0.0.5:80", background=False, **more):
    found = {"key": f"c:m1:{name.lower()}", "source": "container", "machine": "m1", "container": name.lower()}
    found.update(image=name.lower(), stack="", name=name, href=href, icon="", description="", category="")
    return {**found, "slugs": [], "names": [], "background": background, "port": 80, "ports": [80], **more}


class World:
    """The machines as they are said to be, a round at a time. paired: the
    containers that are an entry, by name."""

    def __init__(self, **options):
        self.known, self.items, self.options, self.now = {}, [], {**OPTIONS, **options}, 1000.0

    def round(self, *found, stopped=(), answered=("m1",), later=MINUTE, paired=("Plex",)):
        self.now += later
        tank = self.tank()
        running = {each["key"]: each["name"] not in stopped for each in found}
        tank.containers({each["key"]: each for each in found}, running, set(answered), MACHINES)
        tank.watch({f"c:m1:{name.lower()}": FILMS for name in paired}, MACHINES)
        return tank

    def tank(self):
        return Tank(self.known, self.items, self.options, self.now)

    def decide(self, kind, action):
        item = next(i for i in self.items if i["kind"] == kind and i["status"] == "waiting")
        return self.tank().decide(item["id"], action)

    def waiting(self):
        return [(item["kind"], item["name"]) for item in self.items if item["status"] == "waiting"]


def test_something_new_waits_until_it_is_an_entry_unless_it_was_noticed():
    world = World()
    tank = world.tank()
    noticed = tank.unplaced([app("Plex"), app("Db", background=True)], {"c:m1:old"})
    assert world.waiting() == [("found", "Plex")] and noticed == {"c:m1:old", "c:m1:plex", "c:m1:db"}
    assert described(world.items[0])["title"] == "Plex was found on a machine"
    tank.unplaced([app("Plex")], noticed)
    assert len(world.items) == 1
    tank.unplaced([], noticed)
    assert world.waiting() == [] and world.items[0]["outcome"] == "gone"


def test_what_is_found_is_cleared_once_it_is_an_entry_waiting_or_done():
    world = World()
    tank = world.tank()
    noticed = tank.unplaced([app("Plex"), app("Sonarr")], set())
    tank.decide(world.items[1]["id"], "ignore")
    tank.unplaced([], noticed, {"c:m1:plex", "c:m1:sonarr"})
    assert world.items == []


def test_an_entrys_container_that_goes_missing_waits_and_comes_back_by_itself():
    world = World()
    world.round(app("Plex"))
    world.round()
    assert world.waiting() == [] and "gone" in world.known["c:m1:plex"]
    world.round(later=11 * MINUTE)
    assert world.waiting() == [("missing", "Films")]
    assert described(world.items[0])["title"] == "Films is gone from nas"
    world.round(app("Plex"))
    assert world.waiting() == [] and world.items[0]["outcome"] == "back"


def test_a_container_that_is_no_entry_is_forgotten_quietly():
    world = World()
    world.round(app("Mine"), paired=())
    world.round(paired=())
    world.round(later=11 * MINUTE, paired=())
    assert world.waiting() == [] and world.known == {}


def test_kept_is_not_asked_about_again_until_it_happens_again():
    world = World()
    world.round(app("Plex"))
    world.round()
    world.round(later=11 * MINUTE)
    world.decide("missing", "keep")
    world.round(later=DAY)
    assert world.waiting() == []
    world.round(app("Plex"))
    world.round()
    world.round(later=11 * MINUTE)
    assert world.waiting() == [("missing", "Films")]


def test_stopped_for_days_is_asked_about_and_keeps_what_it_was():
    world = World()
    world.round(app("Plex"))
    world.round(app("Plex", href="", ports=[]), stopped=("Plex",))
    assert world.known["c:m1:plex"]["app"]["href"] == "http://10.0.0.5:80" and world.items == []
    world.round(app("Plex", href=""), stopped=("Plex",), later=8 * DAY)
    assert world.waiting() == [("stopped", "Films")]
    assert described(world.items[0])["title"] == "Films has been stopped for 7 days"
    assert world.decide("stopped", "remove")["outcome"] == "remove"


def test_a_machine_that_is_silent_loses_nothing():
    world = World()
    world.round(app("Plex"))
    tank = world.round(answered=(), later=DAY)
    tank.machines({"m1": {"name": "nas", "ok": False}})
    assert world.waiting() == [] and "gone" not in world.known["c:m1:plex"]
    world.now += 11 * MINUTE
    world.tank().machines({"m1": {"name": "nas", "ok": False}})
    assert world.waiting() == [("machine", "nas")]
    world.tank().machines({"m1": {"name": "nas", "ok": True}})
    assert world.waiting() == [] and "m:m1" not in world.known


def test_a_removed_machine_takes_its_containers_with_it():
    world = World()
    world.round(app("Plex"))
    world.tank().containers({}, {}, set(), {})
    assert world.known == {} and world.waiting() == []


def test_a_change_offered_is_asked_once_and_one_kept_up_to_date_can_be_put_back():
    world = World()
    fix = {
        **FILMS,
        "found": "c:m1:plex",
        "was": {"href": "a"},
        "now": {"href": "b"},
        "static": {},
        "seen": {},
    }
    world.tank().offer([fix])
    world.tank().offer([fix])
    assert world.waiting() == [("fix", "Films")]
    assert described(world.items[0])["text"] == "Address: a is now b"
    world.tank().offer([])
    assert world.waiting() == []
    world.tank().updated(FILMS, "c:m1:plex", {"href": "a"}, {"href": "b"})
    told = described(world.items[-1])
    assert told["title"] == "Films was updated" and [a["id"] for a in told["actions"]] == ["undo"]
    assert world.tank().decide(told["id"], "undo")["outcome"] == "undone"
    with pytest.raises(ValueError):
        world.tank().decide(told["id"], "undo")


def test_a_service_that_stops_answering_is_asked_about():
    world = World()
    entries = {FILMS["key"]: FILMS}

    def ask(up, later):
        world.now += later
        world.tank().links(entries, {FILMS["key"]: up})

    ask(True, 0)
    assert world.known == {}
    ask(False, 0)
    ask(False, 2 * DAY)
    assert world.waiting() == []
    ask(False, 2 * DAY)
    assert world.waiting() == [("quiet", "Films")]
    told = described(world.items[0])
    assert told["static"]["key"] == FILMS["key"] and [a["id"] for a in told["actions"]] == ["remove", "keep"]
    ask(True, MINUTE)
    assert world.waiting() == [] and world.known == {}


def test_a_decision_is_made_once_and_only_as_offered():
    world = World()
    world.round(app("Plex"))
    world.round()
    world.round(later=11 * MINUTE)
    ident = world.items[0]["id"]
    with pytest.raises(ValueError):
        world.tank().decide(ident, "use")
    world.tank().decide(ident, "keep")
    with pytest.raises(ValueError):
        world.tank().decide(ident, "keep")
    assert (
        described(world.items[0])["outcome"] == "Kept as it was"
        and described(world.items[0])["actions"] == []
    )


def test_what_an_earlier_bin_held_is_let_go():
    world = World()
    world.items.append(
        {"id": "x", "kind": "added", "key": "c:m1:old", "name": "Old", "status": "done", "at": 1.0}
    )
    world.tank()
    assert world.items == []
