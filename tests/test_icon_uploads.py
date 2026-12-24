"""The icon an app shows for itself, once an entry is made from the app: copied
to the folder Homepage serves, so services.yaml can name it."""

import shutil
from pathlib import Path

import pytest

from tests.dynamic_lab import PNG, listed


@pytest.fixture
def folder(app):
    where = Path(app.ICONS_DIR)
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir()
    app.settings.set(icons_waiting=None)
    return where


def place(lab, name, **choice):
    key = next(each["key"] for each in lab.get("/setup")["unplaced"] if each["name"] == name)
    return lab.post("/place", {"key": key, **choice}).get_json()["config"]


def test_an_apps_own_icon_comes_with_it(lab, nas, client, folder):
    assert place(lab, "Mine")["icon"] == "/icons/mine.png"
    assert (folder / "mine.png").read_bytes() == PNG
    answer = client.get("/icons/mine.png")
    assert answer.data == PNG and "sandbox" in answer.headers["Content-Security-Policy"]
    assert client.get("/api/homepage/waiting").json["icons"] == ["/icons/mine.png"]
    # Undone and added again, it is the same file.
    assert place(lab, "Mine")["icon"] == "/icons/mine.png"
    assert [each.name for each in folder.iterdir()] == ["mine.png"]


def test_another_file_of_that_name_is_left_as_it_is(lab, nas, folder):
    (folder / "mine.png").write_bytes(b"someone's own")
    assert place(lab, "Mine")["icon"] == "/icons/mine-1.png"
    assert (folder / "mine.png").read_bytes() == b"someone's own"


def test_nothing_is_copied_that_is_not_needed(lab, nas, folder):
    assert "icon" not in place(lab, "Mine", icon=False)
    assert "icon" not in place(lab, "PostgreSQL")  # it shows none
    lab.running = [*lab.running, listed("sonarr", "sonarr", 8989)]
    lab.round()
    assert place(lab, "Sonarr")["icon"] == "sonarr.svg"
    assert list(folder.iterdir()) == []


def test_a_folder_that_cannot_be_written_to_only_costs_the_icon(lab, nas, folder):
    folder.rmdir()
    assert place(lab, "Mine") == {"href": "http://10.0.0.5:8080"}
    folder.mkdir()


def test_the_icon_stays_when_the_library_has_one_later(lab, nas, config, folder):
    key = next(each["key"] for each in nas["unplaced"] if each["name"] == "Mine")
    place(lab, "Mine")
    services = config / "services.yaml"
    services.write_text(
        services.read_text() + '    - Mine: {href: "http://10.0.0.5:8080", icon: /icons/mine.png}\n'
    )
    assert lab.post("/placed", {"key": key, "entry": "s:services:Mine"}).status_code == 200
    lab.dyn.icons.tree = lambda: ({"svg": ["mine.svg"]}, False)
    lab.dyn.icons._library = (0.0, set())
    lab.round()
    assert "icon: /icons/mine.png" in services.read_text()
