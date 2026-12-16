"""Whether a service with no container still answers, which is all that can be
told of one. Only what is on the network here is asked, or what its entry in
services.yaml asks to have watched (siteMonitor): the rest of the internet is not
called on every five minutes to see if it is still there."""

import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit

import probes

EVERY = 300.0


def on_this_network(href: str) -> bool:
    """Whether an address is a private one, by its number or what its name stands for."""
    try:
        host = urlsplit(href).hostname or ""
        found = {each[4][0] for each in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)}
        return bool(found) and all(ipaddress.ip_address(each.split("%")[0]).is_private for each in found)
    except (OSError, ValueError):
        return False


def _target(app: dict) -> str:
    return app.get("monitor") or (app["href"] if on_this_network(app["href"]) else "")


def alone(rows: list[dict], unchecked: set) -> dict:
    """The entries with an address that are nothing found, but those taken off
    the check: all that can be told of one is whether it answers."""
    return {
        row["entry"]["key"]: row["entry"]
        for row in rows
        if not row["found"] and row["entry"]["href"] and row["entry"]["key"] not in unchecked
    }


def ask(apps: dict) -> dict:
    """{key: {"up", "text"}} for those of these apps that may be asked."""
    with ThreadPoolExecutor(max_workers=16) as pool:
        targets = dict(zip(apps, pool.map(_target, apps.values()), strict=True))
        wanted = {key: target for key, target in targets.items() if target}
        return dict(zip(wanted, pool.map(probes.visit, wanted.values()), strict=True))
