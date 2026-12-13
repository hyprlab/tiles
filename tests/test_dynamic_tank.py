"""The holding tank: what is done by itself, what waits, and what is never done
without being told."""

import pytest

from dynamic.tank import DAY, MINUTE, Tank
from dynamic.tank_words import described

OPTIONS = {"additions": "auto", "changes": "auto", "missing_minutes": 10, "stopped_days": 7, "quiet_days": 3}
MACHINES = {"m1": {"id": "m1", "name": "nas"}}


def app(name, href="http://10.0.0.5:80", background=False, **more):
    found = {"key": f"c:m1:{name.lower()}", "source": "container", "machine": "m1", "container": name.lower()}
    found.update(image=name.lower(), stack="", name=name, href=href, icon="", description="", category="")
    return {
        **found,
        "slugs": [],
        "names": [],
        "background": background,
        "port": 80,
        "ports": [80],
        "hint": "",
        **more,
    }


class World:
    """The machines as they are said to be, a round at a time."""

    def __init__(self, **options):
        self.known, self.items, self.options, self.now = {}, [], {**OPTIONS, **options}, 1000.0

    def round(self, *found, stopped=(), answered=("m1",), baseline=(), later=MINUTE):
        self.now += later
        tank = Tank(self.known, self.items, self.options, self.now)
        running = {each["key"]: each["name"] not in stopped for each in found}
        tank.containers({each["key"]: each for each in found}, running, set(answered), MACHINES, baseline)
        return tank

    def decide(self, kind, action):
        item = next(i for i in self.items if i["kind"] == kind and i["status"] == "waiting")
        return Tank(self.known, self.items, self.options, self.now).decide(item["id"], action)

    def gone(self):
        """Nothing is there, and has not been for longer than is waited."""
        self.round()
        return self.round(later=11 * MINUTE)

    def waiting(self):
        return [(item["kind"], item["name"]) for item in self.items if item["status"] == "waiting"]

    def done(self):
        return [
            (item["kind"], item["name"], item["outcome"]) for item in self.items if item["status"] == "done"
        ]


def test_what_is_there_at_the_start_is_not_news():
    world = World()
    world.round(app("Plex"), app("Redis", background=True), baseline={"m1"})
    assert world.items == [] and set(world.known) == {"c:m1:plex", "c:m1:redis"}


def test_a_new_app_is_added_and_written_down():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    tank = world.round(app("Plex"), app("Sonarr"), app("Redis", background=True))
    assert world.done() == [("added", "Sonarr", "added")] and tank.fresh == []
    assert "held" not in world.known["c:m1:sonarr"]


def test_a_new_app_can_be_held_until_someone_says():
    world = World(additions="ask")
    world.round(baseline={"m1"})
    tank = world.round(app("Sonarr"))
    assert world.waiting() == [("new", "Sonarr")] and world.known["c:m1:sonarr"]["held"] is True
    assert [item["kind"] for item in tank.fresh] == ["new"]
    assert world.decide("new", "add")["effect"] is None and "held" not in world.known["c:m1:sonarr"]
    world.round(app("Sonarr"), app("Radarr"))
    assert world.decide("new", "hide")["effect"] == "hide"
    # One that was never let in leaves nothing behind when it goes.
    world.round(app("Sonarr"), app("Radarr"), app("Lidarr"))
    world.round(app("Sonarr"), app("Radarr"))
    world.round(app("Sonarr"), app("Radarr"), later=11 * MINUTE)
    assert world.waiting() == [] and "c:m1:lidarr" not in world.known


def test_a_changed_address_is_followed_and_written_down():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    world.round(app("Plex", href="http://10.0.0.5:8080", image="plex:2"))
    assert world.known["c:m1:plex"]["app"]["href"] == "http://10.0.0.5:8080"
    assert world.known["c:m1:plex"]["app"]["image"] == "plex:2"
    (item,) = world.items
    assert (item["was"], item["now"]) == ({"href": "http://10.0.0.5:80"}, {"href": "http://10.0.0.5:8080"})
    assert "Address: http://10.0.0.5:80 is now http://10.0.0.5:8080" in described(item)["text"]


def test_a_change_can_wait_to_be_agreed_to():
    world = World(changes="ask")
    world.round(app("Plex"), baseline={"m1"})
    moved = app("Plex", href="http://10.0.0.5:8080")
    world.round(moved)
    world.round(moved)
    assert world.waiting() == [("changed", "Plex")] and world.known["c:m1:plex"]["app"]["href"].endswith(
        ":80"
    )
    world.decide("changed", "keep")
    world.round(moved)
    assert world.waiting() == [] and world.known["c:m1:plex"]["app"]["href"].endswith(":80")
    world.round(app("Plex", href="http://10.0.0.5:9090"))
    world.decide("changed", "use")
    assert world.known["c:m1:plex"]["app"]["href"].endswith(":9090")
    # Back as it was before anyone answered: nothing is left to ask.
    world.round(app("Plex", href="http://10.0.0.5:1"))
    world.round(app("Plex", href="http://10.0.0.5:9090"))
    assert world.waiting() == []


def test_nothing_is_removed_without_being_told():
    world = World()
    world.round(app("Plex"), app("Redis", background=True), baseline={"m1"})
    world.round()
    assert world.waiting() == [] and "gone" in world.known["c:m1:plex"]
    world.round(later=11 * MINUTE)
    assert world.waiting() == [("missing", "Plex")] and "c:m1:redis" not in world.known
    world.round(later=DAY)
    assert world.waiting() == [("missing", "Plex")] and "c:m1:plex" in world.known
    assert world.decide("missing", "remove")["effect"] == "forget" and world.known == {}


def test_what_comes_back_answers_for_itself():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    world.gone()
    world.round(app("Plex"))
    assert world.waiting() == [] and world.done() == [("missing", "Plex", "back")]
    assert "gone" not in world.known["c:m1:plex"]


def test_kept_is_not_asked_about_again_until_it_happens_again():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    world.gone()
    world.decide("missing", "keep")
    world.round(later=DAY)
    assert world.waiting() == [] and "c:m1:plex" in world.known
    world.round(app("Plex"))
    world.gone()
    assert world.waiting() == [("missing", "Plex")]


def test_a_machine_that_is_silent_loses_nothing():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    tank = world.round(answered=(), later=DAY)
    tank.machines({"m1": {"name": "nas", "ok": False}})
    assert world.waiting() == [] and "gone" not in world.known["c:m1:plex"]
    world.now += 11 * MINUTE
    tank = Tank(world.known, world.items, world.options, world.now)
    tank.machines({"m1": {"name": "nas", "ok": False}})
    assert world.waiting() == [("machine", "nas")]
    tank.machines({"m1": {"name": "nas", "ok": True}})
    assert world.waiting() == [] and "m:m1" not in world.known


def test_stopped_for_days_is_asked_about_and_keeps_what_it_was():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    world.round(app("Plex", href="", background=True, ports=[]), stopped=("Plex",))
    assert world.known["c:m1:plex"]["app"]["href"] == "http://10.0.0.5:80" and world.items == []
    world.round(app("Plex", href="", background=True), stopped=("Plex",), later=8 * DAY)
    assert world.waiting() == [("stopped", "Plex")]
    assert described(world.items[0])["title"] == "Plex has been stopped for 7 days"
    assert world.decide("stopped", "remove")["effect"] == "hide" and "c:m1:plex" in world.known


def test_a_removed_machine_takes_its_apps_with_it():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    world.gone()
    tank = Tank(world.known, world.items, world.options, world.now)
    tank.containers({}, {}, set(), {})
    assert world.known == {} and world.waiting() == []


def test_an_address_in_the_file_that_went_out_of_date():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    static = {"kind": "services", "group": "Media", "name": "Films"}
    wrong = {
        **app("Plex"),
        "name": "Films",
        "href": "http://10.0.0.5:1",
        "fix": "http://10.0.0.5:80",
        "static": static,
    }
    tank = Tank(world.known, world.items, world.options, world.now)
    tank.addresses([wrong])
    tank.addresses([wrong])
    assert world.waiting() == [("fix", "Films")]
    told = described(world.items[0])
    assert (
        told["now"] == "http://10.0.0.5:80" and told["static"] == static and "services.yaml" in told["text"]
    )
    world.decide("fix", "keep")
    tank.addresses([wrong])
    assert world.waiting() == []
    # Put right in the file, which is written a moment later: not asked again meanwhile.
    tank.addresses([{**wrong, "fix": "http://10.0.0.5:82"}])
    world.decide("fix", "fix")
    tank.addresses([{**wrong, "fix": "http://10.0.0.5:82"}])
    assert world.waiting() == []
    tank.addresses([{**wrong, "fix": "http://10.0.0.5:81"}])
    tank.addresses([{**wrong, "fix": ""}])
    assert world.waiting() == []


def test_a_service_that_stops_answering_is_asked_about():
    world = World()
    printer = {"key": "s:services:Printer", "source": "services", "group": "Network", "name": "Printer"}
    entries = {printer["key"]: {**printer, "href": "http://printer.lan"}}

    def ask(up, later):
        world.now += later
        Tank(world.known, world.items, world.options, world.now).links(entries, {printer["key"]: up})

    ask(True, 0)
    assert world.known == {}
    ask(False, 0)
    ask(False, 2 * DAY)
    assert world.waiting() == []
    ask(False, 2 * DAY)
    assert world.waiting() == [("quiet", "Printer")]
    told = described(world.items[0])
    assert told["file"] == "services.yaml" and [a["id"] for a in told["actions"]] == ["remove", "keep"]
    ask(True, MINUTE)
    assert world.waiting() == [] and world.known == {}
    ask(False, 0)
    Tank(world.known, world.items, world.options, world.now).links({}, {})
    assert world.known == {}


def test_a_decision_is_made_once_and_only_as_offered():
    world = World()
    world.round(app("Plex"), baseline={"m1"})
    world.gone()
    ident = world.items[0]["id"]
    tank = Tank(world.known, world.items, world.options, world.now)
    with pytest.raises(ValueError):
        tank.decide(ident, "use")
    tank.decide(ident, "keep")
    with pytest.raises(ValueError):
        tank.decide(ident, "keep")
    assert (
        described(world.items[0])["outcome"] == "Kept as it was"
        and described(world.items[0])["actions"] == []
    )
