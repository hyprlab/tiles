"""What another app is told of each service: what services.yaml says of it, and
of the container or device it is, what tells it from another."""

import hashlib
import ipaddress
import json
from urllib.parse import urlsplit

import yaml

from connect import identity
from dynamic import entries, follow

FOUND = ("source", "name", "container", "image", "category", "level", "ip", "mac", "hosts", "stack")
UNREADABLE = "Tiles can't read its services.yaml right now."
FIELDS = ("name", "url", "ip", "description", "icon")  # what may be changed from there


class Refused(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message, self.status = message, status


def numbered(text: str) -> str:
    try:
        return str(ipaddress.ip_address(str(text or "").strip("[] ")))
    except ValueError:
        return ""


def host_of(address: str) -> str:
    try:
        return (urlsplit(str(address or "")).hostname or "").lower()
    except ValueError:
        return ""


def ip_of(entry: dict) -> str:
    """The address in numbers the entry itself has: its ping's, or its page's."""
    ping = entry["ping"]
    return numbered(ping) or numbered(host_of(ping)) or numbered(host_of(entry["href"]))


def _fields(entry: dict, found: dict) -> dict:
    """The parts another app keeps too. None: not known, or only Homepage can say."""
    href = entry["href"]
    return {
        "name": entry["name"],
        "url": None if follow.VARIABLE in href else href,
        "ip": ip_of(entry) or found.get("ip") or None,
        "description": entry["description"],
        "icon": entry["icon"],
        "mac": found.get("mac") or None,
        "container": found.get("container") or entry["container"] or None,
    }


def _told(row: dict, ident: str, plain: bool, by_id: dict) -> dict:
    entry, found = row["entry"], row["found"] or {}
    machine = by_id.get(found.get("machine"), {})
    may = [name for name in FIELDS if name != "ip" or ip_of(entry)] if plain else []
    return {
        "id": ident,
        "group": entry["group"],
        "fields": _fields(entry, found),
        # A group inside a group is read here but never written.
        "may": may,
        "found": {key: found[key] for key in FOUND if found.get(key)} or None,
        "machine": {key: machine.get(key, "") for key in ("name", "address", "ip")} if machine else None,
    }


class Services:
    def __init__(self, dyn, access):
        self.dyn, self.access = dyn, access

    def ids(self, listed: list[dict]) -> dict:
        """{entry key: id}, kept when anything about them changed."""
        before = self.access.kept.get("ids", {})
        ids, after = identity.settle(before, listed, self.dyn.clock())
        if after != before:
            self.access.kept.set(ids=after)
        return ids

    def know(self, ident: str, entry: dict):
        """What a service is from now on, as it was just changed here."""
        self.access.kept.set(ids={**self.access.kept.get("ids", {}), ident: identity.seen(entry)})

    def model(self) -> dict:
        """services.yaml, or Refused when it can't be read, so nobody takes that
        for an empty one."""
        try:
            return self.dyn.writer.store().read()
        except (OSError, ValueError, yaml.YAMLError) as err:
            raise Refused(UNREADABLE, 503) from err

    def all(self) -> list[dict]:
        with self.dyn.lock:
            model = self.model()
            by_id = self.dyn.by_id()
            rows = self.dyn.paired(by_id=by_id).rows
            ids, plain = self.ids([row["entry"] for row in rows]), entries.plain(model)
            return [_told(row, ids[row["entry"]["key"]], row["entry"]["key"] in plain, by_id) for row in rows]


def revision(told: dict) -> str:
    return hashlib.sha256(json.dumps(told, sort_keys=True).encode()).hexdigest()[:20]
