"""The rounds: every minute each machine is asked what it has, and now and then
what is on its network. That is paired with the entries of services.yaml
(inventory.py), entries kept up to date follow what they are (follow.py), and
what is new or changed goes in the bin (tank.py). What is kept is one file in
DATA_DIR, dynamic.json: the machines, what is known of each container and
device, the links between them and the entries, and the bin.
"""

import json
import logging
import os
import threading
import time
from urllib.parse import urlsplit

from app_settings import Settings
from dynamic import (
    apps,
    choices,
    devices,
    entries,
    follow,
    gather,
    inventory,
    links,
    network,
    notify,
    pulse,
    view,
)
from dynamic.icons import AppIcons
from dynamic.tank import Tank
from dynamic.writing import Writer

EVERY = 60.0
EARLIER = (
    "views",
    "sections",
    "overrides",
    "advised",
    "advised_pairs",
    "ai_key",
    "offered",
    "seen",
    "homepage_sorted",
    "ready",
    # Entries whose address Tiles checked by itself was turned off for, before only
    # a site monitor was watched.
    "unchecked",
)
log = logging.getLogger(__name__)


class Dynamic:
    def __init__(self, data_dir: str, docker, read_files, tree, store, clock=time.time):
        self.kept = Settings(data_dir, "dynamic.json")
        self.docker = docker
        self.read_files = read_files  # a function: {"services": groups, "bookmarks": groups}
        self.writer = Writer(store)  # services.yaml, for what changes it from here
        self.icons = AppIcons(os.path.join(data_dir, "dynamic-icons"), tree)
        self.clock = clock
        self.lock = threading.RLock()  # over what is kept
        self.turn = threading.Lock()  # one round at a time
        self.live = {}  # key -> what changes by the minute, from the last round
        self.heard = {}  # machine id -> how it last answered
        self.asked_at = 0.0  # when the site monitors were last visited
        self.found_at = 0.0  # when the machines last looked around their networks
        self.around = {}  # machine id -> how that went
        self.at = 0.0

    # ————— What is kept —————

    def get(self, key: str, otherwise):
        found = self.kept.get(key)
        return json.loads(json.dumps(found)) if found is not None else otherwise

    def options(self) -> dict:
        kept = {key: value for key, value in self.get("options", {}).items() if key in choices.DEFAULTS}
        return {**choices.DEFAULTS, **kept}

    def by_id(self) -> dict:
        return {machine["id"]: machine for machine in self.get("machines", [])}

    def paired(self, known: dict | None = None, by_id: dict | None = None) -> inventory.Paired:
        """Every entry with what it is, and what no entry is."""
        by_id = self.by_id() if by_id is None else by_id
        known = self.get("known", {}) if known is None else known
        containers = [dict(each["app"]) for key, each in known.items() if key.startswith("c:")]
        hosts = {each.get("address") for each in by_id.values()} | {
            urlsplit(each.get("url", "")).hostname for each in by_id.values()
        }
        near = devices.found(self.get("devices", {}), self.options()["detail"], hosts - {None, ""})
        listed = entries.static_apps(self.read_files()["services"])
        return inventory.pair(listed, containers, near, self.get("links", {}), by_id)

    # ————— A round —————

    def _gather(self) -> gather.Gathered:
        """Everything a round asks of the network, with nothing held meanwhile."""
        by_id = self.by_id()
        records, heard = gather.survey(list(by_id.values()), self.docker, self.heard)
        first = set(records) - set(self.get("begun", []))
        looked = gather.look(by_id, records, self.get("looked", {}), self.docker, self.icons, bool(first))
        got = gather.Gathered(by_id, records, heard, looked, first)
        now = self.clock()
        looking = network.wanted(list(by_id.values()))
        if looking and now - self.found_at >= network.EVERY:
            self.found_at = now
            got.devices = network.ask(looking, self.docker)
        rows = self.paired(by_id=by_id).rows
        if now - self.asked_at >= links.EVERY:
            self.asked_at = now
            got.answers = links.ask(links.watched(rows))
        # Between looks, the devices that are entries are asked whether they still answer.
        got.pulses = gather.pulse(by_id, pulse.wanted(rows, self.get("devices", {})))
        return got

    def _containers(self, got: gather.Gathered, tank: Tank, by_id: dict) -> dict:
        records = {ident: record for ident, record in got.records.items() if ident in by_id}
        found, live = {}, {}
        seen = {key: each["web"] for key, each in got.looked.items()}
        for ident, record in records.items():
            here, moving = apps.from_machine(by_id[ident], record["containers"], seen)
            found.update({app["key"]: app for app in here})
            live.update(moving)
        running = {key: each["running"] for key, each in live.items()}
        tank.containers(found, running, set(records), by_id)
        asked = {ident: each for ident, each in by_id.items() if ident in got.machines}
        tank.machines(
            {ident: {"name": each["name"], "ok": ident in records} for ident, each in asked.items()}
        )
        return live

    def _settle(self, got: gather.Gathered) -> list[dict]:
        """Compare what was gathered with what was known, and keep what follows."""
        now = self.clock()
        by_id = self.by_id()  # one may have been added or removed meanwhile
        keys = (("known", {}), ("tank", []), ("looked", {}), ("links", {}), ("devices", {}))
        was = {key: self.get(key, otherwise) for key, otherwise in keys}
        before = json.dumps(was, sort_keys=True)
        tank = Tank(was["known"], was["tank"], self.options(), now)
        live = self._containers(got, tank, by_id)
        quiet = set()
        if got.devices is not None:
            was["devices"] = network.kept(was["devices"], got.devices, now)
            self.around = network.heard(got.devices)
            begun = set(self.get("around_begun", []))
            quiet = _first_looks(was["devices"], got.devices, begun)
            self.kept.set(devices=was["devices"], around_begun=sorted(begun | set(got.devices)))
        if got.pulses:
            self.kept.set(devices=pulse.settle(was["devices"], got.pulses, now))
        paired = self.paired(tank.known, by_id)
        found = {row["found"]["key"]: row["entry"] for row in paired.rows if row["found"]}
        auto = self.options()["follow"]
        silent = {key for key in found if not follow.notifies(was["links"].get(key, {}), auto)}
        tank.watch(found, by_id, silent)
        seen = {
            key: (entry, was["devices"].get(key, {})) for key, entry in found.items() if key.startswith("d:")
        }
        tank.devices(seen, silent)
        was["links"] = self._follow(paired, tank, by_id, was["links"])
        self._unplaced(paired, tank, got, quiet)
        answers = {key: answer["up"] for key, answer in (got.answers or {}).items()}
        tank.links(links.watched(paired.rows), answers, set(self.get("hushed", [])))
        was["looked"] = {key: each for key, each in got.looked.items() if key in tank.known}
        for key in set(got.looked) - set(was["looked"]):
            self.icons.forget(got.looked[key].get("icon", ""))
        was.update(known=tank.known, tank=tank.items)
        if json.dumps(was, sort_keys=True) != before or got.first:
            begun = (set(self.get("begun", [])) | set(got.records)) & set(by_id)
            self.kept.set(**was, begun=sorted(begun))
        self.live, self.heard, self.at = live, {**got.heard}, now
        return tank.fresh

    def _unplaced(self, paired: inventory.Paired, tank: Tank, got: gather.Gathered, quiet: set):
        """What no entry is: what is new of it waits in the bin, except what was
        there at a first look, which is where things start."""
        ignored = set(self.get("ignored", []))
        noticed = self.get("noticed", None)
        names = {ident: each["name"] for ident, each in got.machines.items()}
        listed = [
            # Where it is: its machine, or the network a device is on.
            {**app, "where": names.get(app.get("machine"), "") or app.get("network", "")}
            for app in paired.unplaced
            if app["key"] not in ignored
        ]
        if noticed is None:
            noticed, quiet = [], {app["key"] for app in listed}
        quiet = quiet | {app["key"] for app in listed if app.get("machine") in got.first}
        entries = {row["found"]["key"] for row in paired.rows if row["found"]}
        now = tank.unplaced(listed, set(noticed) | quiet, entries)
        self.kept.set(noticed=sorted(now & _all(paired)))

    def _follow(self, paired: inventory.Paired, tank: Tank, by_id: dict, kept_links: dict) -> dict:
        """Entries kept up to date follow what they are; the others are offered the change."""
        writes, fixes, auto = [], [], self.options()["follow"]
        for row in [row for row in paired.rows if row["found"]]:
            entry, found = row["entry"], row["found"]
            # Paired once, by whatever test, it stays paired when it moves.
            link = kept_links[found["key"]] = {**kept_links.get(found["key"], {}), "entry": entry["key"]}
            now = follow.now_of(found, self.icons.from_library)
            moved = apps.moved(entry, found, by_id) if found["source"] == "container" else ""
            change = follow.changes(entry, link.get("seen"), now, moved)
            if not change:
                kept_links[found["key"]] = {**link, "seen": now}
            elif follow.follows(link, auto):
                writes.append((entry, found["key"], change, now))
            elif link.get("notify", True):
                fixes.append(_fix(entry, found["key"], change, now))
        written = self.writer.change([(entry["key"], change) for entry, _, change, _ in writes])
        for entry, key, change, now in writes:
            if entry["key"] in written:
                kept_links[key] = {**kept_links.get(key, {}), "seen": now}
                tank.updated(entry, key, {field: entry[field] for field in change}, change)
        tank.offer(fixes)
        return kept_links

    def round(self) -> list[dict]:
        """Ask every machine, and settle what follows. Returns what began to wait."""
        with self.turn:
            got = self._gather()
            with self.lock:
                fresh = self._settle(got)
        notify.send(self.options(), fresh)
        return fresh

    def refresh(self) -> list[dict]:
        """A round now, in which the machines also look around their networks."""
        self.found_at = float("-inf")
        return self.round()

    def start(self):
        """Now and every minute, once there is a machine to ask."""
        # What a dashboard that filled itself kept, before this, an AI model's key among it.
        self.kept.set(**{key: None for key in EARLIER if self.kept.get(key) is not None})

        def rounds():
            while True:
                try:
                    if self.get("machines", []):
                        self.round()
                except Exception:  # noqa: BLE001 - one bad round must not end the rest
                    log.exception("A round of looking at the machines failed")
                time.sleep(EVERY)

        threading.Thread(target=rounds, name="dynamic", daemon=True).start()

    # ————— What the page is given —————

    def told(self, by_id: dict) -> view.Told:
        told = view.Told(self.get("known", {}), self.get("looked", {}), by_id, self.get("links", {}))
        told.hushed = set(self.get("hushed", []))
        told.live, told.heard = self.live, self.heard
        told.library = self.icons.from_library
        return told

    def model(self, everything: bool = False) -> dict:
        """everything: with what was found that no entry is, for the setup."""
        with self.lock:
            by_id = self.by_id()
            paired, told = self.paired(by_id=by_id), self.told(by_id)
            result = {
                "entries": [view.entry_shown(row, told) for row in paired.rows],
                "waiting": sum(1 for item in self.get("tank", []) if item["status"] == "waiting"),
                "machines": view.machines_shown(self.get("machines", []), self.heard, self.around),
                "options": choices.shown(self.options()),
            }
            if everything:
                ignored = set(self.get("ignored", []))
                shown = [view.found_shown(app, told) for app in paired.unplaced]
                shown.sort(key=lambda app: app["name"].lower())
                result["unplaced"] = [app for app in shown if app["key"] not in ignored]
                result["ignored"] = [app for app in shown if app["key"] in ignored]
            return result


def _fix(entry: dict, found: str, change: dict, now: dict) -> dict:
    """A change offered to an entry that isn't kept up to date."""
    return {
        "key": entry["key"],
        "found": found,
        "name": entry["name"],
        "seen": now,
        "was": {field: entry[field] for field in change},
        "now": change,
        "static": {"key": entry["key"], "group": entry["group"], "name": entry["name"]},
    }


def _all(paired: inventory.Paired) -> set:
    return {row["found"]["key"] for row in paired.rows if row["found"]} | {
        app["key"] for app in paired.unplaced
    }


def _first_looks(kept: dict, asked: dict, begun: set) -> set:
    """The devices a machine found the first time it looked: where things start, not news."""
    first = {ident for ident, said in asked.items() if said["ok"] and ident not in begun}
    return {key for key, each in kept.items() if each["by"] in first}
