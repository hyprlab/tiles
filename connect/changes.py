"""Changing one service in services.yaml for another app. It says what it
thinks the service is now: when that is no longer so, nothing is written and it
is told, so an edit made here is never written over."""

import re
from urllib.parse import urlsplit, urlunsplit

import yaml_model
from connect import services
from connect.services import Refused
from dynamic import entries
from yaml_store import FileChanged

LONGEST = {"name": 200, "url": 500, "description": 500, "icon": 300, "ip": 45}
SETTING = {"url": "href", "description": "description", "icon": "icon"}
GONE = "That service is no longer in Tiles."
CHANGED = "This was changed in Tiles in the meantime."
FIXED = "Tiles can't change that part of this service. Change it in services.yaml."


def _clean(changes) -> dict:
    """The values to write, each checked."""
    if not isinstance(changes, dict) or not changes or changes.keys() - LONGEST.keys():
        raise Refused(f"Send changes to any of {', '.join(LONGEST)}.")
    said = {name: " ".join(str(value or "").split()) for name, value in changes.items()}
    for name, value in said.items():
        if len(value) > LONGEST[name]:
            raise Refused(f"That {name} is longer than {LONGEST[name]} characters.")
    if said.get("name") == "":
        raise Refused("A service needs a name.")
    if "ip" in said and not services.numbered(said["ip"]):
        raise Refused(f"{said['ip'] or 'Nothing'} isn't an IP address.")
    if said.get("url") and not re.match(r"https?://[^\s/]", said["url"], re.I):
        raise Refused("An address starts with http:// or https://.")
    return said


def _moved(value, old: str, new: str):
    """The same address, bare or in a URL, at the new IP; anything else as it is."""
    if not isinstance(value, str):
        return value
    if services.numbered(value) == old:
        return new
    if services.numbered(services.host_of(value)) != old:
        return value
    parts = urlsplit(value)
    user, at, _ = parts.netloc.rpartition("@")
    host = f"[{new}]" if ":" in new else new
    netloc = user + at + host + (f":{parts.port}" if parts.port else "")
    return urlunsplit((parts.scheme, netloc, *parts[2:]))


def _move(config: dict, old: str, new: str):
    """Everywhere the entry has its address: its page, its ping, its site
    monitor, and where its widgets ask."""
    for key in ("href", "ping", "siteMonitor"):
        if config.get(key):
            config[key] = _moved(config[key], old, new)
    widgets = [config.get("widget"), *(config.get("widgets") or [])]
    for widget in widgets:
        if isinstance(widget, dict) and widget.get("url"):
            widget["url"] = _moved(widget["url"], old, new)


def _write(item: dict, said: dict, ip: str):
    config = item["config"]
    for name, key in SETTING.items():
        if said.get(name):
            config[key] = said[name]
        elif name in said:
            config.pop(key, None)
    if "ip" in said:
        _move(config, ip, services.numbered(said["ip"]))
    if "name" in said:
        item["name"] = said["name"]


class Changes:
    def __init__(self, dyn, told: services.Services):
        self.dyn, self.told = dyn, told

    def _find(self, ident: str) -> dict:
        found = next((each for each in self.told.all() if each["id"] == ident), None)
        if found is None:
            raise Refused(GONE, 404)
        return found

    def _key(self, ident: str, model: dict) -> str:
        ids = self.told.ids(entries.static_apps(model))
        return next((key for key, each in ids.items() if each == ident), "")

    def change(self, ident: str, changes, was) -> dict:
        """The service as it is afterwards. was: what it is thought to be now."""
        said, was = _clean(changes), was if isinstance(was, dict) else {}
        with self.dyn.lock:
            service = self._find(ident)
            if said.keys() - set(service["may"]):
                raise Refused(FIXED)
            if any((service["fields"][name] or "") != (was.get(name) or "") for name in said):
                raise Refused(CHANGED, 409)
            self._save(ident, said, service["fields"]["ip"])
            return self._find(ident)

    def _save(self, ident: str, said: dict, ip: str):
        store = self.dyn.writer.store()
        now = store.contents()
        model = yaml_model.parse(now["text"])
        key = self._key(ident, model)
        item = entries.item_of(model, key)
        if item is None:
            raise Refused(FIXED)
        _write(item, said, ip)
        try:
            store.save(model, mtime=now["mtime"])
        except FileChanged as err:
            raise Refused(CHANGED, 409) from err
        new = next(k for k, _, _, _, each, _ in entries.walk(model) if each is item)
        # Known by its id still, however much of it changed at once.
        self.told.know(ident, next(each for each in entries.static_apps(model) if each["key"] == new))
        self._keep_links(key, new, item)

    def _keep_links(self, key: str, new: str, item: dict):
        """Which container or device it is goes by its name and address: that goes along."""
        links = self.dyn.get("links", {})
        href = str(item["config"].get("href") or "")
        mine = {found: link for found, link in links.items() if link.get("entry") == key}
        if mine:
            links.update({found: {**link, "entry": new, "at": href} for found, link in mine.items()})
            self.dyn.kept.set(links=links)

    def remove(self, ident: str):
        with self.dyn.lock:
            if not self._find(ident)["may"]:
                raise Refused(FIXED)
            key = self._key(ident, self.told.model())
            if not self.dyn.writer.change([], (key,)):
                raise Refused(CHANGED, 409)
