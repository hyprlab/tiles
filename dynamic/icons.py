"""An icon for each app: from the library of logos when it has one by the app's
name, else the one the app shows for itself (look.py), kept here."""

import hashlib
import os
import time

from flask import abort, send_from_directory

from dynamic.look import ICON_MAX, kind_of

LIBRARY_FOR = 3600.0
MIME = {"svg": "image/svg+xml", "ico": "image/x-icon", "jpg": "image/jpeg"}


class AppIcons:
    def __init__(self, folder: str, tree):
        self.folder = folder
        self.tree = tree  # a function: the library's files, by kind
        self._library = (0.0, set())

    def _names(self) -> set[str]:
        at, names = self._library
        if time.monotonic() - at > LIBRARY_FOR or not at:
            try:
                names = {str(name).removesuffix(".svg") for name in (self.tree()[0] or {}).get("svg", [])}
            except Exception:  # noqa: BLE001 - without the library there are still the apps' own
                names = set()
            # An empty answer is asked for again soon: the network may be back.
            self._library = (time.monotonic() if names else 0.0, names)
        return names

    def from_library(self, slugs: list[str]) -> str:
        """ "plex.svg" for the first of these the library has, as Homepage names it."""
        names = self._names()
        return next((f"{slug}.svg" for slug in slugs if slug in names), "")

    def keep(self, key: str, kind: str, data: bytes) -> str:
        """Where the page finds it from now on; "" if it is no picture."""
        if kind_of(data) != kind or len(data) > ICON_MAX:
            return ""
        os.makedirs(self.folder, exist_ok=True)
        name = (
            f"{hashlib.sha256(key.encode()).hexdigest()[:16]}-{hashlib.sha256(data).hexdigest()[:8]}.{kind}"
        )
        with open(os.path.join(self.folder, name), "wb") as fh:
            fh.write(data)
        return f"/api/dynamic/icon/{name}"

    def forget(self, address: str):
        try:
            os.remove(os.path.join(self.folder, os.path.basename(address)))
        except OSError:
            pass

    def serve(self, name: str):
        kind = name.rsplit(".", 1)[-1]
        if not os.path.isfile(os.path.join(self.folder, os.path.basename(name))):
            abort(404)
        resp = send_from_directory(
            self.folder, os.path.basename(name), mimetype=MIME.get(kind, f"image/{kind}"), max_age=31536000
        )
        # It came from an app, not from here: as a picture and nothing more.
        resp.headers["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
        resp.headers["X-Content-Type-Options"] = "nosniff"
        return resp
