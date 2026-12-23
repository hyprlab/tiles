"""Two entries of one name, told apart by their order in services.yaml: a link stays
with the entry it was made to when they change places. And the machine Tiles is on,
known by its IP address when its apps are opened at a name."""

import pytest

from dynamic import apps, devices, discover, inventory, machines
from tests.dynamic_lab import listed

HERE = {"id": "local", "name": "This machine", "address": "lab.example.com", "ip": "10.0.0.9"}
FIRST, SECOND = "s:services:Logbook", "s:services:Logbook#2"
KEY = "c:local:logbook"


def yaml_of(*hrefs):
    groups = [f'- G{n}:\n    - Logbook: {{href: "{href}"}}\n' for n, href in enumerate(hrefs)]
    return "---\n" + "".join(groups)


def entry(key, href):
    return {"key": key, "name": "Logbook", "group": "G", "href": href, "container": "", "slugs": ["logbook"]}


def logbook(machine=HERE):
    found = listed("logbook", "acme/logbook", 5012)
    return apps.from_container(machine, found, f"c:{machine['id']}:logbook")


def linked_to(hrefs, link):
    entries = [entry(key, href) for key, href in zip((FIRST, SECOND), hrefs, strict=False)]
    paired = inventory.pair(entries, [logbook()], [], {KEY: link}, {"local": HERE})
    return next((row["entry"]["key"] for row in paired.rows if row["found"]), None)


@pytest.fixture
def here(lab, monkeypatch):
    """The machine Tiles is on, its apps opened at a proxy's name."""
    monkeypatch.setattr(discover, "own_ip", lambda: "10.0.0.9")
    monkeypatch.setattr(type(lab.dyn.docker), "available", True)
    lab.running = [listed("logbook", "acme/logbook", 5012)]
    assert lab.post("/machines", {"id": "local", "address": "lab.example.com"}).status_code == 200
    return lab


@pytest.mark.parametrize("mine", ["http://10.0.0.9:5012", "https://log.example.com"])
def test_a_link_stays_with_its_entry_when_two_of_a_name_change_places(here, config, mine):
    other = "http://10.0.0.23:5001"
    file = config / "services.yaml"
    file.write_text(yaml_of(other, mine))
    here.round()
    assert here.post("/placed", {"entry": SECOND, "key": KEY}).status_code == 200
    for hrefs in ((mine, other), (other, mine), (mine,)):
        file.write_text(yaml_of(*hrefs))
        here.round()
        found = {each["key"]: each["found"] for each in here.get()["entries"]}
        assert [key for key, each in found.items() if each] == [(FIRST, SECOND)[hrefs.index(mine)]]
        assert file.read_text() == yaml_of(*hrefs)


def test_a_link_from_before_addresses_were_kept_finds_its_own_entry():
    mine, other = "http://10.0.0.9:5012", "http://10.0.0.23:5001"
    assert linked_to([mine, other], {"entry": SECOND}) == FIRST
    # Behind a name of its own, the entry it was put in may well be the one meant.
    assert linked_to([mine, "https://log.example.com"], {"entry": SECOND}) == SECOND
    # Matched by hand with its address left as it was, it is that one.
    assert linked_to([mine, other], {"entry": SECOND, "at": other}) == SECOND
    # Its address changed in the file, with no other at the one it had.
    assert linked_to([mine, "http://10.0.0.23:9"], {"entry": SECOND, "at": other}) == SECOND


def test_this_machine_is_known_by_its_ip_address_too(here, config):
    (config / "services.yaml").write_text(yaml_of("http://10.0.0.9:5012"))
    here.round()
    said = here.get("/setup")
    assert (said["ip"], said["machines"][0]["ip"]) == ("10.0.0.9", "10.0.0.9")
    found = said["entries"][0]["found"]
    assert (found["key"], found["published"]) == (KEY, 5012)


def test_opening_its_apps_at_its_ip_address_keeps_the_rest(here):
    here.post("/machines", {"id": "local", "discover": False})
    said = here.post("/machines", {"id": "local", "address": "10.0.0.9"}).get_json()
    assert [each["address"] for each in said["machines"]] == ["10.0.0.9"]
    assert [each["href"] for each in said["unplaced"]] == ["http://10.0.0.9:5012"]


def test_where_a_machines_ip_address_is_known_from(monkeypatch):
    monkeypatch.setattr(discover, "own_ip", lambda: "10.0.0.9")
    asked = {"id": "m1", "url": "https://10.0.0.5:5599"}
    assert machines.ip_of({**asked, "address": "nas.lan"}) == "10.0.0.5"
    assert machines.ip_of({**asked, "address": "10.0.0.6"}) == "10.0.0.6"
    assert machines.ip_of({**asked, "address": "nas.lan", "proxy": True}) == ""
    assert machines.ip_of({"id": "m1", "url": "https://nas.lan:5599", "address": "nas.lan"}) == ""


def test_inside_a_bridge_this_machines_address_is_not_known(monkeypatch):
    monkeypatch.setattr(discover, "on_the_network", lambda: False)
    assert discover.own_ip() == ""


def test_a_new_port_keeps_what_the_entry_calls_the_machine():
    old = entry(FIRST, "http://10.0.0.9:5000/cars")
    assert apps.moved(old, logbook(), {"local": HERE}) == "http://10.0.0.9:5012"


def test_a_machine_tiles_asks_is_no_device_to_offer_but_stays_the_entry_it_is():
    device = {"ip": "10.0.0.5", "mac": "aa:bb:cc:dd:ee:ff", "named": "nas.lan", "web": [], "open": []}
    kept = {"d:aa:bb:cc:dd:ee:ff": {"device": device}}
    links = {"d:aa:bb:cc:dd:ee:ff": {"entry": FIRST}}
    linked = inventory.linked_keys(links, [entry(FIRST, "")])
    assert devices.found(kept, "infrastructure", {"10.0.0.5"}) == []
    assert len(devices.found(kept, "infrastructure", {"10.0.0.5"}, linked)) == 1
    assert inventory.linked_keys(links, []) == set()
