"""The devices on the network: what they announce, what each is taken to be, and
how they come onto the dashboard."""

import struct

from dynamic import announce, devices, discover, network


def _name(name: str) -> bytes:
    return b"".join(bytes([len(part)]) + part.encode() for part in name.split(".")) + b"\0"


def _record(name: bytes, kind: int, data: bytes) -> bytes:
    return name + struct.pack(">HHIH", kind, 1, 120, len(data)) + data


def answer() -> bytes:
    """An mDNS answer as a printer gives it, its own name once and pointed back to."""
    instance = _name("Canon MF220._ipp._tcp.local")
    head = struct.pack(">HHHHHH", 0, 0x8400, 0, 4, 0, 0)
    ptr = _record(_name("_ipp._tcp.local"), announce.PTR, instance)
    at = len(head) + len(ptr) - len(instance)  # where the instance's name begins
    pointer = struct.pack(">H", 0xC000 | at)
    txt = b"".join(bytes([len(each)]) + each for each in (b"ty=Canon MF220 Series", b"UUID=secret"))
    return (
        head
        + ptr
        + _record(pointer, announce.TXT, txt)
        + _record(pointer, announce.SRV, struct.pack(">HHH", 0, 0, 631) + _name("Canon-MF220.local"))
        + _record(_name("Canon-MF220.local"), announce.A, bytes([10, 0, 0, 20]))
    )


def test_what_a_device_announces_is_read_and_nothing_more():
    said = announce.heard([("10.0.0.20", answer()), ("10.0.0.9", b"not dns")])
    assert said["10.0.0.20"] == {
        "services": ["ipp"],
        "names": ["Canon MF220"],
        "host": "Canon-MF220",
        "txt": {"ty": "Canon MF220 Series"},
        "ports": {"ipp": 631},
    }
    assert said["10.0.0.9"]["services"] == []
    looping = struct.pack(">HHHHHH", 0, 0, 0, 1, 0, 0) + struct.pack(">H", 0xC00C)
    assert announce.records(looping) == []


def test_a_upnp_description_is_read_unless_it_declares_entities():
    xml = b"""<root xmlns="urn:schemas-upnp-org:device-1-0"><device><friendlyName>Yamaha Receiver</friendlyName>
      <manufacturer>Yamaha</manufacturer><modelName>RX-V675</modelName></device></root>"""
    said = announce.described(xml)
    assert (said["friendlyName"], said["modelName"]) == ("Yamaha Receiver", "RX-V675")
    assert announce.described(b'<!DOCTYPE x [<!ENTITY a "aaaa">]><root/>') == {}
    found = announce.replies(
        [("10.0.0.46", b"HTTP/1.1 200 OK\r\nSERVER: KnOS/3.2\r\nLOCATION: http://10.0.0.46/d.xml\r\n\r\n")]
    )
    assert found == {"10.0.0.46": {"server": "KnOS/3.2", "location": "http://10.0.0.46/d.xml"}}


def test_the_neighbors_are_those_on_the_network_not_in_docker(tmp_path):
    arp = tmp_path / "arp"
    arp.write_text(
        "IP address HW type Flags HW address Mask Device\n"
        "10.0.0.1 0x1 0x2 a0:36:9f:7c:80:9e * ens18\n"
        "10.0.0.13 0x1 0x0 00:00:00:00:00:00 * ens18\n"
        "172.17.0.6 0x1 0x2 66:3c:d6:5d:95:59 * docker0\n"
        "192.168.16.2 0x1 0x2 2e:7d:0d:54:24:29 * br-6bf252f4f218\n"
    )
    route = tmp_path / "route"
    route.write_text(
        "Iface Destination Gateway Flags\ndocker0 00000000 010011AC 0003\nens18 00000000 0100000A 0003\n"
    )
    assert discover.neighbors(str(arp)) == {"10.0.0.1": "a0:36:9f:7c:80:9e"}
    assert discover.gateway(str(route)) == "10.0.0.1"


def test_the_network_is_the_one_beside_the_way_out(tmp_path):
    route = tmp_path / "route"
    head = "Iface Destination Gateway Flags RefCnt Use Metric Mask MTU Window IRTT\n"
    route.write_text(
        head
        + "ens18 00000000 0101000A 0003 0 0 0 00000000 0 0 0\n"
        + "docker0 000011AC 00000000 0001 0 0 0 0000FFFF 0 0 0\n"
        + "ens18 0001000A 00000000 0001 0 0 0 00FFFFFF 0 0 0\n"
    )
    assert discover.subnet(str(route)) == "10.0.1.0/24"
    assert discover.subnet(str(tmp_path / "none")) == ""


def device(ip, named="", services=(), names=(), txt=None, ssdp=None, ports=(), web=()):
    mdns = {"services": list(services), "names": list(names), "txt": txt or {}}
    return {
        "ip": ip,
        "mac": f"aa:{ip}",
        "named": named,
        "mdns": mdns,
        "ssdp": ssdp or {},
        "open": list(ports),
        "web": list(web),
    }


def page(port, title, scheme="https"):
    return {"port": port, "scheme": scheme, "title": title}


FOUND = [
    device("10.0.0.1", "pfSense.home.lan", ports=[8443, 22], web=[page(8443, "pfSense - Login")]),
    device(
        "10.0.0.2",
        "houston.home.lan",
        ports=[8006, 22],
        web=[page(8006, "pve - Proxmox Virtual Environment")],
    ),
    device("10.0.0.4", "haswell.home.lan", ["nut", "smb"], ["haswell"], ports=[443, 22], web=[page(443, "")]),
    device("10.0.0.9", "skylab.home.lan", ["cache"], ["Passim-8774"], ports=[22]),
    device(
        "10.0.0.20",
        "",
        ["ipp", "printer"],
        ["Canon MF220"],
        {"ty": "Canon MF220 Series"},
        web=[page(80, "Remote UI", "http")],
    ),
    device("10.0.0.24", "base.home.lan", ["airport"], ["Kepler AirPort"]),
    device(
        "10.0.0.25", "Asus_AP.home.lan", ["alexa"], ["RT-AC88U-6EF8"], ports=[80], web=[page(80, "", "http")]
    ),
    device("10.0.0.28", "re650.home.lan", ports=[80, 22], web=[page(80, "Opening...", "http")]),
    device(
        "10.0.0.38",
        "vizio.home.lan",
        ["airplay", "googlecast"],
        ["n/a", "VIZIO TV 1862"],
        web=[page(8443, "")],
    ),
    device(
        "10.0.0.67",
        "",
        ["airplay", "companion-link"],
        ["Living Room"],
        ports=[5000],
        web=[page(5000, "", "http")],
    ),
]


def test_each_device_is_taken_for_what_it_says_it_is():
    found = [devices.as_app(each, "10.0.0.1") for each in FOUND]
    assert [(app["name"], app["category"], app["level"]) for app in found] == [
        ("pfSense", "network", "infrastructure"),
        ("Houston", "servers", "infrastructure"),
        ("Haswell", "servers", "infrastructure"),
        ("Skylab", "servers", "infrastructure"),
        ("Canon MF220", "devices", "infrastructure"),
        ("Kepler AirPort", "network", "infrastructure"),
        ("Asus AP", "network", "infrastructure"),
        ("Re650", "network", "infrastructure"),
        ("VIZIO TV 1862", "devices", "endpoint"),
        ("Living Room", "devices", "endpoint"),
    ]
    assert [app["href"] for app in found[:3]] == [
        "https://10.0.0.1:8443",
        "https://10.0.0.2:8006",
        "https://10.0.0.4",
    ]
    # A TV's other ports are for its own apps, not a page to open.
    assert found[8]["href"] == found[9]["href"] == ""
    assert found[0]["slugs"][0] == "pfsense" and found[1]["slugs"][0] == "proxmox"


def test_a_name_is_what_a_device_is_not_what_it_asks():
    router = device("10.0.0.1", "_gateway", ports=[8443], web=[page(8443, "pfSense - Login")])
    printer = device("10.0.0.20", ports=[80], web=[page(80, "Remote UI: Login: MF220 Series", "http")])
    bulb = device("10.0.0.21", services=["hap"], names=["LIFX Color D178EA"])
    access = device("10.0.0.18", "AX1500-IoT.home.lan", ports=[80], web=[page(80, "", "http")])
    found = [devices.as_app(each, "10.0.0.1") for each in (router, printer, bulb, access)]
    assert [(app["name"], app["category"], app["level"]) for app in found] == [
        ("pfSense", "network", "infrastructure"),
        ("MF220 Series", "devices", "infrastructure"),
        ("LIFX Color D178EA", "home", "endpoint"),
        ("AX1500-IoT", "network", "infrastructure"),
    ]


def test_what_is_offered_depends_on_how_much_is_asked_for():
    kept = {network.key_of(each): {"device": each, "router": "10.0.0.1", "up": True} for each in FOUND}
    # Houston is a machine Tiles asks.
    found = {app["name"]: (app, known) for app, known in devices.found(kept, "infrastructure", {"10.0.0.2"})}
    assert "Houston" not in found and found["Canon MF220"][0]["background"] is False
    assert (
        found["Living Room"][0]["background"] is True and found["Living Room"][1]["key"] == "d:aa:10.0.0.67"
    )
    assert all(app["background"] for app, _ in devices.found(kept, "apps", set()))
    assert not any(app["background"] for app, _ in devices.found(kept, "everything", set()))


def test_devices_are_kept_until_long_unseen():
    found = {"m": {"ok": True, "error": "", "found": {"gateway": "10.0.0.1", "devices": FOUND[:2]}}}
    kept = network.kept({}, found, 1000.0)
    assert all(each["up"] for each in kept.values()) and len(kept) == 2
    later = network.kept(kept, {"m": {"ok": True, "error": "", "found": {"devices": FOUND[:1]}}}, 2000.0)
    assert [each["up"] for each in later.values()] == [True, False]
    assert network.kept(later, {}, 2000.0 + network.FORGET) == {}
    failed = {"m": {"ok": False, "error": "Nothing answers.", "found": None}}
    assert network.kept(kept, failed, 3000.0) == kept
    assert network.heard(failed) == {"m": {"ok": False, "error": "Nothing answers.", "count": 0}}


def test_a_network_named_by_one_machine_stays_when_another_names_none():
    one = {
        "ok": True,
        "error": "",
        "found": {"gateway": "10.0.0.1", "network": "10.0.0.0/24", "devices": FOUND[:1]},
    }
    older = {"ok": True, "error": "", "found": {"gateway": "10.0.0.1", "devices": FOUND[:1]}}
    kept = network.kept({}, {"a": one, "b": older}, 1000.0)
    assert [each["network"] for each in kept.values()] == ["10.0.0.0/24"]
