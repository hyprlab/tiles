"""The connector: what Tiles may ask of another machine, and nothing more.

It runs on each machine whose containers the Dynamic Dashboard shows, from the same
image as Tiles:

    docker rm -f tiles-connector 2>/dev/null
    docker run -d --name tiles-connector --restart unless-stopped --pull always --network host \\
      -v /var/run/docker.sock:/var/run/docker.sock:ro \\
      -e TILES_TOKEN=... -e TILES_CONNECTOR_PORT=5599 hyprlab/tiles python -m dynamic.connector

It answers three questions, to whoever has the token: is it there, what is running
(scan.py), and what does one app look like (look.py). Two more, what devices are
on its network (discover.py) and whether the ones Tiles names still answer
(pulse.py), only when its machine says so, with -e TILES_DISCOVER=1. It never
changes anything: of Docker it only ever asks to read, and there is no route here
that takes a command.

It speaks HTTPS, with a certificate made from its token (tls.py), which Tiles
expects and accepts no other. -e TILES_CONNECTOR_TLS=0 has it speak plain HTTP,
for a proxy in front of it that has a certificate of its own.
"""

import base64
import hmac
import os
import re
import sys
import tempfile

from flask import Flask, jsonify, request

from discovery import Docker, DockerError
from dynamic import discover, look, pulse, scan, tls

TOKEN = os.environ.get("TILES_TOKEN", "")
PORT = int(os.environ.get("TILES_CONNECTOR_PORT") or "5599")
SECURE = os.environ.get("TILES_CONNECTOR_TLS", "1") != "0"
OFF = (
    "This machine's connector doesn't look around its network. "
    "Run it again with -e TILES_DISCOVER=1, as the command in Settings > Machines has it."
)
MIN_TOKEN = 24
IDENT = re.compile(r"[0-9a-f]{12,64}")

app = Flask(__name__)
docker = Docker(timeout=10)


@app.before_request
def only_with_the_token():
    sent = request.headers.get("Authorization", "")
    right = len(TOKEN) >= MIN_TOKEN and hmac.compare_digest(sent.encode(), f"Bearer {TOKEN}".encode())
    if request.endpoint == "health" or right:
        return None
    return jsonify(error="That isn't this connector's token."), 401


@app.errorhandler(DockerError)
def no_docker(err):
    return jsonify(error=f"The connector can't ask Docker: {err}"), 502


@app.get("/v1/health")
def health():
    return jsonify(ok=True, version=scan.VERSION)


@app.get("/v1/scan")
def containers():
    return jsonify(scan.survey(docker))


@app.get("/v1/look/<ident>")
def one(ident):
    if not IDENT.fullmatch(ident):
        return jsonify(error="That is no container's id."), 400
    found = look.look(docker, ident, request.args.get("port", type=int))
    icon = found["icon"] and {"kind": found["icon"][0], "data": base64.b64encode(found["icon"][1]).decode()}
    return jsonify(web=found["web"], icon=icon, page=found.get("page"))


@app.get("/v1/discover")
def around():
    if not discover.allowed():
        return jsonify(error=OFF), 403
    return jsonify(discover.find())


@app.get("/v1/pulse")
def beats():
    if not discover.allowed():
        return jsonify(error=OFF), 403
    return jsonify(answers=pulse.check(pulse.read(request.args.getlist("at"))))


def main():
    if len(TOKEN) < MIN_TOKEN:
        sys.exit(
            "Set TILES_TOKEN to the token Tiles gives for this machine, at Settings > Machines > Add a machine."
        )
    serve = ["--bind", f"0.0.0.0:{PORT}", "--workers", "1", "--threads", "4", "--timeout", "60"]
    if SECURE:
        cert, key = tls.write(TOKEN, tempfile.mkdtemp(prefix="tiles-connector-"))
        serve += ["--certfile", cert, "--keyfile", key]
    os.execvp(sys.executable, [sys.executable, "-m", "gunicorn", *serve, "dynamic.connector:app"])


if __name__ == "__main__":
    main()
