"""Between looks around the network, each device that is an entry is asked every
minute whether it still answers: at the address its last look found it at, on
the ports that look found open, and nothing more."""

import socket

import pytest

from dynamic import machines, network, pulse
from tests.dynamic_lab import SERVICES
from tests.test_dynamic_devices import FOUND


def _ports(monkeypatch, said):
    """Each port answers as said: "open", "refused", or nothing (a timeout)."""
    asked = []

    def connect(address, timeout):
        asked.append(address)
        answer = said.get(address[1])
        if answer == "open":
            return socket.socket()
        if answer == "refused":
            raise ConnectionRefusedError
        raise TimeoutError

    monkeypatch.setattr(pulse.socket, "create_connection", connect)
    return asked


def test_an_open_port_or_a_refusal_is_an_answer(monkeypatch):
    monkeypatch.setattr(pulse.probes, "ping", lambda ip: pytest.fail("pinged though a port answered"))
    asked = _ports(monkeypatch, {443: "open"})
    assert pulse.answers("10.0.0.4", [22, 443]) is True and asked == [("10.0.0.4", 22), ("10.0.0.4", 443)]
    # A device with no port open is asked on one where only something there refuses.
    asked = _ports(monkeypatch, {pulse.QUIET: "refused"})
    assert pulse.answers("10.0.0.9", []) is True and asked == [("10.0.0.9", pulse.QUIET)]


def test_with_no_port_answering_a_ping_says(monkeypatch):
    _ports(monkeypatch, {})
    monkeypatch.setattr(pulse.probes, "ping", lambda ip: {"up": True, "text": "2 ms"})
    assert pulse.answers("10.0.0.9", [22]) is True
    monkeypatch.setattr(pulse.probes, "ping", lambda ip: {"up": False, "text": "No answer"})
    assert pulse.answers("10.0.0.9", [22]) is False
    # Where pinging isn't allowed, nothing answered.
    monkeypatch.setattr(
        pulse.probes, "ping", lambda ip: {"up": None, "text": "This container isn't allowed to ping"}
    )
    assert pulse.answers("10.0.0.9", [22]) is False


def test_only_private_addresses_and_the_ports_a_look_knocks_on_are_asked(monkeypatch):
    asked = []
    monkeypatch.setattr(pulse, "answers", lambda ip, ports: asked.append((ip, ports)) or True)
    targets = [("10.0.0.4", [443, 22, 3306, 8006, 8443]), ("8.8.8.8", [53]), ("127.0.0.1", [80])]
    assert pulse.check(targets) == {"10.0.0.4": True}
    assert asked == [("10.0.0.4", [443, 22, 8006])]


def test_what_tiles_asks_a_connector_is_read_back_and_nothing_else():
    targets = [("10.0.0.4", [443, 22]), ("10.0.0.9", [])]
    assert pulse.read(pulse.said(targets)) == targets
    assert pulse.read(["8.8.8.8:53", "nonsense", "10.0.0.5:80,x,;rm", "10.0.0.6"]) == [
        ("10.0.0.5", [80]),
        ("10.0.0.6", []),
    ]


def test_what_was_heard_is_kept_and_a_device_that_never_answers_is_left_to_the_looks():
    kept = {
        "d:a": {"up": True, "seen": 0.0},
        "d:b": {"up": True, "seen": 0.0, "answered": 100.0},
        "d:c": {"up": True, "seen": 0.0},
        "d:d": {"up": True, "seen": 0.0, "answered": 100.0 - pulse.TRUST},
    }
    heard = {"d:a": True, "d:b": False, "d:c": False, "d:d": False, "d:gone": True}
    after = pulse.settle(kept, heard, 200.0)
    assert after["d:a"] == {"up": True, "seen": 200.0, "answered": 200.0}
    assert after["d:b"]["up"] is False and after["d:b"]["seen"] == 0.0
    # Never answered, or not for a day: as the look said.
    assert after["d:c"]["up"] is True and after["d:d"]["up"] is True
    assert "d:gone" not in after


def test_a_look_keeps_when_a_device_last_answered():
    before = network.kept({}, {"m": {"ok": True, "found": {"devices": [FOUND[0]]}}}, 0.0)
    key = network.key_of(FOUND[0])
    before[key]["answered"] = 50.0
    after = network.kept(before, {"m": {"ok": True, "found": {"devices": [FOUND[0]]}}}, 600.0)
    assert after[key]["answered"] == 50.0 and after[key]["seen"] == 600.0


def test_an_entry_that_is_a_device_is_asked_every_minute_and_says_so(lab, nas, config, monkeypatch):
    (config / "services.yaml").write_text(SERVICES + '    - Gateway: {href: "https://10.0.0.1:8443"}\n')
    monkeypatch.setattr(
        machines, "discover", lambda machine, docker: {"gateway": "10.0.0.1", "devices": FOUND}
    )
    assert lab.post("/machines", {"id": nas["machines"][0]["id"], "discover": True}).status_code == 200
    lab.beats["10.0.0.1"] = True
    lab.round()
    # Only the device that is an entry, where the look found it, on the ports it found open.
    assert lab.asked[-1] == [("10.0.0.1", [8443, 22])]
    assert lab.entries()["Gateway"]["state"] == {"up": True, "text": "Online"}
    # A minute on, long before the next look, it no longer answers.
    lab.beats["10.0.0.1"] = False
    lab.round()
    assert lab.entries()["Gateway"]["state"] == {"up": False, "text": "Not seen"}
    lab.beats["10.0.0.1"] = True
    lab.round()
    assert lab.entries()["Gateway"]["state"] == {"up": True, "text": "Online"}
