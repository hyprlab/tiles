"""The holding tank: what changed on the machines, and what waits for a decision.

Every round, what was found is compared with what was known. What only adds or
corrects is done at once, or held, as the options say, and written down either way.
Nothing is ever taken off the dashboard here: an app that is gone, or stopped for
days, or a service that no longer answers, stays where it is and waits in the tank
until someone says to remove it or keep it.

    known   {key: {"app": the app as last accepted, "gone": since, "stopped": since,
                   "quiet": since, "down": since, "held": bool, "kept": [...]}}
    items   [{"id", "kind", "key", "name", "where", "at", "status", "was", "now", ...}]
"""

import secrets

from dynamic.apps import KEPT

MINUTE, DAY = 60, 86400
WATCHED = ("name", "href")
KEEP_DONE = 100
ACTIONS = {
    "new": ("add", "hide"),
    "changed": ("use", "keep"),
    "missing": ("remove", "keep"),
    "stopped": ("remove", "keep"),
    "fix": ("fix", "keep"),
    "quiet": ("remove", "keep"),
    "machine": ("dismiss",),
}


def kept(app: dict) -> dict:
    return {key: app[key] for key in KEPT if key in app}


class Tank:
    def __init__(self, known: dict, items: list, options: dict, now: float):
        self.known, self.items, self.options, self.now = known, items, options, now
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

    def containers(self, found: dict, running: dict, answered: set, machines: dict, baseline=()):
        """found: {key: app} for every container on the machines that answered.
        baseline: the machines heard from for the first time, whose apps are
        where things start and not news."""
        for key, app in found.items():
            where = machines[app["machine"]]["name"]
            if key not in self.known:
                self.known[key] = {"app": kept(app)}
                self._announce(key, app, where, quiet=app["machine"] in baseline)
            else:
                self._seen(key, app, where, running.get(key, False))
        for key, entry in list(self.known.items()):
            machine = entry["app"].get("machine")
            if not key.startswith("c:") or key in found:
                continue
            if machine not in machines:
                self.forget(key)
            elif machine in answered:
                self._absent(key, entry, machines[machine]["name"])

    def _announce(self, key: str, app: dict, where: str, quiet: bool = False):
        """Something for the dashboard that wasn't on it."""
        if quiet or app["background"]:
            return
        if self.options["additions"] == "ask":
            self.known[key]["held"] = True
            self.add("new", key, app, where)
        else:
            self.add("added", key, app, where, status="done", outcome="added", done_at=self.now)

    def _seen(self, key: str, app: dict, where: str, running: bool):
        entry = self.known[key]
        self._over(entry, "gone", "missing", key)
        if not running:
            # Stopped, it publishes nothing: what it was is kept as it was.
            days = self.options["stopped_days"]
            shown = not entry["app"]["background"] and not entry.get("held")
            if shown and self._due(entry, "stopped", days * DAY, "stopped", key):
                self.add("stopped", key, entry["app"], where, days=days)
            return
        self._over(entry, "stopped", "stopped", key)
        self._changes(key, entry, app, where)

    def _changes(self, key: str, entry: dict, app: dict, where: str):
        was = entry["app"]
        if was["background"] and not app["background"]:
            entry["app"] = kept(app)
            self._announce(key, app, where)
            return
        changed = {field: app[field] for field in WATCHED if app[field] != was[field]}
        entry["app"] = {**kept(app), **{field: was[field] for field in changed}}
        if not changed:
            self._drop("changed", key)
            entry.pop("declined", None)
        elif self.options["changes"] != "ask" or app["background"] or entry.get("held"):
            before = {field: was[field] for field in changed}
            entry["app"].update(changed)
            if not app["background"] and not entry.get("held"):
                self.add(
                    "changed",
                    key,
                    app,
                    where,
                    status="done",
                    outcome="updated",
                    done_at=self.now,
                    was=before,
                    now=changed,
                )
        elif changed != entry.get("declined") and (self.waiting("changed", key) or {}).get("now") != changed:
            self._drop("changed", key)
            self.add("changed", key, was, where, was={field: was[field] for field in changed}, now=changed)

    def _absent(self, key: str, entry: dict, where: str):
        wait = self.options["missing_minutes"] * MINUTE
        unseen = entry["app"]["background"] or entry.get("held")
        if unseen:
            # Nothing shows it, so nothing is lost with it.
            if self.now - entry.setdefault("gone", self.now) >= wait:
                self.forget(key)
        elif self._due(entry, "gone", wait, "missing", key):
            self.add("missing", key, entry["app"], where)

    # ————— Machines, and the files —————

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

    def addresses(self, apps: list[dict]):
        """A service whose address in the file is out of date."""
        wrong = {app["key"]: app for app in apps if app.get("fix")}
        for key, app in wrong.items():
            asked = self.waiting("fix", key)
            declined = self.known.get(key, {}).get("declined_fix")
            if app["fix"] != declined and (asked or {}).get("now") != app["fix"]:
                self._drop("fix", key)
                self.add("fix", key, app, static=app["static"], was=app["href"], now=app["fix"])
        for item in [
            i for i in self.items if i["status"] == "waiting" and i["kind"] == "fix" and i["key"] not in wrong
        ]:
            self._drop("fix", item["key"])

    def links(self, entries: dict, answers: dict):
        """entries: {key: app} for the services with no container. answers:
        {key: whether its address answered}, for those that were asked."""
        for key, up in answers.items():
            app = entries.get(key)
            entry = self.known.get(key)
            if app is None or (up and entry is None):
                continue
            entry = self.known.setdefault(key, {"app": {"name": app["name"]}})
            if up:
                self._over(entry, "quiet", "quiet", key)
                del self.known[key]
            elif self._due(entry, "quiet", self.options["quiet_days"] * DAY, "quiet", key):
                static = {"kind": app["source"], "group": app["group"], "name": app["name"]}
                self.add("quiet", key, app, static=static, days=self.options["quiet_days"], now=app["href"])
        for key in [key for key in self.known if key.startswith("s:") and key not in entries]:
            self.forget(key)

    # ————— Decisions —————

    def decide(self, ident: str, action: str) -> dict:
        """Returns the item, with "effect": "hide" or "forget" when the caller has
        something of its own to do for the app. Raises ValueError."""
        item = next((i for i in self.items if i["id"] == ident and i["status"] == "waiting"), None)
        if not item:
            raise ValueError("That has been decided already. Reload the list.")
        if action not in ACTIONS[item["kind"]]:
            raise ValueError("That can't be done with it.")
        entry = self.known.get(item["key"], {})
        effect = getattr(self, f"_{action}")(item, entry)
        item.update(status="done", outcome=action, done_at=self.now)
        return {**item, "effect": effect}

    def _add(self, _item, entry):
        entry.pop("held", None)

    def _hide(self, _item, entry):
        entry.pop("held", None)
        return "hide"

    def _use(self, item, entry):
        entry["app"].update(item["now"])
        entry.pop("declined", None)

    def _keep(self, item, entry):
        if item["kind"] == "changed":
            entry["declined"] = item["now"]
        elif item["kind"] == "fix":
            entry["declined_fix"] = item["now"]
        else:
            entry["kept"] = [*entry.get("kept", []), item["kind"]]

    def _remove(self, item, entry):
        if item["kind"] == "stopped":
            return "hide"  # its container is still there, and would be found again
        self.known.pop(item["key"], None)
        return "forget"

    def _fix(self, item, entry):
        # The page changes the file, and saves it a moment later. A round in
        # between still finds the old address there: it was asked about already.
        entry["declined_fix"] = item["now"]

    def _dismiss(self, item, entry):
        entry["kept"] = [*entry.get("kept", []), item["kind"]]
