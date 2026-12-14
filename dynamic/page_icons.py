"""What a web page says of itself: the icons it names, best first, in its head
and in the manifest it points to; and what it calls itself and says it is for,
which tell what kind of app it is."""

import json
import re
from html.parser import HTMLParser

SIZE = re.compile(r"(\d+)x\d+")


def _size(sizes, otherwise: int) -> int:
    found = SIZE.search(str(sizes or ""))
    return int(found.group(1)) if found else otherwise


SAYS = 200  # characters kept of what a page says of itself
NAMES = ("application-name", "apple-mobile-web-app-title", "og:site_name", "og:title")
ABOUT = ("description", "og:description")


class _Head(HTMLParser):
    def __init__(self):
        super().__init__()
        self.icons = []  # (how big, where)
        self.manifest = ""
        self.meta = {}
        self.title = ""
        self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data

    def handle_endtag(self, tag):
        self._in_title = self._in_title and tag != "title"

    def handle_starttag(self, tag, attrs):
        if tag == "title" and not self.title:
            self._in_title = True
        if tag == "meta":
            meta = dict(attrs)
            said = str(meta.get("name") or meta.get("property") or "").lower()
            if said in (*NAMES, *ABOUT) and meta.get("content"):
                self.meta.setdefault(said, str(meta["content"]))
            return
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


def _manifest(found) -> dict:
    try:
        said = json.loads(found[2].decode("utf-8", "replace")) if found and found[0] == 200 else {}
    except (ValueError, AttributeError):
        return {}
    return said if isinstance(said, dict) else {}


def _from_manifest(said: dict) -> list[tuple[int, str]]:
    listed = said.get("icons") if isinstance(said.get("icons"), list) else []
    return [
        (_size(each.get("sizes"), 64), each["src"])
        for each in listed
        if isinstance(each, dict) and each.get("src")
    ]


def _plain(text) -> str:
    return " ".join(str(text or "").split())[:SAYS]


def read(page: str, fetch) -> dict:
    """{"icons": addresses as the page wrote them, "name", "description"}.
    fetch(address) reads the manifest; a manifest's own addresses are taken as
    the page's, which is where they nearly always are."""
    head = _Head()
    try:
        head.feed(page)
        head.close()  # what is still held, such as a title never closed
    except (ValueError, AssertionError):
        pass
    said = _manifest(fetch(head.manifest)) if head.manifest else {}
    icons = [*head.icons, *_from_manifest(said)]
    named = [said.get("name"), said.get("short_name"), *map(head.meta.get, NAMES), head.title]
    about = [said.get("description"), *map(head.meta.get, ABOUT)]
    return {
        # Bigger than a tile needs is only slower.
        "icons": [href for _, href in sorted(icons, key=lambda each: (each[0] > 512, -each[0]))],
        "name": next((_plain(each) for each in named if _plain(each)), ""),
        "description": next((_plain(each) for each in about if _plain(each)), ""),
    }


def icons_named(page: str, fetch) -> list[str]:
    return read(page, fetch)["icons"]
