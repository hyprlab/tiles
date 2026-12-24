"""The icon files in the folder Homepage serves at /icons: a person's own
uploads, and the icon of an app added from Found services, which services.yaml
can only name once it is there."""

import logging
import os

LISTED = {".png", ".svg", ".ico", ".jpg", ".webp", ".gif"}
log = logging.getLogger(__name__)


def as_picture(resp):
    """It came from an app or a person, not from here: a picture and nothing more,
    so a script in an SVG opened by its address doesn't run."""
    resp.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; sandbox"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    return resp


def _names(name: str):
    """ "plex.png", then "plex-1.png", "plex-2.png" and on."""
    base, ext = os.path.splitext(name)
    yield name
    number = 1
    while True:
        yield f"{base}-{number}{ext}"
        number += 1


class IconUploads:
    def __init__(self, folder: str, added):
        self.folder = folder
        self.added = added  # a function: Homepage has to restart to show this file

    def _path(self, name: str) -> str:
        return os.path.join(self.folder, name)

    def free_name(self, name: str) -> str:
        return next(each for each in _names(name) if not os.path.exists(self._path(each)))

    def _is(self, name: str, data: bytes) -> bool:
        try:
            with open(self._path(name), "rb") as fh:
                return fh.read() == data
        except OSError:
            return False

    def keep(self, name: str, data: bytes) -> str:
        """The address of a file with this in it, the one that is there already if
        there is one by this name; "" when the folder can't be written to."""
        name = next(
            each for each in _names(name) if self._is(each, data) or not os.path.exists(self._path(each))
        )
        if not os.path.exists(self._path(name)):
            try:
                with open(self._path(name), "wb") as fh:
                    fh.write(data)
            except OSError:
                log.warning("An icon couldn't be written to %s", self.folder)
                return ""
            self.added(name)
        return f"/icons/{name}"
