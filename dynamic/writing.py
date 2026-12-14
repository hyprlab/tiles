"""Changing services.yaml from here: an entry kept up to date that follows what
it is, a change agreed to in the bin, an entry removed there. Through yaml_store,
like every write, so it is backed up first and written whole; and only if the
file is as it was read, so nobody's edit in the meantime is lost. The page,
which has the file open, takes the new version (save.js, catchUp)."""

import logging

import yaml

import yaml_model
from dynamic import entries
from yaml_store import FileChanged

log = logging.getLogger(__name__)


class Writer:
    def __init__(self, store):
        self.store = store  # a function: the ServicesStore of the file in use now

    def change(self, changes: list[tuple[str, dict]], removed: tuple = ()) -> set[str]:
        """changes: (entry key, {setting: value}); removed: entry keys to take out.
        Returns the keys of the entries that were written; none when the file
        couldn't be read or written, or changed while it was."""
        if not changes and not removed:
            return set()
        store = self.store()
        try:
            found = store.contents()
            model = yaml_model.parse(found["text"])
        except (OSError, ValueError, yaml.YAMLError):
            log.warning("services.yaml couldn't be read to change it")
            return set()
        done = set()
        for key, change in changes:
            settings = entries.settings_of(model, key)
            if settings is not None:
                settings.update(change)
                done.add(key)
        done |= {key for key in removed if entries.take_out(model, key)}
        if not done:
            return set()
        try:
            store.save(model, mtime=found["mtime"])
        except (FileChanged, OSError, ValueError):
            log.warning("services.yaml changed while it was being changed; tried again next round")
            return set()
        return done
