"""The bin: what was found or changed on the machines and the network, for
someone to see to. A new container or device waits to be put in a group, or
ignored. An entry kept up to date was changed, and says so, with a way back. One
that isn't waits for the change to be agreed to. And nothing is ever taken out of
services.yaml here: a container that is gone, stopped for days, a device not
seen for hours, or an address that no longer answers waits until someone says to
remove it or keep it.

    known   {key: {"app": a container as last seen running, "gone": since,
                   "stopped": since, "quiet": since, "unseen": since, "down": since,
                   "kept": [...]}}
    items   [{"id", "kind", "key", "name", "where", "at", "status", ...}]
"""

import secrets

from dynamic.apps import KEPT

MINUTE, HOUR, DAY = 60, 3600, 86400
KEEP_DONE = 100
ACTIONS = {
    "found": ("ignore",),  # put in a group by the page, which settles it
    "fix": ("fix", "keep"),
    "missing": ("remove", "keep"),
    "stopped": ("remove", "keep"),
    "quiet": ("remove", "keep"),
    "unseen": ("remove", "keep"),
    "machine": ("dismiss",),
}
# What a waiting item becomes when it is dismissed: whatever leaves services.yaml as
# it is, so dismissing never changes or removes an entry. Nothing, for one found.
SET_ASIDE = {
    "found": "",
    "fix": "keep",
    "missing": "keep",
    "stopped": "keep",
    "quiet": "keep",
    "unseen": "keep",
    "machine": "dismiss",
}


def current(items: list) -> list:
    """Without the kinds of item an earlier version of the bin had."""
    return [item for item in items if item.get("kind") in ACTIONS]


def kept(app: dict) -> dict:
    return {key: app[key] for key in KEPT if key in app}


class Tank:
    def __init__(self, known: dict, items: list, options: dict, now: float):
        self.known, self.items, self.options, self.now = known, items, options, now
        self.items[:] = current(items)
        self.fresh = []  # what began waiting this round, for whoever is to be told

    # ————— Items —————

    def waiting(self, kind: str, key: str) -> dict | None:
        return next(
            (i for i in self.items if i["status"] == "waiting" and (i["kind"], i["key"]) == (kind, key)), None
        )

    def add(self, kind: str, key: str, app: dict, where: str = "", status: str = "waiting", **more) -> dict:
        item = {
            "id": secrets.token_hex(6),
            "kind": kind,
            "key": key,
            "name": app.get("name", ""),
            "where": where,
        }
        item.update(at=self.now, status=status, **more)
        if status != "waiting":
            item["done_at"] = self.now
        self.items.append(item)
        if status == "waiting":
            self.fresh.append(item)
        done = [i for i in self.items if i["status"] == "done"]
        for old in done[: max(0, len(done) - KEEP_DONE)]:
            self.items.remove(old)
        return item

    def settle(self, kind: str, key: str, outcome: str) -> bool:
        """What was waiting has answered itself."""
        item = self.waiting(kind, key)
        if item:
            item.update(status="done", outcome=outcome, done_at=self.now)
        return bool(item)

    def _drop(self, kind: str, key: str):
        self.items[:] = [
            i for i in self.items if not (i["status"] == "waiting" and (i["kind"], i["key"]) == (kind, key))
        ]

    def forget(self, key: str):
        self.known.pop(key, None)
        self.items[:] = [i for i in self.items if not (i["status"] == "waiting" and i["key"] == key)]

    def _due(self, entry: dict, flag: str, wait: float, kind: str, key: str) -> bool:
        """Whether something has gone on long enough to be asked about, once."""
        since = entry.setdefault(flag, self.now)
        return self.now - since >= wait and kind not in entry.get("kept", []) and not self.waiting(kind, key)

    def _over(self, entry: dict, flag: str, kind: str, key: str):
        """It stopped being so: nothing is left to ask."""
        if entry.pop(flag, None) is None:
            return
        self.settle(kind, key, "back")
        entry["kept"] = [each for each in entry.get("kept", []) if each != kind]

    # ————— Containers —————

    def containers(self, found: dict, running: dict, answered: set, machines: dict):
        """found: {key: app} for every container on the machines that answered.
        A stopped one publishes nothing: what it was is kept as it was."""
        for key, app in found.items():
            entry = self.known.setdefault(key, {"app": kept(app)})
            entry.pop("gone", None)
            if running.get(key, False):
                entry.pop("stopped", None)
                entry["app"] = kept(app)
            else:
                entry.setdefault("stopped", self.now)
        for key, entry in list(self.known.items()):
            machine = entry["app"].get("machine")
            if not key.startswith("c:") or key in found:
                continue
            if machine not in machines:
                self.forget(key)
            elif machine in answered:
                entry.setdefault("gone", self.now)

    def watch(self, paired: dict, machines: dict, silent: set = frozenset()):
        """paired: {container key: the entry it is}. Of those, one gone or stopped
        long enough waits to be removed from the file, unless its entry's
        notifications are off (silent); one that is no entry's is forgotten once it is gone
        long enough."""
        missing = self.options["missing_minutes"] * MINUTE
        for key, entry in list(self.known.items()):
            if not key.startswith("c:"):
                continue
            static, where = paired.get(key), machines.get(entry["app"].get("machine"), {}).get("name", "")
            for flag, kind in (("gone", "missing"), ("stopped", "stopped")):
                if flag not in entry:
                    self.settle(kind, key, "back")
                    entry["kept"] = [each for each in entry.get("kept", []) if each != kind]
                elif static is None:
                    self._drop(kind, key)
                    if flag == "gone" and self.now - entry["gone"] >= missing:
                        self.forget(key)
                        break
                elif key in silent:
                    self._drop(kind, key)
                else:
                    wait = missing if flag == "gone" else self.options["stopped_days"] * DAY
                    if self._due(entry, flag, wait, kind, key):
                        days = self.options["stopped_days"]
                        self.add(
                            kind, key, {"name": static["name"]}, where, static=_static(static), days=days
                        )

    # ————— What was found, the file, the machines —————

    def unplaced(self, apps: list[dict], noticed: set, entries: set = frozenset()) -> set:
        """apps: what was found that no entry is, and isn't ignored. entries: what
        was found that an entry is. What wasn't noticed before waits to be put in a
        group, unless it is in the background. What is an entry now is cleared;
        what waited and is gone is settled. Returns what is noticed now."""
        here = {app["key"] for app in apps}
        self.placed(entries)
        for app in apps:
            if app["key"] not in noticed and not app.get("background"):
                self.add("found", app["key"], app, app.get("where", ""), device=app["source"] == "device")
        for item in [i for i in self.items if i["status"] == "waiting" and i["kind"] == "found"]:
            if item["key"] not in here:
                self.settle("found", item["key"], "gone")
        return noticed | here

    def placed(self, keys: set):
        """What was found is in services.yaml now: whatever was said of it being
        found, waiting or done, is cleared."""
        self.items[:] = [i for i in self.items if not (i["kind"] == "found" and i["key"] in keys)]

    def offer(self, fixes: list[dict]):
        """fixes: [{"key": entry key, "found": key, "name", "was", "now", "static"}]:
        a change to an entry that isn't kept up to date."""
        wanted = {each["key"]: each for each in fixes}
        for key, fix in wanted.items():
            asked = self.waiting("fix", key)
            if (asked or {}).get("now") != fix["now"]:
                self._drop("fix", key)
                self.add("fix", key, fix, **{k: fix[k] for k in ("found", "was", "now", "static", "seen")})
        for item in [i for i in self.items if i["status"] == "waiting" and i["kind"] == "fix"]:
            if item["key"] not in wanted:
                self._drop("fix", item["key"])

    def updated(self, entry: dict, found: str, was: dict, now: dict):
        """An entry kept up to date was changed in the file."""
        more = {"found": found, "was": was, "now": now, "static": _static(entry)}
        self.add("fix", entry["key"], entry, status="done", outcome="updated", **more)

    def machines(self, heard: dict):
        """heard: {id: {"name", "ok"}}."""
        for ident, machine in heard.items():
            key = f"m:{ident}"
            entry = self.known.setdefault(key, {"app": {"name": machine["name"]}})
            if machine["ok"]:
                self._over(entry, "down", "machine", key)
                del self.known[key]
            elif self._due(entry, "down", self.options["missing_minutes"] * MINUTE, "machine", key):
                self.add("machine", key, entry["app"], machine["name"])
        for key in [key for key in self.known if key.startswith("m:") and key[2:] not in heard]:
            self.forget(key)

    def devices(self, paired: dict, silent: set):
        """paired: {device key: (the entry it is, the device as kept: "seen", "up",
        "network")}. One not seen for long enough waits to be removed from the file,
        unless its entry's notifications are off (silent)."""
        for key, (static, device) in paired.items():
            entry = self.known.get(key)
            if key in silent:
                self._drop("unseen", key)
                continue
            if device.get("up", True):
                if entry is not None:
                    self._over(entry, "unseen", "unseen", key)
                    del self.known[key]
                continue
            entry = self.known.setdefault(key, {"app": {"name": static["name"]}})
            entry.setdefault("unseen", device.get("seen", self.now))
            hours = self.options["unseen_hours"]
            if self._due(entry, "unseen", hours * HOUR, "unseen", key):
                self.add(
                    "unseen", key, static, device.get("network", ""), static=_static(static), hours=hours
                )
        for key in [key for key in self.known if key.startswith("d:") and key not in paired]:
            self.forget(key)

    def links(self, entries: dict, answers: dict, silent: set = frozenset()):
        """entries: {key: entry} for the entries that are no container or device.
        answers: {key: whether its address answered}, for those that were asked.
        silent: entries whose notifications are off, about which nothing waits."""
        for key in silent:
            self._drop("quiet", key)
        for key, up in answers.items():
            app = entries.get(key)
            entry = self.known.get(key)
            if app is None or key in silent or (up and entry is None):
                continue
            entry = self.known.setdefault(key, {"app": {"name": app["name"]}})
            if up:
                self._over(entry, "quiet", "quiet", key)
                del self.known[key]
            elif self._due(entry, "quiet", self.options["quiet_days"] * DAY, "quiet", key):
                self.add(
                    "quiet",
                    key,
                    app,
                    static=_static(app),
                    days=self.options["quiet_days"],
                    now=app.get("monitor") or app["href"],
                )
        for key in [key for key in self.known if key.startswith("s:") and key not in entries]:
            self.forget(key)

    # ————— Decisions —————

    def decide(self, ident: str, action: str) -> dict:
        """Returns the item; the caller does what it says to the file. Raises ValueError."""
        item = next((i for i in self.items if i["id"] == ident), None)
        undo = item is not None and action == "undo" and item.get("outcome") == "updated"
        if not item or (item["status"] != "waiting" and not undo):
            raise ValueError("That has been seen to already. Reload the list.")
        if not undo and action not in ACTIONS[item["kind"]]:
            raise ValueError("That can't be done with it.")
        if action == "keep" and item["kind"] != "fix":
            entry = self.known.setdefault(item["key"], {"app": {"name": item["name"]}})
            entry["kept"] = [*entry.get("kept", []), item["kind"]]
        if action == "dismiss":
            self.known.setdefault(item["key"], {"app": {"name": item["name"]}})["kept"] = ["machine"]
        if action == "remove":
            self.known.pop(item["key"], None)
        item.update(status="done", outcome="undone" if undo else action, done_at=self.now)
        return item


def _static(entry: dict) -> dict:
    """Where an entry is: enough to say so, and to find it in the file."""
    return {"key": entry["key"], "group": entry.get("group", ""), "name": entry["name"]}
