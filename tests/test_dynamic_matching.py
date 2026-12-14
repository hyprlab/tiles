"""Which entry of services.yaml a device found on the network is: shown once, as
the entry, by the name and icon it was given."""

from dynamic import devices, matching, network
from tests.test_dynamic_devices import FOUND, device, page


def entry(name, href="", icon="", source="services"):
    return {
        "key": f"s:{source}:{name}",
        "source": source,
        "name": name,
        "href": href,
        "icon": icon,
        "typed": "",
    }


def paired(entries, found=FOUND, told=None) -> dict[str, str]:
    """{device name: the name of the entry it is}."""
    made = [devices.as_app(each, "10.0.0.1") for each in found]
    known = [devices.known_as(each, app) for each, app in zip(found, made, strict=True)]
    return {made[n]["name"]: each["name"] for n, each in matching.pairs(entries, known, told).items()}


def test_of_the_entries_at_a_devices_address_the_one_at_its_own_page_is_it():
    entries = [
        entry("ntopng", "https://10.0.0.1:3000"),
        entry("pfsense", "https://10.0.0.1:8443", "pfsense.svg"),
        entry("Sonarr", "http://10.0.0.4:30027"),
        entry("Haswell", "https://10.0.0.4"),
        entry("Proxmox", "https://houston.home.lan:8006"),
    ]
    assert paired(entries) == {"pfSense": "pfsense", "Haswell": "Haswell", "Houston": "Proxmox"}


def test_an_app_at_a_devices_address_is_not_the_device():
    assert paired([entry("ntopng", "https://10.0.0.1:3000"), entry("Lidarr", "http://10.0.0.4:30014")]) == {}


def test_an_entry_with_no_address_is_known_by_its_name_or_a_word_no_other_has():
    entries = [
        entry("Skylab"),
        entry("AirPort Extreme Base Station", icon="apple.svg"),
        entry("Living Room Lights", "https://lights.example.com"),
        entry("Room Planner"),
    ]
    # "room" is in two entries, so it tells nothing; "lights" has an address of its own.
    assert paired(entries) == {"Skylab": "Skylab", "Kepler AirPort": "AirPort Extreme Base Station"}


def test_where_an_app_runs_is_not_what_it_is():
    found = [*FOUND, device("10.0.0.17", "dev-mint.home.lan"), device("10.0.0.32", "dev-box.home.lan")]
    entries = [entry("Portainer on Skylab", "https://10.0.0.9:9443"), entry("dev @ Houston")]
    assert paired(entries, found) == {}


def test_an_entry_at_another_address_is_never_the_device_even_by_name():
    assert paired([entry("Skylab", "http://10.0.0.99")]) == {}


def test_a_models_pairing_is_taken_when_nothing_says_otherwise():
    found = [
        device(f"10.0.0.{n}", f"{name}.home.lan") for n, name in ((17, "dev-mint"), (32, "dev-fedora-kde"))
    ]
    found += [device("10.0.0.35", "thinkpad-win.home.lan"), device("10.0.0.2", "houston.home.lan")]
    entries = [
        entry("dev-fedora @ Houston"),
        entry("Hyprlab @ Houston"),
        entry("Fedora Chat", "https://chat.fedoraproject.org"),
        entry("TS Pro Relay", "https://relay.example.com"),
        entry("Printer", "http://10.0.0.20"),
    ]
    assert paired(entries, found) == {}
    told = {
        "d:aa:10.0.0.32": "s:services:dev-fedora @ Houston",
        "d:aa:10.0.0.35": "s:services:TS Pro Relay",
        "d:aa:10.0.0.2": "s:services:Hyprlab @ Houston",
    }
    # Nothing in common but where it runs: a mistake.
    assert paired(entries, found, told) == {"Dev-fedora-kde": "dev-fedora @ Houston"}
    assert paired(entries, found, {"d:aa:10.0.0.35": "s:services:Printer"}) == {}


def test_an_entry_that_is_a_device_learns_from_it_and_the_device_is_not_shown():
    kept = {network.key_of(each): {"device": each, "router": "10.0.0.1", "up": True} for each in FOUND}
    router = entry("Router", "", "mdi-router")
    router["name"], router["slugs"] = "pfSense", ["pfsense"]
    printer = {**entry("Office printer", "http://10.0.0.20"), "category": "productivity", "typed": "words"}
    shown = devices.shown(kept, "everything", [router, printer], set())
    assert {"pfSense", "Canon MF220"}.isdisjoint(app["name"] for app in shown)
    assert router["href"] == "https://10.0.0.1:8443" and router["icon"] == "mdi-router"
    assert (router["ip"], router["level"], router["category"]) == ("10.0.0.1", "infrastructure", "network")
    assert printer["name"] == "Office printer" and printer["category"] == "devices"


def test_an_entry_with_no_icon_takes_the_devices_logo():
    proxmox = page(8006, "pve - Proxmox Virtual Environment")
    found = [device("10.0.0.2", "houston.home.lan", ports=[8006], web=[proxmox])]
    kept = {network.key_of(each): {"device": each, "router": "", "up": True} for each in found}
    houston = {**entry("Houston", "https://10.0.0.2:8006"), "slugs": ["houston"]}
    devices.shown(kept, "everything", [houston], set())
    assert houston["slugs"] == ["houston", "proxmox"]
