"""What Docker says is on a machine, cut down to what a dashboard needs.

This runs beside the Docker socket: in the connector on another machine, and in
Tiles itself for the machine it is on. It only reads. Nothing that can hold a
secret is passed on: no environment, no command line, and of the labels only the
ones named here.
"""

import re

from discovery import Docker, DockerError

VERSION = 1

LABELS = {
    *(f"homepage.{name}" for name in ("group", "name", "icon", "href", "description")),
    *(f"tiles.{name}" for name in ("name", "icon", "href", "description", "section", "hide", "category")),
    *(f"org.opencontainers.image.{name}" for name in ("title", "description", "url")),
    *(f"com.docker.compose.{name}" for name in ("project", "service", "container-number")),
    "net.unraid.docker.webui",
    "net.unraid.docker.icon",
    "caddy",
}
# Where a proxy serves it. Its middlewares and services can name passwords.
ROUTER = re.compile(r"traefik\.http\.routers\.[^.]+\.(rule|tls|entrypoints)")
HEALTH = re.compile(r"\((healthy|unhealthy|health: starting)\)")
LOOPBACK = ("127.", "::1")


def _ports(found) -> list[dict]:
    """The TCP ports published on the machine, each once. local: only the
    machine itself can reach it."""
    ports = {}
    for port in found or []:
        public = port.get("PublicPort")
        if port.get("Type") != "tcp" or not public:
            continue
        local = str(port.get("IP") or "").startswith(LOOPBACK)
        before = ports.get(public)
        ports[public] = {
            "public": public,
            "private": port.get("PrivatePort") or public,
            "local": local and (before is None or before["local"]),
        }
    return [ports[public] for public in sorted(ports)]


def record(found: dict) -> dict:
    """One container from Docker's list, as it is passed on."""
    labels = found.get("Labels") or {}
    status = str(found.get("Status") or "")
    health = HEALTH.search(status)
    return {
        "id": str(found.get("Id") or "")[:12],
        "name": str((found.get("Names") or [""])[0]).lstrip("/"),
        "image": str(found.get("Image") or ""),
        "state": str(found.get("State") or ""),
        "health": health.group(1).removeprefix("health: ") if health else "",
        "status": status,
        "network": str((found.get("HostConfig") or {}).get("NetworkMode") or ""),
        "ports": _ports(found.get("Ports")),
        "labels": {
            key: str(value) for key, value in labels.items() if key in LABELS or ROUTER.fullmatch(key)
        },
    }


def _listening(docker: Docker, ident: str) -> list[int]:
    """On the machine's own network nothing is published: what the image says
    it listens on is the nearest there is."""
    try:
        exposed = (docker.inspect(ident).get("Config") or {}).get("ExposedPorts") or {}
    except DockerError:
        return []
    return sorted(int(port.split("/")[0]) for port in exposed if port.endswith("/tcp"))


def _host(docker: Docker) -> dict:
    try:
        info = docker.get_json("/info")
    except DockerError:
        return {"name": "", "os": "", "docker": ""}
    return {
        "name": str(info.get("Name") or ""),
        "os": str(info.get("OperatingSystem") or ""),
        "docker": str(info.get("ServerVersion") or ""),
    }


def survey(docker: Docker) -> dict:
    """Every container on the machine, running or not. Raises DockerError."""
    containers = [record(each) for each in docker.containers()]
    for each in containers:
        if each["network"] == "host" and each["state"] == "running":
            each["ports"] = [
                {"public": p, "private": p, "local": False} for p in _listening(docker, each["id"])
            ]
    return {"version": VERSION, "host": _host(docker), "containers": containers}
