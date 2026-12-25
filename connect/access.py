"""Who may ask: one token, in a link made in Settings > Punchdown and pasted
there. Only its hash is kept, so the link is shown once."""

import hashlib
import hmac
import re
import secrets
import time
from urllib.parse import urlsplit

from app_settings import Settings

PREFIX = "tiles_"
LOOPBACK = re.compile(r"localhost|127(\.\d+){3}|\[?::1\]?|0\.0\.0\.0", re.I)


def _hash(token: str) -> str:
    # Plain SHA-256 is enough: a token is 256 random bits, not a password.
    return hashlib.sha256(token.encode()).hexdigest()


class Access:
    def __init__(self, data_dir: str, own_ip, clock=time.time):
        self.kept = Settings(data_dir, "connect.json")
        self.own_ip = own_ip  # a function: this machine's address, or ""
        self.clock = clock
        self.asked_at = 0.0  # when the other app last asked, since the start

    def make(self, origin: str) -> str:
        """A new link, which ends the one before it. Raises OSError."""
        token = PREFIX + secrets.token_urlsafe(32)
        self.kept.set(token=_hash(token), app=None)
        self.asked_at = 0.0
        return f"{self._reached(origin)}/#{token}"

    def _reached(self, origin: str) -> str:
        """Where the page was opened, as another container could reach it: its
        localhost is itself."""
        parts = urlsplit(origin)
        host = parts.hostname or ""
        if LOOPBACK.fullmatch(host) and self.own_ip():
            port = f":{parts.port}" if parts.port else ""
            return f"{parts.scheme}://{self.own_ip()}{port}"
        return f"{parts.scheme}://{parts.netloc}"

    def let_in(self, header: str) -> bool:
        kind, _, sent = str(header or "").partition(" ")
        kept = self.kept.get("token", "")
        if not kept or kind.lower() != "bearer":
            return False
        if not hmac.compare_digest(kept, _hash(sent.strip())):
            return False
        self.asked_at = self.clock()
        return True

    @property
    def may_change(self) -> bool:
        return bool(self.kept.get("may_change", True))

    def allow(self, on: bool):
        self.kept.set(may_change=bool(on))

    def met(self, url: str):
        """Where the other app is, for a link to it."""
        parts = urlsplit(str(url or "")[:300])
        if parts.scheme in ("http", "https") and parts.hostname:
            self.kept.set(app=f"{parts.scheme}://{parts.netloc}")

    def end(self):
        self.kept.set(token=None, app=None)
        self.asked_at = 0.0

    def shown(self) -> dict:
        """What Settings shows. asked: seconds since it last asked, None when it hasn't."""
        return {
            "made": bool(self.kept.get("token")),
            "app": self.kept.get("app", ""),
            "asked": max(0, round(self.clock() - self.asked_at)) if self.asked_at else None,
            "may_change": self.may_change,
        }
