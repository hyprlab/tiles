"""The icons a web page names for itself, best first: in its head, and in the
manifest it points to."""

import json
import re
from html.parser import HTMLParser

SIZE = re.compile(r"(\d+)x\d+")


def _size(sizes, otherwise: int) -> int:
    found = SIZE.search(str(sizes or ""))
    return int(found.group(1)) if found else otherwise


class _Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.icons = []  # (how big, where)
        self.manifest = ""

    def handle_starttag(self, tag, attrs):
        link = dict(attrs)
        rel = str(link.get("rel") or "").lower()
        href = link.get("href")
        if tag != "link" or not href:
            return
        if "manifest" in rel.split():
            self.manifest = href
        elif "icon" in rel and "mask" not in rel:
            # A drawing is as big as it needs to be; one for a phone's home screen is 180.
            otherwise = 512 if href.split("?")[0].endswith(".svg") else 180 if "apple" in rel else 32
            self.icons.append((_size(link.get("sizes"), otherwise), href))


def _from_manifest(found) -> list[tuple[int, str]]:
    try:
        listed = json.loads(found[2].decode("utf-8", "replace")).get("icons") or []
    except (ValueError, AttributeError):
        return []
    return [
        (_size(each.get("sizes"), 64), each["src"])
        for each in listed
        if isinstance(each, dict) and each.get("src")
    ]


def icons_named(page: str, fetch) -> list[str]:
    """Addresses as the page wrote them. fetch(address) reads the manifest; a
    manifest's own addresses are taken as the page's, which is where they nearly
    always are."""
    head = _Head()
    try:
        head.feed(page)
    except (ValueError, AssertionError):
        pass
    icons = list(head.icons)
    if head.manifest:
        found = fetch(head.manifest)
        icons += _from_manifest(found) if found and found[0] == 200 else []
    # Bigger than a tile needs is only slower.
    return [href for _, href in sorted(icons, key=lambda each: (each[0] > 512, -each[0]))]
