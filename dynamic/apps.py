"""What a container is, as an app on a dashboard: what to call it and where its
page is. And the entries of services.yaml and bookmarks.yaml as apps too, each
joined to its container when it has one, so nothing is shown twice."""

import re
from urllib.parse import urlsplit

from dynamic import catalog

# The ports a page is likeliest on, when nothing says which.
WEB_PORTS = (80, 443, 8080, 8443, 3000, 8000, 5000, 9000, 9443, 8081, 8888)
SECURE = (443, 8443, 9443)
HOST_RULE = re.compile(r"Host\(\s*`([^`]+)`")
UNRAID_PORT = re.compile(r"\[PORT:(\d+)\]")
TRUE = ("1", "true", "yes", "on")
REPLACED = re.compile(r"[0-9a-f]{12}_.+")
NUMBERED = re.compile(r"[\d.]+|.*:.*")  # an address in numbers, of either kind
# What goes in the list of apps that is kept: the rest changes by the minute.
KEPT = (
    *("key", "source", "machine", "container", "image", "stack", "name", "href", "icon", "description"),
    *("category", "slugs", "names", "background", "port", "ports", "hint"),
)


def _made_up(container: dict) -> bool:
    """Whether Compose named it, as project-service-1, and nobody else did."""
    labels = container["labels"]
    project, service = (
        labels.get("com.docker.compose.project", ""),
        labels.get("com.docker.compose.service", ""),
    )
    return bool(project and service) and bool(
        re.fullmatch(rf"{re.escape(project)}[-_]{re.escape(service)}[-_]\d+", container["name"])
    )


def key_of(machine_id: str, container: dict) -> str:
    """The same from one container to the one that replaces it: the name it was
    given, or its place in its Compose project when Compose made the name up."""
    if not _made_up(container):
        return f"c:{machine_id}:{container['name']}"
    labels = container["labels"]
    number = labels.get("com.docker.compose.container-number", "1")
    key = f"c:{machine_id}:{labels['com.docker.compose.project']}/{labels['com.docker.compose.service']}"
    return key + ("" if number == "1" else f"/{number}")


def pretty(name: str) -> str:
    """ "uptime-kuma" -> "Uptime Kuma"."""
    words = [word for word in re.split(r"[-_.\s]+", name) if word]
    return " ".join(word if word != word.lower() else word.capitalize() for word in words)


def _own_name(container: dict) -> str:
    """The name someone gave it, not the one Compose made up."""
    labels = container["labels"]
    if not _made_up(container):
        return container["name"]
    service = labels["com.docker.compose.service"]
    return labels["com.docker.compose.project"] if catalog.slug(service) in catalog.VAGUE else service


def _proxied(labels: dict) -> str:
    """Where a proxy serves it, by Traefik's or Caddy's labels."""
    rules = {key: value for key, value in labels.items() if key.startswith("traefik.http.routers.")}
    host = next((found.group(1) for found in map(HOST_RULE.search, rules.values()) if found), "")
    if host:
        secure = any(
            key.endswith(".tls") or "secure" in value or "https" in value for key, value in rules.items()
        )
        return f"{'https' if secure else 'http'}://{host}"
    first = labels.get("caddy", "").replace(",", " ").split()
    return (first[0] if "://" in first[0] else f"https://{first[0]}") if first else ""


def web_port(container: dict, entry: dict | None, seen: dict | None) -> tuple[dict, str] | None:
    """(port, scheme) for the page: the one that was seen answering, else the one
    the app is known for, else the likeliest of those published."""
    ports = [port for port in container["ports"] if not port["local"]]
    if not ports:
        return None
    by_private = {port["private"]: port for port in ports}
    if seen and seen["private"] in by_private:
        return by_private[seen["private"]], seen["scheme"]
    wanted = [entry["port"]] if entry and entry["port"] else []
    port = next((by_private[p] for p in (*wanted, *WEB_PORTS) if p in by_private), ports[0])
    return port, "https" if port["private"] in SECURE else "http"


def address(machine: dict, container: dict, entry: dict | None, seen: dict | None) -> str:
    labels = container["labels"]
    said = labels.get("tiles.href") or labels.get("homepage.href") or _proxied(labels)
    host = machine.get("address") or ""
    if said or not host:
        return said
    unraid = labels.get("net.unraid.docker.webui", "")
    if unraid:
        return UNRAID_PORT.sub(lambda found: found.group(1), unraid).replace("[IP]", host)
    found = web_port(container, entry, seen)
    return f"{found[1]}://{host}:{found[0]['public']}" if found else ""


def from_container(machine: dict, container: dict, key: str, seen: dict | None = None) -> dict:
    """One container as an app. seen: what look.py found, if it has looked."""
    labels = container["labels"]
    own = _own_name(container)
    # What someone called it says more than the image, when it is a name that is known.
    named, image = catalog.slug(own), catalog.image_slugs(container["image"])
    slugs = list(dict.fromkeys([named, *image] if catalog.known([named]) else [*image, named]))
    entry = catalog.known(slugs)
    href = address(machine, container, entry, seen)
    port = web_port(container, entry, seen)
    return {
        "key": key,
        "source": "container",
        "machine": machine["id"],
        "container": container["name"],
        "image": container["image"],
        "stack": labels.get("com.docker.compose.project", ""),
        "name": labels.get("tiles.name")
        or labels.get("homepage.name")
        or (entry["name"] if entry else pretty(own)),
        "href": href,
        "icon": labels.get("tiles.icon")
        or labels.get("homepage.icon")
        or labels.get("net.unraid.docker.icon", ""),
        "description": labels.get("tiles.description") or labels.get("homepage.description", ""),
        "category": entry["category"] if entry else "",
        "slugs": [*([entry["icon"]] if entry else []), *slugs],
        "names": [catalog.slug(entry["name"]) if entry else "", *slugs],
        "background": _in_the_background(labels, entry, href),
        "port": port[0]["private"] if port else (entry or {}).get("port"),
        "ports": [each["public"] for each in container["ports"] if not each["local"]],
        "hint": labels.get("tiles.section") or labels.get("homepage.group", ""),
    }


def _in_the_background(labels: dict, entry: dict | None, href: str) -> bool:
    """Not for a dashboard unless someone says: it has no page, or it is there
    to serve the other apps."""
    hide = labels.get("tiles.hide", "").lower()
    if hide:
        return hide in TRUE
    return not href or bool(entry and entry["category"] == catalog.BACKGROUND)


def live(container: dict) -> dict:
    """What changes by the minute: {"id", "running", "up", "text"}."""
    running = container["state"] == "running"
    health = container["health"]
    text = (
        health.capitalize()
        if running and health in ("unhealthy", "starting")
        else container["state"].capitalize()
    )
    return {"id": container["id"], "running": running, "up": running and health != "unhealthy", "text": text}


def from_machine(machine: dict, containers: list[dict], seen: dict) -> tuple[list[dict], dict]:
    """(the apps, {key: what changes by the minute}) for everything on a machine.
    seen: {key: what look.py found}."""
    apps, now = [], {}
    for container in containers:
        key = key_of(machine["id"], container)
        # While Compose replaces a container the old one stands beside the new,
        # under a name that begins with its id: that one is on its way out.
        if REPLACED.fullmatch(container["name"]) or key in now:
            continue
        apps.append(from_container(machine, container, key, seen.get(key)))
        now[key] = live(container)
    return apps, now


# ————— services.yaml and bookmarks.yaml —————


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
            entry = catalog.known([catalog.slug(name)])
            found.append(
                {
                    "key": f"s:{kind}:{name}" + ("" if taken[name] == 1 else f"#{taken[name]}"),
                    "source": kind,
                    "group": where,
                    "name": name,
                    "href": str(config.get("href") or ""),
                    "icon": str(config.get("icon") or ""),
                    "description": str(config.get("description") or ""),
                    "abbr": str(config.get("abbr") or ""),
                    "container": str(config.get("container") or ""),
                    "monitor": str(config.get("siteMonitor") or ""),
                    "category": entry["category"] if entry else "",
                    "slugs": [catalog.slug(name)],
                }
            )
    return found


def _where(href: str) -> tuple[str, int | None]:
    try:
        parts = urlsplit(href)
        return (parts.hostname or "").lower(), parts.port
    except ValueError:
        return "", None


def _hosts(machine: dict) -> set[str]:
    return {str(machine.get(key) or "").lower() for key in ("address", "name")} - {""}


def _is(entry: dict, app: dict, machines: dict, how: str) -> bool:
    """Whether a file's entry and a container are the same app, by one test."""
    host, port = _where(entry["href"])
    here = _hosts(machines.get(app["machine"], {}))
    if how == "container":
        return bool(entry["container"]) and entry["container"] == app["container"]
    if how == "address":
        return bool(port) and port in app["ports"] and host in here
    # By name, unless its address is plainly another machine's. Behind a proxy
    # it has a name of its own, which says nothing either way.
    elsewhere = bool(NUMBERED.fullmatch(host)) and host not in here
    return not elsewhere and entry["slugs"][0] in (catalog.slug(app["name"]), *app.get("names", []))


def _joined(entry: dict, app: dict, machines: dict) -> dict:
    """The container, shown the way its entry in the file says."""
    host, port = _where(entry["href"])
    moved = host in _hosts(machines.get(app["machine"], {})) and port not in (None, *app["ports"])
    said = {key: entry[key] for key in ("name", "href", "icon", "description", "abbr") if entry[key]}
    return {
        **app,
        **said,
        "background": False,
        "category": app["category"] or entry["category"],
        "static": {"kind": entry["source"], "group": entry["group"], "name": entry["name"]},
        # The file has an address on this machine that nothing there answers at any more.
        "fix": app["href"] if moved and app["href"] != entry["href"] else "",
    }


def merge(entries: list[dict], apps: list[dict], machines: dict) -> list[dict]:
    """Every app once: a service that is one of the containers is shown as that
    container, by the surest test first."""
    left = {app["key"]: app for app in apps}
    found, waiting = [], [entry for entry in entries if entry["source"] == "services"]
    for how in ("container", "address", "name"):
        for entry in list(waiting):
            app = next((app for app in left.values() if _is(entry, app, machines, how)), None)
            if app:
                found.append(_joined(entry, left.pop(app["key"]), machines))
                waiting.remove(entry)
    alone = [entry for entry in entries if entry["source"] != "services" or entry in waiting]
    return [*found, *left.values(), *alone]
