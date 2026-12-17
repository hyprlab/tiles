"""Whether each device that is an entry still answers, asked every minute between
the looks around the network, which come every ten (network.py). A device is
asked at the address its last look found it at, known by its MAC address: on
the ports that look found open, or else on one where even a refusal is an
answer, and by ping where that is allowed. Nothing else is asked: no other
device, and no other port. One that has answered in the last day is judged by
these; one that never answers them, as some don't, is left to the looks. Asked
by Tiles of its own network, and by the connector of its machine's."""

import socket
from concurrent.futures import ThreadPoolExecutor

import probes
from dynamic.discover import KNOCKED, private

WAIT = 0.8  # seconds a port is given to answer
MOST = 32  # devices asked at once, all together: within the connector's 20 seconds
PORTS = 3  # ports asked of each
TRUST = 86400.0  # how long answering once makes not answering mean it is off
QUIET = 80  # where a refusal answers for a device with no port open


def answers(ip: str, ports: list[int]) -> bool:
    """Whether anything answers at this address: a port that opens, or refuses,
    which only something there does; else a ping."""
    for port in ports or [QUIET]:
        try:
            with socket.create_connection((ip, port), timeout=WAIT):
                return True
        except ConnectionRefusedError:
            return True
        except OSError:
            continue
    return probes.ping(ip)["up"] is True


def check(targets: list[tuple[str, list[int]]]) -> dict:
    """{ip: whether it answered}: private addresses only, and only the ports a look knocks on."""
    asked = [
        (ip, [port for port in ports if port in KNOCKED][:PORTS]) for ip, ports in targets if private(ip)
    ]
    asked = asked[:MOST]
    with ThreadPoolExecutor(max_workers=MOST) as pool:
        return dict(zip((ip for ip, _ in asked), pool.map(lambda each: answers(*each), asked), strict=True))


# ————— Between Tiles and the connector: "10.0.0.5:80,443" —————


def said(targets: list[tuple[str, list[int]]]) -> list[str]:
    return [f"{ip}:{','.join(str(port) for port in ports)}" for ip, ports in targets]


def read(values: list[str]) -> list[tuple[str, list[int]]]:
    """What said() wrote; anything else is left out."""
    targets = []
    for value in values[:MOST]:
        ip, _, ports = str(value).partition(":")
        listed = [int(port) for port in ports.split(",") if port.isdigit()]
        if private(ip):
            targets.append((ip, listed))
    return targets


# ————— In a round —————


def wanted(rows: list[dict], kept: dict) -> dict:
    """{machine id: [(device key, ip, ports)]}: the devices that are entries, by the
    machine whose look last saw each, at the address and ports it saw."""
    by = {}
    for row in rows:
        found = row["found"]
        each = kept.get(found["key"]) if found and found["source"] == "device" else None
        if each and each["device"].get("ip"):
            device = each["device"]
            by.setdefault(each["by"], []).append(
                (found["key"], device["ip"], list(device.get("open", []))[:PORTS])
            )
    return by


def settle(kept: dict, heard: dict, now: float) -> dict:
    """kept with what was heard ({device key: whether it answered}): one that
    answered is up, and seen now; one that answered in the last day and doesn't
    now is down. Of one that hasn't, the looks say."""
    for key, up in heard.items():
        each = kept.get(key)
        if each is None:
            continue
        if up:
            each.update(up=True, seen=now, answered=now)
        elif now - each.get("answered", float("-inf")) < TRUST:
            each["up"] = False
    return kept
