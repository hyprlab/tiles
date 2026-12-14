"""Asking a language model in the background, so a slow one never holds up a
round: what each kind of app is (advice.py), and which entry each device is
(advice_pairs.py). What it answers is kept by the round after: as "advised" and
"advised_pairs"."""

import threading

from dynamic import advice, advice_pairs, catalog

EVERY = advice.EVERY  # seconds between asks


class Adviser:
    """inline: ask at once, for the tests."""

    def __init__(self, inline: bool = False):
        self.at = 0.0  # when it was last asked
        self.error = ""  # how that went, for the settings
        self.inline = inline
        self._busy = False
        self._done = None

    def reset(self):
        self.at, self.error = 0.0, ""

    def due(self, chosen: dict, now: float) -> bool:
        return chosen.get("ai_provider", "off") != "off" and not self._busy and now - self.at >= EVERY

    def start(self, chosen: dict, key: str, shown: list[dict], get, now: float):
        """shown: what Dynamic._merged gives; get: Dynamic.get, for what is kept."""
        jobs = {}
        apps = advice.wanted(shown, get("advised", {}))
        if apps:
            signed = {app["key"]: advice.signature(app) for app in apps}
            looked = get("looked", {})

            def kinds():
                said = advice.ask(chosen, key, apps, catalog.categories(), looked)
                return {each: {"kind": kind, "sig": signed[each]} for each, kind in said.items()}

            jobs["advised"] = kinds
        devices, entries, listed = advice_pairs.wanted(shown, get("advised_pairs", {}))
        if devices:
            jobs["advised_pairs"] = lambda: advice_pairs.ask(chosen, key, devices, entries, listed)
        if jobs:
            self.at, self._busy = now, True
            self._run(jobs)

    def _run(self, jobs: dict):
        def run():
            found, error = {}, ""
            try:
                for name, job in jobs.items():
                    try:
                        found[name] = job()
                    except advice.Unanswered as err:
                        error = str(err)
            finally:
                self._done, self._busy = (found, error), False

        if self.inline:
            run()
        else:
            threading.Thread(target=run, name="advice", daemon=True).start()

    def take(self, kept, get):
        """Keeps what it answered, once it has answered."""
        done, self._done = self._done, None
        if done is None:
            return
        found, self.error = done
        for name, answer in found.items():
            if answer:
                kept.set(**{name: {**get(name, {}), **answer}})
