"""The devices on the network, from the page's side: what is offered, which entry
of services.yaml each is, and an entry that follows a device to a new address."""

from dynamic import machines
from tests.dynamic_lab import SERVICES
from tests.test_dynamic_devices import FOUND, device, page


def _looking(lab, nas, monkeypatch, found):
    monkeypatch.setattr(
        machines, "discover", lambda machine, docker: {"gateway": "10.0.0.1", "devices": found}
    )
    assert lab.post("/machines", {"id": nas["machines"][0]["id"], "discover": True}).status_code == 200


def test_a_machine_that_looks_around_offers_its_networks_devices(lab, nas, monkeypatch):
    _looking(lab, nas, monkeypatch, FOUND)
    found = {app["name"]: app for app in lab.get("/setup")["unplaced"]}
    assert found["pfSense"]["where"] == "Your network" and not found["pfSense"]["background"]
    assert found["pfSense"]["level"] == "infrastructure" and found["pfSense"]["state"]["text"] == "Online"
    assert found["Living Room"]["background"]
    assert lab.get()["machines"][0]["around"] == {"ok": True, "error": "", "count": len(FOUND)}
    # What was there at the first look is no news.
    assert lab.get("/tank")["waiting"] == []
    lab.post("/options", {"detail": "everything"})
    assert not next(app for app in lab.get("/setup")["unplaced"] if app["name"] == "Living Room")[
        "background"
    ]


def test_an_entry_that_is_a_device_is_not_offered_again(lab, nas, config, monkeypatch):
    more = '    - ntopng: {href: "https://10.0.0.1:3000"}\n    - Gateway: {href: "https://10.0.0.1:8443"}\n'
    (config / "services.yaml").write_text(SERVICES + more)
    _looking(lab, nas, monkeypatch, FOUND)
    entries = lab.entries()
    assert entries["Gateway"]["found"]["name"] == "pfSense" and entries["ntopng"]["found"] is None
    assert entries["Gateway"]["state"] == {"up": True, "text": "Online"}
    assert "pfSense" not in lab.unplaced(everything=True)


def test_a_new_device_waits_in_the_bin(lab, nas, monkeypatch):
    _looking(lab, nas, monkeypatch, FOUND)
    found = [*FOUND, device("10.0.0.30", "nas2.home.lan", ports=[443], web=[page(443, "TrueNAS")])]
    monkeypatch.setattr(
        machines, "discover", lambda machine, docker: {"gateway": "10.0.0.1", "devices": found}
    )
    lab.round(later=601)
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Nas2 was found on your network" and item["device"] is True


def test_an_entry_kept_up_to_date_follows_its_device_to_a_new_address(lab, nas, config, monkeypatch):
    printer = device("10.0.0.20", "", ["ipp"], ["Canon MF220"], web=[page(80, "Remote UI", "http")])
    (config / "services.yaml").write_text(SERVICES + '    - Office printer: {href: "http://10.0.0.20/ui"}\n')
    _looking(lab, nas, monkeypatch, [printer])
    assert lab.entries()["Office printer"]["found"]["name"] == "Canon MF220"
    lab.post("/options", {"follow": True})
    lab.post("/keep", {"entry": "s:services:Office printer", "keep": True})
    moved = {**printer, "ip": "10.0.0.21"}
    monkeypatch.setattr(
        machines, "discover", lambda machine, docker: {"gateway": "10.0.0.1", "devices": [moved]}
    )
    lab.round(later=601)
    assert "http://10.0.0.21/ui" in (config / "services.yaml").read_text()
    assert lab.entries()["Office printer"]["found"]["ip"] == "10.0.0.21"


def test_a_device_put_in_a_group_is_pinged_at_its_address(lab, nas, monkeypatch):
    _looking(lab, nas, monkeypatch, FOUND)
    found = {app["name"]: app["key"] for app in lab.get("/setup")["unplaced"]}
    made = lab.post("/place", {"key": found["pfSense"]}).get_json()
    assert made["config"]["href"] == "https://10.0.0.1:8443" and made["config"]["ping"] == "10.0.0.1"
    assert lab.post("/place", {"key": found["Skylab"]}).get_json()["config"] == {"ping": "10.0.0.9"}


def test_a_device_is_on_the_network_its_machine_names(lab, nas, monkeypatch):
    _looking(lab, nas, monkeypatch, FOUND)
    found = [*FOUND, device("10.0.0.30", "nas2.home.lan", ports=[443], web=[page(443, "TrueNAS")])]
    said = {"gateway": "10.0.0.1", "network": "10.0.0.0/24", "devices": found}
    monkeypatch.setattr(machines, "discover", lambda machine, docker: said)
    lab.round(later=601)
    pfsense = next(app for app in lab.get("/setup")["unplaced"] if app["name"] == "pfSense")
    assert pfsense["where"] == "10.0.0.0/24" and pfsense["network"] == "10.0.0.0/24"
    (item,) = lab.get("/tank")["waiting"]
    assert item["title"] == "Nas2 was found on 10.0.0.0/24"


def test_matching_says_what_of_an_entrys_address_differs(lab, nas, monkeypatch):
    _looking(lab, nas, monkeypatch, FOUND)
    keys = {app["name"]: app["key"] for app in lab.get("/setup")["unplaced"]}

    def differs(name, **entry):
        return lab.post("/differs", {"key": keys[name], **entry}).get_json()["change"]

    assert differs("Mine", href="http://10.0.0.9:8080/a") == {"href": "http://10.0.0.5:8080/a"}
    assert differs("Mine", href="http://10.0.0.5:8080/a", ping="10.0.0.5") == {}
    assert differs("pfSense", href="https://10.0.0.2:8443", ping="10.0.0.2") == {
        "href": "https://10.0.0.1:8443",
        "ping": "10.0.0.1",
    }
    assert lab.post("/differs", {"key": "c:gone"}).status_code == 400
