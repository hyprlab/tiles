"""The dashboard: what is on it besides the services and bookmarks themselves.

It starts from Homepage's own files beside services.yaml, so an existing
install looks familiar: settings.yaml for the title and the layout, widgets.yaml
for what stands at the top, docker.yaml for where containers are. What is chosen
in Settings > Dashboard is kept in this app's settings and wins over them. How it
looks is dashboard_style.py.
Homepage's files are only read here, never written.
"""

import json
import os
import threading

import requests
import yaml
from flask import Blueprint, Response, jsonify, request

import dashboard_style
import host_stats
import probes
import weather

ENGINES = {
    "duckduckgo": ("DuckDuckGo", "https://duckduckgo.com/?q="),
    "google": ("Google", "https://www.google.com/search?q="),
    "bing": ("Bing", "https://www.bing.com/search?q="),
    "brave": ("Brave", "https://search.brave.com/search?q="),
    "baidu": ("Baidu", "https://www.baidu.com/s?wd="),
}
EVERYTHING = {"cpu": True, "memory": True, "disks": ["/"]}
# With no widgets.yaml at all there is no Homepage to take after.
FRESH_START = {"clock": True, "resources": EVERYTHING, "weather": None, "search": "", "custom": ""}
# Shown or not. heading, down, peek (the card by a link the pointer rests on,
# dash-peek.js) and siteUp (a site monitor's chip while the site answers) are on
# until someone turns them off; what the others are to begin with is up to
# widgets.yaml.
SWITCHES = ("heading", "down", "peek", "siteUp", "clock", "resources")
WEATHER = ("openmeteo", "openweathermap", "weatherapi")


def read_yaml(folder: str, name: str):
    """A file's contents, or None if it's missing, empty or broken."""
    try:
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            return yaml.safe_load(fh)
    except (OSError, ValueError, yaml.YAMLError):
        return None


def _resources(found: list[dict]) -> dict | None:
    if not found:
        return None
    disks = [each["disk"] for each in found if each.get("disk")]
    flat = [path for disk in disks for path in (disk if isinstance(disk, list) else [disk])]
    return {
        "cpu": any(each.get("cpu") for each in found),
        "memory": any(each.get("memory") for each in found),
        "disks": [str(path) for path in flat],
    }


def _place(found: list[dict]) -> dict | None:
    for each in found:
        try:
            spot = {"latitude": float(each["latitude"]), "longitude": float(each["longitude"])}
        except (KeyError, TypeError, ValueError):
            continue
        units = "imperial" if each.get("units") == "imperial" else "metric"
        return {"name": str(each.get("label") or ""), "units": units, **spot}
    return None


def from_widgets(widgets) -> dict:
    """What widgets.yaml puts at the top of the page, for the kinds shown here."""
    if not isinstance(widgets, list):
        return dict(FRESH_START)

    def of(*kinds):
        named = (pair for each in widgets if isinstance(each, dict) for pair in each.items())
        return [options or {} for kind, options in named if kind in kinds and isinstance(options or {}, dict)]

    search = (of("search") or [{}])[0]
    provider = search.get("provider")
    provider = provider[0] if isinstance(provider, list) and provider else provider
    custom = str(search.get("url") or "") if provider == "custom" else ""
    return {
        "clock": bool(of("datetime")),
        "resources": _resources(of("resources")),
        "weather": _place(of(*WEATHER)),
        "search": "custom" if custom else provider if provider in ENGINES else "",
        "custom": custom,
    }


def layout_of(settings: dict) -> dict:
    """settings.yaml's layout: which groups come first, and their shape."""
    layout = settings.get("layout")
    if isinstance(layout, list):  # an older spelling: one group to a dash
        layout = {
            name: options for each in layout if isinstance(each, dict) for name, options in each.items()
        }
    groups = []
    for name, options in (layout if isinstance(layout, dict) else {}).items():
        options = options if isinstance(options, dict) else {}
        columns = options.get("columns")
        groups.append(
            {
                "name": str(name),
                "row": options.get("style") == "row",
                "columns": min(max(columns, 1), 8) if isinstance(columns, int) else 4,
                "header": options.get("header") is not False,
                "icon": str(options.get("icon") or ""),
                "iconsOnly": bool(options.get("iconsOnly")),
            }
        )
    return {"groups": groups}


def cleaned(choice: dict) -> dict:
    """What Settings > Dashboard may change, checked. Raises ValueError."""
    result = {}
    if "title" in choice:
        result["title"] = str(choice["title"] or "").strip()[:80]
    for switch in SWITCHES:
        if switch in choice:
            result[switch] = bool(choice[switch])
    if "search" in choice:
        if choice["search"] not in ("", "custom", *ENGINES):
            raise ValueError("Choose one of the search engines in the list.")
        result["search"] = choice["search"]
    if "weather" in choice:
        result["weather"] = _place([choice["weather"] or {}]) or False
        if choice["weather"] and not result["weather"]:
            raise ValueError("That place has no position on the map. Choose one from the list.")
        if result["weather"]:
            result["weather"]["name"] = str(choice["weather"].get("name") or "")[:120]
    return result


def custom_css(folder: str) -> int | None:
    """When Homepage's custom.css was written, or None if it says nothing."""
    try:
        found = os.stat(os.path.join(folder, "custom.css"))
    except OSError:
        return None
    return int(found.st_mtime) if found.st_size else None


class Dashboard:
    def __init__(self, services_path, settings):
        self.services_path = services_path  # a function: another file can be chosen in the app
        self.settings = settings
        self.rounds = probes.Rounds()
        self._lock = threading.Lock()

    def folder(self) -> str:
        return os.path.dirname(self.services_path())

    def options(self) -> dict:
        folder = self.folder()
        ours = self.settings.get("dashboard", {})
        theirs = read_yaml(folder, "settings.yaml")
        theirs = theirs if isinstance(theirs, dict) else {}
        found = from_widgets(read_yaml(folder, "widgets.yaml"))
        if "resources" in ours:
            found["resources"] = (found["resources"] or EVERYTHING) if ours["resources"] else None
        for key in ("clock", "weather", "search"):
            found[key] = ours.get(key, found[key])
        custom = found.pop("custom")
        name, url = ENGINES.get(found["search"]) or ("the web", custom)
        return {
            **found,
            "title": ours.get("title") or str(theirs.get("title") or ""),
            "engine": {"name": name, "url": url} if found["search"] and url else None,
            "engines": [{"id": key, "name": each[0]} for key, each in ENGINES.items()]
            + ([{"id": "custom", "name": "The one in widgets.yaml"}] if custom else []),
            "heading": ours.get("heading", True),
            "down": ours.get("down", True),
            "peek": ours.get("peek", True),
            "siteUp": ours.get("siteUp", True),
            "target": str(theirs.get("target") or "_blank"),
            "layout": layout_of(theirs),
            "customCss": custom_css(folder),
            # As it is, as it would be had nothing been chosen here, and what was.
            "style": {
                **dashboard_style.DEFAULTS,
                **dashboard_style.from_homepage(theirs),
                **ours.get("style", {}),
            },
            "unstyled": {**dashboard_style.DEFAULTS, **dashboard_style.from_homepage(theirs)},
            "chosen": ours.get("style", {}),
        }

    def change(self, choice: dict) -> dict:
        wanted = cleaned(choice)
        style = dashboard_style.cleaned(choice.get("style") or {})
        with self._lock:
            ours = {**self.settings.get("dashboard", {}), **wanted}
            if "style" in choice:
                ours["style"] = style if choice.get("replace") else {**ours.get("style", {}), **style}
            self.settings.set(dashboard=ours)
        return self.options()

    def _checked(self):
        folder, file = os.path.split(self.services_path())
        servers = read_yaml(folder, "docker.yaml")
        return read_yaml(folder, file), servers if isinstance(servers, dict) else {}, folder

    def status(self, now: bool = False, group: str = "", name: str = "") -> dict:
        """What every check answered. now: asked again at once; with a group and a
        name, only that service's."""
        services, servers, folder = self._checked()
        if not name:
            return self.rounds.run(services, servers, folder, now=now)
        # One in a group inside a group shows in the outer one's.
        config = service_in(services, group, name) or service_in(services, None, name)
        if config is None:
            raise ValueError(f"There is no {name} in {group}. Reload the page.")
        return self.rounds.again(config, services, servers, folder)

    def following(self, within: float):
        """The answers of a round begun within that many seconds, as they come."""
        return self.rounds.latest(*self._checked(), within).follow()

    def blueprint(self) -> Blueprint:
        bp = Blueprint("dashboard", __name__)

        @bp.get("/api/dashboard")
        def options():
            return jsonify(self.options())

        @bp.post("/api/dashboard")
        def change():
            try:
                return jsonify(self.change(request.get_json(silent=True) or {}))
            except ValueError as err:
                return jsonify(error=str(err)), 400
            except OSError as err:
                return jsonify(error=f"Couldn't save the setting: {err}"), 500

        @bp.get("/api/dashboard/status")
        def status():
            # A line of what is in so far, then a line as each answer comes.
            parts = self.following(request.args.get("within", probes.FRESH, type=float))
            lines = (json.dumps(part) + "\n" for part in parts)
            return Response(lines, mimetype="application/x-ndjson", headers={"X-Accel-Buffering": "no"})

        @bp.post("/api/dashboard/status")
        def status_now():
            asked = request.get_json(silent=True) or {}
            try:
                return jsonify(self.status(True, str(asked.get("group", "")), str(asked.get("name", ""))))
            except ValueError as err:
                return jsonify(error=str(err)), 400

        @bp.get("/api/dashboard/resources")
        def resources():
            return jsonify(host_stats.read(self.options()["resources"] or {}))

        @bp.get("/api/dashboard/weather")
        def current_weather():
            place = self.options()["weather"]
            return jsonify(weather=weather.now_at(place) if place else None)

        @bp.get("/api/dashboard/places")
        def places():
            name = request.args.get("name", "").strip()
            try:
                return jsonify(places=weather.find(name) if len(name) > 1 else [])
            except (requests.RequestException, KeyError, ValueError):
                return jsonify(error="Couldn't look that up with Open-Meteo. Try again later."), 502

        return bp


def service_in(node, group: str | None, name: str) -> dict | None:
    """The settings of the service called name in the group called group (any, for
    None), groups inside groups too, as services.yaml has them."""
    for named in node if isinstance(node, list) else []:
        for key, value in named.items() if isinstance(named, dict) else []:
            if not isinstance(value, list):
                continue
            if group is None or key == group:
                for item in value:
                    found = item.get(name) if isinstance(item, dict) else None
                    if isinstance(found, dict):
                        return found
            inside = service_in(value, group, name)
            if inside is not None:
                return inside
    return None
