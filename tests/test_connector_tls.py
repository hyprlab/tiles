"""The connector over HTTPS, with a certificate made from its token: Tiles talks
only to the connector that has the same token, says nothing to any other, and a
machine kept from before connectors spoke HTTPS is asked that way first."""

import http.server
import json
import ssl
import threading

import pytest

from dynamic import machines, scan, tls

TOKEN = "t" * 48


class Connector(http.server.BaseHTTPRequestHandler):
    heard: list = []

    def do_GET(self):
        Connector.heard.append(self.headers.get("Authorization", ""))
        body = json.dumps({"version": scan.VERSION, "containers": []}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        pass  # a handshake Tiles refused, as it should


def serve(tmp_path, secure: bool) -> str:
    server = Server(("127.0.0.1", 0), Connector)
    if secure:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(*tls.write(TOKEN, str(tmp_path)))
        server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"127.0.0.1:{server.server_address[1]}"


@pytest.fixture(autouse=True)
def nobody_heard():
    Connector.heard = []


def machine(url: str, token: str = TOKEN) -> dict:
    return {"id": "nas", "name": "nas", "url": url, "token": token}


def test_the_certificate_is_the_same_every_time_for_one_token():
    first = tls.fingerprint(TOKEN)
    tls.fingerprint.cache_clear()
    tls._certificate.cache_clear()
    assert tls.fingerprint(TOKEN) == first != tls.fingerprint("u" * 48)


def test_every_version_makes_the_same_certificate():
    """Tiles and its connectors are updated one at a time. Another certificate from
    a new release of cryptography, by a single byte, would part them."""
    assert tls.fingerprint(TOKEN) == "5de94595175851ef997dfa45d020c695f44a21009f9e9f5df6514cea647c911a"


def test_tiles_talks_only_to_the_connector_with_its_token(tmp_path):
    where = serve(tmp_path, secure=True)
    found = machines.scan(machine(f"https://{where}"), None)
    assert found["encrypted"] is True and Connector.heard == [f"Bearer {TOKEN}"]
    # A connector showing another certificate is told nothing, not even the token.
    with pytest.raises(machines.Unreachable, match="has a different token"):
        machines.scan(machine(f"https://{where}", "u" * 48), None)
    assert Connector.heard == [f"Bearer {TOKEN}"]


def test_a_machine_kept_from_before_is_asked_over_https_first(tmp_path):
    secure = serve(tmp_path, secure=True)
    assert machines.scan(machine(f"http://{secure}"), None)["encrypted"] is True
    # A connector from before HTTPS is still asked, as it was.
    plain = serve(tmp_path, secure=False)
    assert machines.scan(machine(f"http://{plain}"), None)["encrypted"] is False


def test_the_connector_serves_https_unless_told_not_to(monkeypatch):
    monkeypatch.setenv("TILES_TOKEN", TOKEN)
    import importlib

    import dynamic.connector as module

    started = []
    for secure in ("1", "0"):
        monkeypatch.setenv("TILES_CONNECTOR_TLS", secure)
        module = importlib.reload(module)
        monkeypatch.setattr(module.os, "execvp", lambda _, args: started.append(args))
        module.main()
    secure_args, plain_args = started
    assert "--certfile" in secure_args and "--keyfile" in secure_args
    assert "--certfile" not in plain_args
