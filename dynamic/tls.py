"""The connector's certificate, made from its token.

The connector serves HTTPS with it (connector.py). Tiles has the same token, so
it makes the same certificate and talks only to a connector that shows exactly
that one (machines.py): the token is never sent to anything else, and nothing
else can pass itself off as that machine's connector. No authority, domain name
or proxy is needed, and the certificate is the same however often the connector
is started again, as long as the token is.

An Ed25519 key signs the same way every time, so the certificate is the same to
the byte on both sides."""

import datetime
import functools
import hashlib
import hmac
import os

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.x509.oid import NameOID

NAME = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "tiles-connector")])
FROM = datetime.datetime(2026, 1, 1, tzinfo=datetime.UTC)
UNTIL = datetime.datetime(2126, 1, 1, tzinfo=datetime.UTC)


def _key(token: str) -> Ed25519PrivateKey:
    seed = hmac.new(token.encode(), b"tiles connector certificate", hashlib.sha256).digest()
    return Ed25519PrivateKey.from_private_bytes(seed)


@functools.lru_cache(maxsize=32)
def _certificate(token: str) -> x509.Certificate:
    key = _key(token)
    builder = x509.CertificateBuilder().subject_name(NAME).issuer_name(NAME).public_key(key.public_key())
    builder = builder.serial_number(1).not_valid_before(FROM).not_valid_after(UNTIL)
    return builder.sign(key, None)


@functools.lru_cache(maxsize=32)
def fingerprint(token: str) -> str:
    """What the connector with this token shows, as SHA-256 of its certificate."""
    return hashlib.sha256(_certificate(token).public_bytes(serialization.Encoding.DER)).hexdigest()


def write(token: str, folder: str) -> tuple[str, str]:
    """The certificate and its key as files in folder, for the connector to serve."""
    cert, key = os.path.join(folder, "connector.crt"), os.path.join(folder, "connector.key")
    with open(cert, "wb") as fh:
        fh.write(_certificate(token).public_bytes(serialization.Encoding.PEM))
    private = _key(token).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    with open(os.open(key, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as fh:
        fh.write(private)
    return cert, key
