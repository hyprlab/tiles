"""Which entry of services.yaml a device found on the network is: shown once, as
the entry, by the name and icon it was given."""

from dynamic import devices, matching
from tests.test_dynamic_devices import FOUND, device


def entry(name, href="", icon="", source="services"):
    return {
        "key": f"s:{source}:{name}",
        "source": source,
        "name": name,
        "href": href,
        "icon": icon,
        "typed": "",
    }


def paired(entries, found=FOUND, refused=frozenset()) -> dict[str, str]:
    """{device name: the name of the entry it is}."""
    made = [devices.as_app(each, "10.0.0.1") for each in found]
    known = [devices.known_as(each, app) for each, app in zip(found, made, strict=True)]
    names = {app["key"]: app["name"] for app in made}
    by_key = {each["key"]: each["name"] for each in entries}
    return {names[device]: by_key[entry] for entry, device in matching.pairs(entries, known, refused).items()}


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


def test_a_pair_said_not_to_be_one_is_not_made():
    entries = [entry("Skylab")]
    assert paired(entries) == {"Skylab": "Skylab"}
    assert paired(entries, refused={("s:services:Skylab", "d:aa:10.0.0.9")}) == {}
