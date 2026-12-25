"""The API another app reads services.yaml over, and changes it with."""

import re
from pathlib import Path

import pytest

from connect import access, identity

LINK = re.compile(r"http://tiles.test/#(tiles_[\w-]+)")


@pytest.fixture
def made(lab):
    answer = lab.client.post("/api/punchdown/link", json={"origin": "http://tiles.test"}).get_json()
    yield LINK.fullmatch(answer["link"]).group(1)
    lab.client.delete("/api/punchdown")


@pytest.fixture
def ask(app, made):
    """Another app: no session, no CSRF, only its token."""
    other = app.app.test_client()

    def send(method, path, body=None, token=made, **headers):
        headers["Authorization"] = f"Bearer {token}"
        return other.open(f"/api/connect/v1{path}", method=method, json=body, headers=headers)

    return send


def services(ask):
    return {each["fields"]["name"]: each for each in ask("GET", "/services").get_json()["services"]}


def test_only_the_link_lets_anyone_in(app, ask, client):
    assert ask("GET", "/services").status_code == 200
    assert ask("GET", "/services", token="tiles_wrong").status_code == 401
    assert client.get("/api/connect/v1/services").status_code == 401  # a session isn't enough
    stranger = app.app.test_client()
    assert stranger.get("/api/punchdown").status_code == 401
    assert stranger.post("/api/punchdown/link", json={}).status_code == 401
    client.delete("/api/punchdown")
    answer = ask("GET", "/services")
    assert (answer.status_code, "Make a new one" in answer.get_json()["error"]) == (401, True)


def test_the_token_is_kept_as_a_hash_and_shown_once(app, ask, made, client):
    kept = Path(app.DATA_DIR) / "connect.json"
    assert made not in kept.read_text()
    assert "link" not in client.get("/api/punchdown").get_json()


def test_what_is_told_of_a_service(nas, ask):
    films = services(ask)["Films"]
    assert films["group"] == "Media"
    assert films["fields"] == {
        "name": "Films",
        "url": "http://10.0.0.5:32400",
        "ip": "10.0.0.5",
        "description": "",
        "icon": "plex.svg",
        "mac": None,
        "container": "plex",
    }
    assert films["machine"]["ip"] == "10.0.0.5"
    assert films["found"]["source"] == "container"
    # Its address is a name: there is no number to change.
    assert "ip" not in services(ask)["Printer"]["may"]


def test_nothing_new_is_said_again(ask):
    first = ask("GET", "/services")
    again = ask("GET", "/services", **{"If-None-Match": first.headers["ETag"]})
    assert (again.status_code, again.data) == (304, b"")


def test_a_service_is_the_same_one_after_it_is_renamed_or_moved(ask, config):
    file = config / "services.yaml"
    ident = services(ask)["Films"]["id"]
    file.write_text(file.read_text().replace("Films", "Movies"))
    assert services(ask)["Movies"]["id"] == ident
    file.write_text(file.read_text().replace("10.0.0.5:32400", "10.0.0.9:32400"))
    assert services(ask)["Movies"]["id"] == ident


def test_ids_of_two_with_one_name_follow_their_addresses():
    def entry(key, href):
        return {"key": key, "name": "Ghost", "group": "Web", "href": href, "container": "", "ping": ""}

    ids, kept = identity.settle({}, [entry("a", "http://one"), entry("b", "http://two")], 0)
    turned, kept = identity.settle(kept, [entry("a", "http://two"), entry("b", "http://one")], 1)
    assert (turned["a"], turned["b"]) == (ids["b"], ids["a"])
    # Taken out and put back by Undo.
    _, kept = identity.settle(kept, [entry("a", "http://two")], 2)
    back, _ = identity.settle(kept, [entry("a", "http://two"), entry("b", "http://one")], 3)
    assert back["b"] == ids["a"]
    late, _ = identity.settle(kept, [entry("a", "http://two"), entry("b", "http://one")], 2 + 40 * 86400)
    assert late["b"] not in ids.values()


def test_changing_one(nas, ask, config, lab):
    films = services(ask)["Films"]
    path = f"/services/{films['id']}"
    changes = {"name": "Plex", "ip": "10.0.0.6", "description": "Films and series", "icon": "sonarr.svg"}
    (config / "services.yaml").write_text(
        """- Media:
    - Films:
        href: http://10.0.0.5:32400/web
        ping: 10.0.0.5
        siteMonitor: http://10.0.0.5:32400
        custom: kept
        icon: plex.svg
        widget: {type: plex, url: "http://10.0.0.5:32400", key: "{{HOMEPAGE_VAR_KEY}}"}
- Network:
    - Printer: {href: "http://printer.lan"}
"""
    )
    changed = ask("POST", path, {"changes": changes, "was": films["fields"]})
    assert changed.status_code == 200, changed.get_json()
    assert changed.get_json()["id"] == films["id"]
    text = (config / "services.yaml").read_text()
    assert "10.0.0.5" not in text
    for line in ("- Plex:", "href: http://10.0.0.6:32400/web", "ping: 10.0.0.6", "custom: kept", "KEY}}"):
        assert line in text
    # It is still the container it was.
    assert "Plex" in {link["entry"].rpartition(":")[2] for link in lab.dyn.get("links", {}).values()}


def test_what_was_changed_here_meanwhile_is_not_written_over(ask, config):
    films = services(ask)["Films"]
    before = (config / "services.yaml").read_text()
    stale = {**films["fields"], "name": "Older"}
    answer = ask("POST", f"/services/{films['id']}", {"changes": {"name": "New"}, "was": stale})
    assert answer.status_code == 409
    assert (config / "services.yaml").read_text() == before


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"name": ""},
        {"ip": "10.0.0"},
        {"url": "ftp://x"},
        {"widget": "x"},
        {"name": "x" * 201},
        {"mac": "x"},
    ],
)
def test_a_change_that_makes_no_sense(ask, changes):
    films = services(ask)["Films"]
    sent = {"changes": changes, "was": films["fields"]}
    assert ask("POST", f"/services/{films['id']}", sent).status_code == 400


def test_an_address_in_a_name_has_no_number_to_change(ask):
    printer = services(ask)["Printer"]
    sent = {"changes": {"ip": "10.0.0.7"}, "was": printer["fields"]}
    assert ask("POST", f"/services/{printer['id']}", sent).status_code == 400
    assert ask("POST", "/services/none", sent).status_code == 404


def test_taking_one_out(ask, config):
    films = services(ask)["Films"]
    assert ask("DELETE", f"/services/{films['id']}").get_json() == {"ok": True}
    assert "Films" not in (config / "services.yaml").read_text()


def test_it_may_only_change_things_while_it_is_let(ask, client):
    films = services(ask)["Films"]
    client.post("/api/punchdown/options", json={"may_change": False})
    assert ask("GET", "/services").get_json()["may_change"] is False
    sent = {"changes": {"name": "New"}, "was": films["fields"]}
    assert ask("POST", f"/services/{films['id']}", sent).status_code == 403
    assert ask("DELETE", f"/services/{films['id']}").status_code == 403
    client.post("/api/punchdown/options", json={"may_change": True})
    assert ask("POST", f"/services/{films['id']}", sent).status_code == 200


def test_a_file_that_cannot_be_read_is_not_an_empty_one(ask, config):
    (config / "services.yaml").write_text("- Media: [")
    assert ask("GET", "/services").status_code == 503
    (config / "services.yaml").unlink()
    assert ask("GET", "/services").status_code == 503


def test_a_group_inside_a_group_is_told_of_and_never_changed(ask, config):
    (config / "services.yaml").write_text(
        "- Media:\n    - Inner:\n        - Deep: {href: 'http://10.0.0.8'}\n        - Two: {href: 'http://x'}\n"
    )
    deep = services(ask)["Deep"]
    assert deep["may"] == []
    sent = {"changes": {"name": "New"}, "was": deep["fields"]}
    assert ask("POST", f"/services/{deep['id']}", sent).status_code == 400
    assert ask("DELETE", f"/services/{deep['id']}").status_code == 400


def test_where_the_other_app_is(ask, client):
    assert ask("POST", "/hello", {"url": "http://10.0.0.9:8114/x"}).get_json()["app"] == "tiles"
    shown = client.get("/api/punchdown").get_json()
    assert (shown["app"], shown["made"]) == ("http://10.0.0.9:8114", True)
    ask("POST", "/hello", {"url": "javascript:alert(1)"})
    assert client.get("/api/punchdown").get_json()["app"] == "http://10.0.0.9:8114"


def test_the_link_names_this_machine_by_an_address_others_can_use(tmp_path):
    own = access.Access(str(tmp_path), lambda: "10.0.0.2")
    assert own.make("http://localhost:5005").startswith("http://10.0.0.2:5005/#")
    assert own.make("https://tiles.home").startswith("https://tiles.home/#")
    assert access.Access(str(tmp_path), lambda: "").make("http://localhost").startswith("http://localhost/#")
