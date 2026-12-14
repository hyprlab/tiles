"""Beside Docker: what a machine is said to have, and what an app looks like."""

import io
import tarfile

import pytest

from discovery import DockerError
from dynamic import look, page_icons, scan

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 80
LISTED = {
    "Id": "0123456789abcdef0123",
    "Names": ["/plex"],
    "Image": "lscr.io/linuxserver/plex:latest",
    "State": "running",
    "Status": "Up 3 days (healthy)",
    "HostConfig": {"NetworkMode": "media_default"},
    "Ports": [
        {"IP": "0.0.0.0", "PrivatePort": 32400, "PublicPort": 32400, "Type": "tcp"},
        {"IP": "::", "PrivatePort": 32400, "PublicPort": 32400, "Type": "tcp"},
        {"IP": "127.0.0.1", "PrivatePort": 8080, "PublicPort": 9000, "Type": "tcp"},
        {"PrivatePort": 1900, "Type": "udp"},
    ],
    "Labels": {
        "com.docker.compose.project": "media",
        "homepage.name": "Films",
        "homepage.widget.key": "secret",
        "traefik.http.routers.plex.rule": "Host(`plex.lan`)",
        "traefik.http.middlewares.auth.basicauth.users": "ada:$apr1$secret",
        "maintainer": "someone",
    },
    "Env": ["PLEX_CLAIM=secret"],
}


class FakeDocker:
    """Answers from a table of path -> (status, body)."""

    def __init__(self, listed=(), inspected=None, files=None):
        self.listed, self.inspected, self.files = list(listed), inspected or {}, files or {}
        self.asked = []

    def containers(self):
        return self.listed

    def inspect(self, ident):
        if ident not in self.inspected:
            raise DockerError("404")
        return self.inspected[ident]

    def get_json(self, path):
        return {"Name": "nas", "OperatingSystem": "TrueNAS SCALE", "ServerVersion": "27.1"}

    def request(self, method, path):
        self.asked.append((method, path))
        found = self.files.get(path.split("path=")[1].replace("%2F", "/"))
        return (200, found if method == "GET" else b"") if found is not None else (404, b"")


def test_a_container_is_passed_on_without_what_could_be_secret():
    found = scan.record(LISTED)
    assert found["id"] == "0123456789ab" and found["name"] == "plex" and found["health"] == "healthy"
    assert found["ports"] == [
        {"public": 9000, "private": 8080, "local": True},
        {"public": 32400, "private": 32400, "local": False},
    ]
    assert set(found["labels"]) == {
        "com.docker.compose.project",
        "homepage.name",
        "traefik.http.routers.plex.rule",
    }
    assert "secret" not in str(found)


def test_a_machine_is_surveyed_and_only_read():
    host = {**LISTED, "Id": "f" * 20, "Names": ["/hass"], "HostConfig": {"NetworkMode": "host"}, "Ports": []}
    docker = FakeDocker(
        [LISTED, host], {"f" * 12: {"Config": {"ExposedPorts": {"8123/tcp": {}, "5353/udp": {}}}}}
    )
    found = scan.survey(docker)
    assert found["version"] == scan.VERSION and found["host"]["name"] == "nas"
    assert found["containers"][1]["ports"] == [{"public": 8123, "private": 8123, "local": False}]
    assert docker.asked == []


@pytest.mark.parametrize(
    "data, kind",
    [
        (PNG, "png"),
        (b"\x00\x00\x01\x00" + b"\0" * 80, "ico"),
        (b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg">' + b" " * 40 + b"</svg>", "svg"),
        (b"<!doctype html><html>" + b" " * 80, None),
        (PNG[:20], None),
    ],
)
def test_a_picture_is_known_by_how_it_begins(data, kind):
    assert look.kind_of(data) == kind


def test_the_icons_a_page_names_come_best_first():
    page = """<html><head><title>Plex</title>
      <link rel="icon" href="/favicon.ico">
      <link rel="apple-touch-icon" sizes="180x180" href="/touch.png">
      <link rel="icon" type="image/png" sizes="32x32" href="/small.png">
      <link rel="mask-icon" href="/mask.svg"><link rel="manifest" href="/site.webmanifest">
      <link rel="stylesheet" href="/app.css"></head>"""
    manifest = (
        b'{"icons": [{"src": "/big.png", "sizes": "512x512"}, {"src": "/huge.png", "sizes": "1024x1024"}]}'
    )
    found = page_icons.icons_named(page, lambda href: (200, href, manifest))
    assert found == ["/big.png", "/touch.png", "/favicon.ico", "/small.png", "/huge.png"]
    assert page_icons.icons_named("<p>not much of a page", lambda href: None) == []


def test_a_page_says_what_it_is_called_and_what_it_is_for():
    page = """<title>Login</title><meta name="description" content="Track the   upkeep of your cars">
      <link rel="manifest" href="/m.json">"""
    said = page_icons.read(page, lambda href: (200, href, b'{"name": "Garage Logbook"}'))
    assert (said["name"], said["description"]) == ("Garage Logbook", "Track the upkeep of your cars")
    said = page_icons.read('<meta property="og:site_name" content="Ghost">', lambda href: None)
    assert said["name"] == "Ghost"
    assert page_icons.read("<title>" + "x" * 900, lambda href: None)["name"] == "x" * 200


def test_a_port_is_reached_where_it_is_published(monkeypatch):
    monkeypatch.setattr(look, "_gateway", lambda: "172.17.0.1")
    inspected = {
        "HostConfig": {"NetworkMode": "media_default"},
        "NetworkSettings": {
            "Ports": {"80/tcp": [{"HostIp": "0.0.0.0", "HostPort": "8080"}], "9000/tcp": None},
            "Networks": {"media_default": {"IPAddress": "172.20.0.4"}},
        },
    }
    assert look.addresses(inspected, 80) == [("127.0.0.1", 8080), ("172.17.0.1", 8080), ("172.20.0.4", 80)]
    assert look.addresses(inspected, 9000) == [("172.20.0.4", 9000)]
    assert look.addresses({"HostConfig": {"NetworkMode": "host"}}, 8123)[0] == ("127.0.0.1", 8123)


def test_the_page_decides_the_port_and_gives_the_icon(monkeypatch):
    pages = {
        "http://10.0.0.9:8000/": (404, "http://10.0.0.9:8000/", b"not found"),
        "http://10.0.0.9:9000/": (
            200,
            "http://10.0.0.9:9000/",
            b'<title> Sign in - Garage\n Logbook </title><link rel="icon" href="logo.png">',
        ),
        "http://10.0.0.9:9000/logo.png": (200, "", PNG),
    }
    monkeypatch.setattr(look, "fetch", lambda url, limit: pages.get(url))
    monkeypatch.setattr(look, "addresses", lambda inspected, private: [("10.0.0.9", private)])
    ports = {"8000/tcp": [{"HostPort": "8000"}], "9000/tcp": [{"HostPort": "9000"}]}
    docker = FakeDocker(inspected={"abc": {"State": {"Running": True}, "NetworkSettings": {"Ports": ports}}})
    found = look.look(docker, "abc")
    assert found == {
        "web": {"private": 9000, "scheme": "http"},
        "icon": ("png", PNG),
        "page": {"name": "Sign in - Garage Logbook", "description": ""},
    }
    with pytest.raises(DockerError):
        look.look(docker, "gone")


def test_nothing_is_read_from_anywhere_but_the_app(monkeypatch):
    asked = []
    monkeypatch.setattr(look, "fetch", lambda url, limit: asked.append(url))
    page = b"""<link rel="manifest" href="//elsewhere.example/site.webmanifest">
      <link rel="icon" href="https://elsewhere.example/icon.png"><link rel="icon" href="/own.png">"""
    assert look._shown("http://10.0.0.9:9000/", page)["icon"] is None
    assert asked and all(url.startswith("http://10.0.0.9:9000/") for url in asked)


def test_a_stopped_container_still_has_its_files():
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w") as tar:
        info = tarfile.TarInfo("favicon.png")
        info.size = len(PNG)
        tar.addfile(info, io.BytesIO(PNG))
    files = {"/app/public": b"", "/app/public/favicon.png": packed.getvalue()}
    docker = FakeDocker(inspected={"abc": {"State": {"Running": False}}}, files=files)
    assert look.look(docker, "abc") == {"web": None, "icon": ("png", PNG)}
    assert {method for method, _ in docker.asked} == {"HEAD", "GET"}
