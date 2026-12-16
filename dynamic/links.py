"""Whether a service with no container still answers, for the entries that ask
to have it watched: those with a siteMonitor in services.yaml, which is visited
every five minutes so you are told when it stops answering. Nothing else is
called on: what has neither a container nor an HTTP monitor isn't watched."""

from concurrent.futures import ThreadPoolExecutor

import probes

EVERY = 300.0


def watched(rows: list[dict]) -> dict:
    """{key: entry} for the entries that are nothing found and have an HTTP monitor."""
    return {
        row["entry"]["key"]: row["entry"] for row in rows if not row["found"] and row["entry"].get("monitor")
    }


def ask(apps: dict) -> dict:
    """{key: {"up", "text"}}: how each one's HTTP monitor answered."""
    with ThreadPoolExecutor(max_workers=16) as pool:
        return dict(zip(apps, pool.map(probes.visit, (app["monitor"] for app in apps.values())), strict=True))
