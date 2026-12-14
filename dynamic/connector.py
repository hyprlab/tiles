"""The connector: what Tiles may ask of another machine, and nothing more.

It runs on each machine whose containers the Dynamic Dashboard shows, from the same
image as Tiles:

    docker rm -f tiles-connector 2>/dev/null
    docker run -d --name tiles-connector --restart unless-stopped --pull always --network host \\
      -v /var/run/docker.sock:/var/run/docker.sock:ro \\
      -e TILES_TOKEN=... -e TILES_CONNECTOR_PORT=5599 hyprlab/tiles python -m dynamic.connector

It answers three questions, to whoever has the token: is it there, what is running
(scan.py), and what does one app look like (look.py). It never changes anything:
of Docker it only ever asks to read, and there is no route here that takes a
command.
"""

import base64
import hmac
import os
import re
import sys

from flask import Flask, jsonify, request

from discovery import Docker, DockerError
from dynamic import look, scan

TOKEN = os.environ.get("TILES_TOKEN", "")
PORT = int(os.environ.get("TILES_CONNECTOR_PORT") or "5599")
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


def main():
    if len(TOKEN) < MIN_TOKEN:
        sys.exit(
            "Set TILES_TOKEN to the token Tiles gives for this machine, in the Dynamic Dashboard's setup."
        )
    serve = ["--bind", f"0.0.0.0:{PORT}", "--workers", "1", "--threads", "4", "--timeout", "60"]
    os.execvp(sys.executable, [sys.executable, "-m", "gunicorn", *serve, "dynamic.connector:app"])


if __name__ == "__main__":
    main()
