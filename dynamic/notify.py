"""Telling someone who isn't looking at the page: what begins to wait in the tank
is posted to an address of their choosing. As JSON, with the words under every
name the usual receivers look for (Discord, Slack, Gotify, a webhook of one's own),
or as plain text for ntfy."""

import logging

import requests

from dynamic.tank_words import described

log = logging.getLogger(__name__)


def send(options: dict, items: list[dict]) -> bool:
    """Whether it was sent. Never raises: a round goes on without it."""
    url = options.get("notify_url")
    if not url or not items:
        return False
    told = [described(item) for item in items]
    title = told[0]["title"] if len(told) == 1 else f"{len(told)} things changed on your machines"
    message = "\n".join(f"{each['title']}. {each['text']}" for each in told)
    try:
        if options.get("notify_format") == "text":
            headers = {"Title": title.encode("ascii", "replace").decode(), "Tags": "tiles"}
            resp = requests.post(url, data=message.encode(), headers=headers, timeout=8)
        else:
            body = {"title": f"Tiles: {title}", "message": message, "text": message, "content": message}
            resp = requests.post(url, json=body, timeout=8)
        return resp.ok
    except requests.RequestException:
        log.warning("Couldn't post to the address for notifications")
        return False
