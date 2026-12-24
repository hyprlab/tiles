"""The app as the browser suite runs it: it looks for services.yaml in the config
folder alone. In real use every mount is searched, for up to six seconds; here that
would be the whole of whichever machine the tests run on, GitHub's included.

The machines are stood in for by files beside the config
folder: machines/<address>.json holds what the machine at that address is running,
and one with no file doesn't answer. machines/clock holds how many seconds later
it is than it really is, for what only happens after a while.
"""

import faulthandler
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

import discovery

discovery._real_mount_points = lambda: []

from app import app, dynamic  # noqa: E402 - gunicorn serves it
from dynamic import links, machines, scan  # noqa: E402

from .stalls import STACKS  # noqa: E402

LAB = Path(os.environ["HOMEPAGE_CONFIG_DIR"]).parent / "machines"
LOGOS = ["plex.svg", "sonarr.svg"]
FAVICON = (
    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M4 4h16v16H4z" fill="#c50"/></svg>'
)

# Its threads, written down when a page is slow to load (stalls.py).
faulthandler.register(STACKS, open(os.environ["STACKS_FILE"], "a"), all_threads=True)  # noqa: SIM115 - kept open


def _survey(machine, docker):
    told = LAB / f"{urlsplit(machine['url']).hostname}.json"
    if not told.exists():
        raise machines.Unreachable(
            f"Nothing answers at {machine['url']}. Check that the connector is running."
        )
    return {
        "version": scan.VERSION,
        "host": {"name": told.stem.split(".")[0]},
        "containers": json.loads(told.read_text()),
        "encrypted": machine["url"].startswith("https://"),
    }


def _around(machine, docker):
    """machines/<address>.devices.json: what the machine finds on its network."""
    told = LAB / f"{urlsplit(machine['url']).hostname}.devices.json"
    if not told.exists():
        raise machines.Unreachable("This machine's connector doesn't look around its network.")
    return {"gateway": "10.0.0.1", "devices": json.loads(told.read_text())}


def _look(machine, docker, ident, port):
    """Only the container called attic shows an icon of its own."""
    return {"web": None, "icon": ("svg", FAVICON) if ident.startswith("attic") else None}


def _later() -> float:
    try:
        return float((LAB / "clock").read_text())
    except (OSError, ValueError):
        return 0.0


machines.scan = _survey
machines.discover = _around
machines.pulse = lambda machine, targets: {}  # between looks, the devices say nothing
machines.look = _look
links.on_this_network = lambda href: False
dynamic.clock = lambda: time.time() + _later()
dynamic.icons.tree = lambda: ({"svg": LOGOS}, False)


@app.post("/test/dynamic/forget")
def forget_dynamic():
    """As it was before anything was set up."""
    with dynamic.lock:
        for key in dynamic.kept.all():
            dynamic.kept.set(**{key: None})
        dynamic.found_at, dynamic.around = 0.0, {}
        dynamic.live, dynamic.heard, dynamic.answers, dynamic.at, dynamic.asked_at = {}, {}, {}, 0.0, 0.0
    return {"ok": True}
