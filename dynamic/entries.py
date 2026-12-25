"""The entries of services.yaml, each with a key that stays its own while its
name does: "s:services:Plex", or "s:services:Plex#2" for a second of that name.
And finding one of them again in the file, to change it or take it out."""

from dynamic import catalog

KIND = "services"


def _entries(items, group: str):
    """(name, settings, group, items it is in) for every entry, in groups inside groups too."""
    for item in items or []:
        config = item.get("config")
        if isinstance(config, list):
            for each in config:
                if isinstance(each, dict):
                    inner = [{"name": str(name), "config": value} for name, value in each.items()]
                    yield from _entries(inner, group)
        else:
            yield str(item.get("name") or ""), config if isinstance(config, dict) else {}, group, item


def walk(model: dict):
    """(key, name, settings, group name, the item as the model has it, its group)
    for every entry."""
    taken = {}
    for group in model.get("groups", []):
        for name, config, where, item in _entries(group.get(KIND), str(group.get("name") or "")):
            taken[name] = taken.get(name, 0) + 1
            key = f"s:{KIND}:{name}" + ("" if taken[name] == 1 else f"#{taken[name]}")
            yield key, name, config, where, item, group


def static_apps(model: dict) -> list[dict]:
    """services.yaml's entries. model: what yaml_model.parse() gives."""
    return [
        {
            "key": key,
            "source": KIND,
            "group": where,
            "name": name,
            "href": str(config.get("href") or ""),
            "icon": str(config.get("icon") or ""),
            "description": str(config.get("description") or ""),
            "abbr": str(config.get("abbr") or ""),
            "container": str(config.get("container") or ""),
            "monitor": str(config.get("siteMonitor") or ""),
            "ping": str(config.get("ping") or ""),
            "slugs": [catalog.slug(name)],
        }
        for key, name, config, where, _, _ in walk(model)
    ]


def _is_plain(item: dict) -> bool:
    return isinstance(item.get("config"), dict) and bool(item.get("name"))


def plain(model: dict) -> set[str]:
    """The keys of the entries that can be changed: a group inside a group is
    read from but not written to."""
    return {
        key for key, _, _, _, item, group in walk(model) if _is_plain(item) and item in group.get(KIND, [])
    }


def item_of(model: dict, key: str) -> dict | None:
    """The entry with this key as the model has it, to change; None when it
    isn't there, or isn't a plain one."""
    found = next((item for each, _, _, _, item, _ in walk(model) if each == key), None)
    return found if found is not None and _is_plain(found) else None


def settings_of(model: dict, key: str) -> dict | None:
    """The settings of that entry, to change."""
    item = item_of(model, key)
    return item["config"] if item else None


def take_out(model: dict, key: str) -> bool:
    """Take the entry with this key out of its group. Whether it was there."""
    for each, _, _, _, item, group in walk(model):
        if each == key and item in group.get(KIND, []):
            group[KIND].remove(item)
            return True
    return False
