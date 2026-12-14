"""The entries of services.yaml and bookmarks.yaml as apps, each with the type
it can be told to be: by what is known of the app; for an address on the
internet, as something on the web; or by words in its name and description.
apps.merge() joins each to its container, if it has one."""

from urllib.parse import urlsplit

from dynamic import catalog


def _entries(items, group: str):
    """(name, settings, group) for every entry, those in a group inside a group too."""
    for item in items or []:
        config = item.get("config")
        if isinstance(config, list):
            inside = [
                {"name": str(name), "config": value}
                for each in config
                if isinstance(each, dict)
                for name, value in each.items()
            ]
            yield from _entries(inside, group)
        else:
            yield str(item.get("name") or ""), config if isinstance(config, dict) else {}, group


def static_apps(kind: str, model: dict) -> list[dict]:
    """A file's entries as apps. model: what yaml_model.parse() gives."""
    found, taken = [], {}
    for group in model.get("groups", []):
        for name, config, where in _entries(group.get(kind), str(group.get("name") or "")):
            taken[name] = taken.get(name, 0) + 1
            entry = catalog.known(catalog.entry_slugs(name, config.get("icon")))
            href = str(config.get("href") or "")
            typed = entry["category"] if entry else ""
            found.append(
                {
                    "key": f"s:{kind}:{name}" + ("" if taken[name] == 1 else f"#{taken[name]}"),
                    "source": kind,
                    "group": where,
                    "name": name,
                    "href": href,
                    "icon": str(config.get("icon") or ""),
                    "description": str(config.get("description") or ""),
                    "abbr": str(config.get("abbr") or ""),
                    "container": str(config.get("container") or ""),
                    "monitor": str(config.get("siteMonitor") or ""),
                    "category": typed,
                    "typed": "catalog" if typed else "",
                    "slugs": [catalog.slug(name)],
                }
            )
    return _by_words(_on_the_web(found))


def _domain(href: str) -> str:
    """example.com, of https://plex.example.com: near enough to tell whose it is."""
    try:
        host = (urlsplit(href).hostname or "").lower()
    except ValueError:
        host = ""
    return ".".join(host.split(".")[-2:])


def _on_the_web(entries: list[dict]) -> list[dict]:
    """What has no type yet and an address on the internet is on the web, unless
    that is a domain of one's own: one that also serves apps people run themselves."""
    own = {_domain(each["href"]) for each in entries if each["category"] not in ("", "web")}
    for each in entries:
        if (
            not each["category"]
            and catalog.kind_by_address(each["href"])
            and _domain(each["href"]) not in own
        ):
            each["category"], each["typed"] = "web", "address"
    return entries


def _by_words(entries: list[dict]) -> list[dict]:
    for each in entries:
        if not each["category"]:
            each["category"] = catalog.kind_by_words(f"{each['name']} {each['description']}")
            each["typed"] = "words" if each["category"] else ""
    return entries
