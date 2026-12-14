"""The Dynamic Dashboard's rounds: every minute each machine is asked what it has,
that is compared with what was known (tank.py), and what the page is given
(view.py) follows from the two. What is kept is one file in DATA_DIR, dynamic.json:
the machines, each view's sections, what was said of each app, what is known,
the tank.
"""

import json
import logging
import os
import threading
import time
from urllib.parse import urlsplit

from app_settings import Settings
from dynamic import (
    advice,
    alike,
    apps,
    catalog,
    choices,
    devices,
    entries,
    gather,
    kinds,
    layouts,
    links,
    network,
    notify,
    sections,
    view,
)
from dynamic.icons import AppIcons
from dynamic.tank import Tank

EVERY = 60.0
log = logging.getLogger(__name__)


class Dynamic:
    def __init__(self, data_dir: str, docker, read_files, tree, clock=time.time):
        self.kept = Settings(data_dir, "dynamic.json")
        self.docker = docker
        self.read_files = read_files  # a function: {"services": groups, "bookmarks": groups}
        self.icons = AppIcons(os.path.join(data_dir, "dynamic-icons"), tree)
        self.clock = clock
        self.lock = threading.RLock()  # over what is kept
        self.turn = threading.Lock()  # one round at a time
        self.live = {}  # key -> what changes by the minute, from the last round
        self.heard = {}  # machine id -> how it last answered
        self.answers = {}  # key -> whether a service with no container answered
        self.asked_at = 0.0
        self.found_at = 0.0  # when the machines last looked around their networks
        self.around = {}  # machine id -> how that went
        self.adviser = advice.Adviser()  # a language model, for what nothing else could place
        self.at = 0.0

    # ————— What is kept —————

    def get(self, key: str, otherwise):
        found = self.kept.get(key)
        return json.loads(json.dumps(found)) if found is not None else otherwise

    def options(self) -> dict:
        return {**choices.DEFAULTS, **self.get("options", {})}

    def views(self, merged: list[dict] | None = None) -> dict:
        """Each view's sections: as kept, or as it starts while it is unchanged."""
        kept = self.get("views", {})
        if merged is None:
            merged = self._merged(self.get("known", {}), self._by_id())
        said = self.get("overrides", {})
        typed = [
            {**app, "category": said.get(app["key"], {}).get("category") or app.get("category", "")}
            for app in merged
            if not app.get("background")
        ]
        machines = self.get("machines", [])
        return {
            each: sections.cleaned(kept[each]) if each in kept else layouts.defaults(each, typed, machines)
            for each in sections.VIEWS
        }

    def _by_id(self) -> dict:
        return {machine["id"]: machine for machine in self.get("machines", [])}

    # ————— A round —————

    def _static(self) -> list[dict]:
        files = self.read_files()
        return [
            *entries.static_apps("services", files["services"]),
            *entries.static_apps("bookmarks", files["bookmarks"]),
        ]

    def _merged(self, known: dict, by_id: dict) -> list[dict]:
        found = [dict(entry["app"]) for key, entry in known.items() if key.startswith("c:")]
        said = {
            key: each["category"] for key, each in self.get("overrides", {}).items() if each.get("category")
        }
        merged = kinds.typed(
            apps.merge(self._static(), found, by_id), self.get("looked", {}), said, self.get("advised", {})
        )
        hosts = {each.get("address") for each in by_id.values()} | {
            urlsplit(each.get("url", "")).hostname for each in by_id.values()
        }
        shown = devices.shown(self.get("devices", {}), self.options()["detail"], merged, hosts - {None, ""})
        return [*merged, *shown]

    def _gather(self) -> gather.Gathered:
        """Everything a round asks of the network, with nothing held meanwhile."""
        by_id = self._by_id()
        records, heard = gather.survey(list(by_id.values()), self.docker, self.heard)
        first = set(records) - set(self.get("begun", []))
        looked = gather.look(by_id, records, self.get("looked", {}), self.docker, self.icons, bool(first))
        got = gather.Gathered(by_id, records, heard, looked, first)
        now = self.clock()
        looking = network.wanted(list(by_id.values()))
        if looking and now - self.found_at >= network.EVERY:
            self.found_at = now
            got.devices = network.ask(looking, self.docker)
        chosen = self.options()
        if self.adviser.due(chosen, now):
            asking = advice.wanted(self._merged(self.get("known", {}), by_id), self.get("advised", {}))
            self.adviser.start(chosen, self.get("ai_key", ""), asking, self.get("looked", {}), now)
        if self.options()["links"] and now - self.asked_at >= links.EVERY:
            self.asked_at = now
            got.answers = links.ask(_alone(self._merged(self.get("known", {}), by_id)))
        return got

    def _settle(self, got: gather.Gathered) -> list[dict]:
        """Compare what was gathered with what was known, and keep what follows."""
        now = self.clock()
        by_id = self._by_id()  # one may have been added or removed meanwhile
        records = {ident: record for ident, record in got.records.items() if ident in by_id}
        keys = (("known", {}), ("tank", []), ("looked", {}))
        was = {key: self.get(key, otherwise) for key, otherwise in keys}
        before = json.dumps(was, sort_keys=True)
        found, live = {}, {}
        seen = {key: each["web"] for key, each in got.looked.items()}
        for ident, record in records.items():
            here, moving = apps.from_machine(by_id[ident], record["containers"], seen)
            found.update({app["key"]: app for app in here})
            live.update(moving)
        tank = Tank(was["known"], was["tank"], self.options(), now)
        running = {key: each["running"] for key, each in live.items()}
        tank.containers(found, running, set(records), by_id, baseline=got.first)
        asked = {ident: each for ident, each in by_id.items() if ident in got.machines}
        tank.machines(
            {ident: {"name": each["name"], "ok": ident in records} for ident, each in asked.items()}
        )
        merged = self._merged(tank.known, by_id)
        tank.addresses(merged)
        alone = _alone(merged)
        if got.answers is not None or not self.options()["links"]:
            self.answers = {key: answer for key, answer in (got.answers or {}).items() if key in alone}
        tank.links(alone, {key: answer["up"] for key, answer in (got.answers or {}).items()})
        _name_files(tank.items, merged)
        looked = {key: each for key, each in got.looked.items() if key in tank.known}
        for key in set(got.looked) - set(looked):
            self.icons.forget(got.looked[key].get("icon", ""))
        now_is = {"known": tank.known, "tank": tank.items, "looked": looked}
        answered = self.adviser.take()
        if answered:
            self.adviser.error = answered[1]
            if answered[0]:
                self.kept.set(advised={**self.get("advised", {}), **answered[0]})
        if got.devices is not None:
            now_is["devices"] = network.kept(self.get("devices", {}), got.devices, now)
            self.around = network.heard(got.devices)
        if json.dumps(now_is, sort_keys=True) != before or got.first:
            begun = (set(self.get("begun", [])) | set(records)) & set(by_id)
            self.kept.set(**now_is, begun=sorted(begun))
        self.live, self.heard, self.at = live, {**got.heard}, now
        self._new_types()
        return tank.fresh

    def _new_types(self):
        """A Type view that was changed gets a section for a type it hasn't had,
        when an app of it would otherwise wait in Unassigned; once, so a section
        removed stays removed."""
        views = self.get("views", {})
        if "type" not in views:
            return
        found, _ = self._apps()
        waiting = {
            app["category"]
            for app in found
            if view.on(app)
            and app["category"]
            and app["place"]["type"] == sections.BIN
            and not app["pinned"].get("place", {}).get("type")
        }
        offered = set(self.get("offered", []))
        new = waiting - offered - {kind for each in views["type"] for kind in each["takes"]}
        if new:
            views["type"] = layouts.with_types(views["type"], new)
            self.kept.set(views=views, offered=sorted(offered | new))

    def round(self) -> list[dict]:
        """Ask every machine, and settle what follows. Returns what began to wait."""
        with self.turn:
            got = self._gather()
            with self.lock:
                fresh = self._settle(got)
        notify.send(self.options(), fresh)
        return fresh

    def start(self):
        """Now and every minute, once there is a machine to ask."""

        def rounds():
            while True:
                try:
                    if self.get("machines", []):
                        self.round()
                except Exception:  # noqa: BLE001 - one bad round must not end the rest
                    log.exception("A round of the Dynamic Dashboard failed")
                time.sleep(EVERY)

        threading.Thread(target=rounds, name="dynamic", daemon=True).start()

    # ————— What the page is given —————

    def _apps(self) -> tuple[list[dict], dict]:
        by_id = self._by_id()
        known = self.get("known", {})
        merged = self._merged(known, by_id)
        views = self.views(merged)
        told = view.Told(known, self.get("overrides", {}), self.get("looked", {}), views, by_id)
        told.traits, told.examples = _likeness(merged, told.overrides, views)
        told.live, told.heard, told.answers, told.library, told.homepage_sorted = (
            self.live,
            self.heard,
            self.answers,
            self.icons.from_library,
            bool(self.get("homepage_sorted", True)),
        )
        return view.told_apart([view.shown(app, told) for app in merged]), views

    def model(self, everything: bool = False) -> dict:
        """everything: with the apps that aren't on the dashboard, for the setup."""
        with self.lock:
            found, views = self._apps()
            listed = self.get("machines", [])
            ready = bool(self.get("ready", False))
            result = {
                "ready": ready,
                "views": {each: view.laid_out(found, views[each], each) for each in sections.VIEWS},
                "waiting": sum(1 for item in self.get("tank", []) if item["status"] == "waiting"),
                # New in a bin since the sections were last looked at.
                "unsorted": len(view.binned(found) - set(self.get("seen", []))) if ready else 0,
                "machines": view.machines_shown(listed, self.heard, self.around),
                "options": self.options(),
                # Whether a key is kept for the model, never the key; and how asking it last went.
                "advice": {"key": bool(self.get("ai_key", "")), "error": self.adviser.error},
                "categories": catalog.categories(),
            }
            if everything:
                result["apps"] = sorted(found, key=lambda app: app["name"].lower())
                result["kept"] = views
                result["homepage_sorted"] = bool(self.get("homepage_sorted", True))
                result["seen"] = self.get("seen", [])
            return result

    def seen(self):
        """What is in the bins now has been looked at."""
        with self.lock:
            self.kept.set(seen=sorted(view.binned(self._apps()[0])))


def _likeness(merged: list[dict], overrides: dict, views: dict) -> tuple[dict, dict]:
    """What each app is alike in, and per view the apps put in a section by hand."""
    traits = {
        app["key"]: alike.traits(app, overrides.get(app["key"], {}).get("category") or app["category"])
        for app in merged
    }
    pairs = [(traits[app["key"]], overrides.get(app["key"], {})) for app in merged]
    examples = {
        view: alike.taught(pairs, {each["id"] for each in views[view]}, view) for view in sections.VIEWS
    }
    return traits, examples


def _alone(merged: list[dict]) -> dict:
    """The services with an address and no container: all that can be told of
    one is whether it answers."""
    return {app["key"]: app for app in merged if app["source"] == "services" and app["href"]}


def _name_files(items: list[dict], merged: list[dict]):
    """An app that is in services.yaml too: removing it may remove it there."""
    static = {app["key"]: app["static"] for app in merged if app.get("static")}
    for item in items:
        if item["status"] == "waiting" and item["kind"] in ("missing", "stopped") and item["key"] in static:
            item["static"] = static[item["key"]]
