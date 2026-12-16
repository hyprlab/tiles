"""Is it up? The checks a service can ask for, as Homepage does them.

    ping: 10.0.0.1                      an ICMP echo
    siteMonitor: https://plex.lan       a request, and how it was answered
    container: plex, server: my-docker  the container's state, from Docker

Each gives {"up": bool, "text": str}; up is None when it couldn't be checked.
Only what services.yaml names is ever asked.
"""

import logging
import os
import socket
import struct
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote, urlsplit

import requests
from urllib3.exceptions import InsecureRequestWarning

import discovery

# Long enough for a slow host, short enough that a dead one doesn't hold up the
# answer about the rest.
PING_WAIT = 1.5
SITE_WAIT = 6
FRESH = 20  # seconds a round of checks is good for, however many pages ask

log = logging.getLogger(__name__)


def _checksum(data: bytes) -> int:
    total = sum(struct.unpack(f"!{len(data) // 2}H", data))
    total = (total >> 16) + (total & 0xFFFF)
    return ~(total + (total >> 16)) & 0xFFFF


def _icmp_socket(family, proto):
    """The kind any user may open, else the kind root may."""
    try:
        return socket.socket(family, socket.SOCK_DGRAM, proto), False
    except PermissionError:
        return socket.socket(family, socket.SOCK_RAW, proto), True


def _echo(family, address) -> float | None:
    """Milliseconds until the host echoed, or None if it didn't."""
    six = family == socket.AF_INET6
    ask, reply = (128, 129) if six else (8, 0)
    body = os.urandom(16)
    packet = struct.pack("!BBHHH", ask, 0, 0, os.getpid() & 0xFFFF, 1) + body
    if not six:
        packet = packet[:2] + struct.pack("!H", _checksum(packet)) + packet[4:]
    sock, raw = _icmp_socket(family, socket.IPPROTO_ICMPV6 if six else socket.IPPROTO_ICMP)
    with sock:
        started = time.monotonic()
        sock.sendto(packet, address)
        while (left := started + PING_WAIT - time.monotonic()) > 0:
            sock.settimeout(left)
            try:
                data = sock.recv(1024)
            except TimeoutError:
                return None
            # A raw IPv4 socket hands over the IP header too, and everyone's echoes.
            at = (data[0] & 15) * 4 if raw and not six else 0
            if data[at] == reply and data.endswith(body):
                return (time.monotonic() - started) * 1000
    return None


def ping(target: str) -> dict:
    # Old configs have a whole URL here.
    host = (urlsplit(target).hostname or "") if "://" in target else target
    try:
        found = socket.getaddrinfo(host, None, type=socket.SOCK_DGRAM)
        family, *_, address = min(found, key=lambda each: each[0] != socket.AF_INET)
        # One lost packet is not an outage.
        took = _echo(family, address) or _echo(family, address)
    except PermissionError:
        return {"up": None, "text": "This container isn't allowed to ping"}
    except socket.gaierror:
        return {"up": False, "text": "No such host"}
    except OSError:
        return {"up": False, "text": "Can't be reached"}
    if took is None:
        return {"up": False, "text": "No answer"}
    return {"up": True, "text": f"{max(1, round(took))} ms"}


def visit(url: str) -> dict:
    """Up unless it answers with an error. Signing in first (401, 403) is fine,
    and so is a certificate nobody vouches for: this asks whether it runs."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", InsecureRequestWarning)
            for method in ("HEAD", "GET"):
                started = time.monotonic()
                with requests.request(
                    method, url, timeout=SITE_WAIT, verify=False, allow_redirects=True, stream=True
                ) as resp:
                    took = round((time.monotonic() - started) * 1000)
                if resp.status_code <= 403:
                    return {"up": True, "text": f"{max(1, took)} ms"}
    except requests.Timeout:
        return {"up": False, "text": "No answer"}
    except (requests.RequestException, ValueError):
        return {"up": False, "text": "Can't be reached"}
    return {"up": False, "text": f"Error {resp.status_code}"}


def _ask_docker(server: dict, path: str, config_dir: str):
    """GET from a docker.yaml server, by its socket or over the network."""
    if not server.get("host"):
        return discovery.Docker(server.get("socket") or discovery.DOCKER_SOCK, timeout=5).get_json(path)
    tls = {key: os.path.join(config_dir, name) for key, name in (server.get("tls") or {}).items()}
    scheme = server.get("protocol") or ("https" if tls else "http")
    resp = requests.get(
        f"{scheme}://{server['host']}:{server.get('port') or 2375}{path}",
        headers=server.get("headers"),
        cert=(tls["certFile"], tls["keyFile"]) if "certFile" in tls and "keyFile" in tls else None,
        verify=tls.get("caFile", True),
        timeout=5,
    )
    resp.raise_for_status()
    return resp.json()


def container(name: str, server: dict, config_dir: str) -> dict:
    try:
        state = _ask_docker(server, f"/containers/{quote(name, safe='')}/json", config_dir)["State"]
    except (discovery.DockerError, requests.RequestException, KeyError, ValueError) as err:
        if "404" in str(err):
            return {"up": False, "text": "No such container"}
        return {"up": None, "text": "Docker can't be asked"}
    health = (state.get("Health") or {}).get("Status")
    words = health if health in ("healthy", "unhealthy", "starting") else state.get("Status") or "unknown"
    return {"up": state.get("Status") == "running" and health != "unhealthy", "text": words.capitalize()}


def entries(node):
    """Every service's settings in services.yaml, groups inside groups too."""
    for named in node if isinstance(node, list) else []:
        for value in named.values() if isinstance(named, dict) else []:
            if isinstance(value, dict):
                yield value
            else:
                yield from entries(value)


KINDS = ("ping", "site", "container")
LONGEST = 30  # seconds the slowest check could take, with room to spare


class Round:
    """Every check asked once, all at the same time. Any number of pages may
    follow it and be given each answer as it comes."""

    def __init__(self, jobs: dict, wanted: str = ""):
        self.wanted = wanted
        self.started = time.monotonic()
        self.answers = {kind: {} for kind in KINDS}
        self._order = []  # (kind, key), as they were answered
        self._total = len(jobs)
        self._new = threading.Condition()
        threading.Thread(target=self._ask, args=(jobs,), name="checks", daemon=True).start()

    def _ask(self, jobs: dict):
        with ThreadPoolExecutor(max_workers=32) as pool:
            asked = {pool.submit(job[0], *job[1:]): where for where, job in jobs.items()}
            for future in as_completed(asked):
                try:
                    answer = future.result()
                except Exception:  # noqa: BLE001 - one broken check must not hold up the rest
                    log.exception("A check failed")
                    answer = {"up": None, "text": "Couldn't be checked"}
                self.put(*asked[future], answer)

    def put(self, kind: str, key: str, answer: dict):
        with self._new:
            self.answers[kind][key] = answer
            self._order.append((kind, key))
            self._new.notify_all()

    @property
    def done(self) -> bool:
        return len(self._order) >= self._total

    def follow(self):
        """What is answered so far, then what is answered after it, until all is."""
        seen = 0
        while True:
            with self._new:
                part = {kind: {} for kind in KINDS}
                for kind, key in self._order[seen:]:
                    part[kind][key] = self.answers[kind][key]
                seen = len(self._order)
            yield part
            if seen >= self._total or not self._more(seen):
                return

    def _more(self, seen: int) -> bool:
        """Waits for an answer after the first seen; False if none comes."""
        with self._new:
            return self._new.wait_for(lambda: len(self._order) > seen, LONGEST)

    def wait(self) -> dict:
        for _ in self.follow():
            pass
        with self._new:
            return {kind: dict(answers) for kind, answers in self.answers.items()}


class Rounds:
    """The latest round, shared by every page that asks."""

    def __init__(self):
        self._lock = threading.Lock()
        self._round = None

    @staticmethod
    def _jobs(configs, servers: dict, config_dir: str) -> dict:
        jobs = {}
        for config in configs:
            if config.get("ping"):
                target = str(config["ping"])
                jobs["ping", target] = (ping, target)
            if config.get("siteMonitor"):
                url = str(config["siteMonitor"])
                jobs["site", url] = (visit, url)
            if config.get("container"):
                name, server = str(config["container"]), str(config.get("server") or "")
                found = servers.get(server)
                where = found if isinstance(found, dict) else {}
                jobs["container", f"{server}/{name}"] = (container, name, where, config_dir)
        return jobs

    def latest(self, services, servers: dict, config_dir: str, within: float = FRESH) -> Round:
        """The round going on, or one begun within that many seconds, or else a new one."""
        jobs = self._jobs(entries(services), servers, config_dir)
        wanted = repr(sorted(jobs.items(), key=lambda job: job[0]))
        with self._lock:
            last = self._round
            stale = last is None or (last.done and time.monotonic() - last.started > within)
            if stale or last.wanted != wanted:
                self._round = Round(jobs, wanted)
            return self._round

    def run(self, services, servers: dict, config_dir: str, now: bool = False) -> dict:
        """Every answer. now: asked again, however fresh the last round is."""
        return self.latest(services, servers, config_dir, 0 if now else FRESH).wait()

    def again(self, config: dict, services, servers: dict, config_dir: str) -> dict:
        """One service's checks asked again now, and put in with the last round's."""
        last = self.latest(services, servers, config_dir)
        last.wait()
        for kind, answers in Round(self._jobs([config], servers, config_dir)).wait().items():
            for key, answer in answers.items():
                last.put(kind, key, answer)
        return last.wait()
