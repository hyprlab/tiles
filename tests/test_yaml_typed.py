"""YAML typed in the page's services.yaml panel: read into groups without
writing anything, and refused, in words, when it can't be."""

TYPED = """---
- Media:
  - Plex:
      href: http://plex.lan:32400
- Network:
  - Router:
      href: http://router.lan
"""


def test_typed_yaml_becomes_groups_and_nothing_is_written(client, config):
    services = config / "services.yaml"
    services.write_text("---\n- Old:\n  - Thing:\n      href: http://old.lan\n")
    before = services.read_text()
    answer = client.post("/api/parse", json={"yaml": TYPED})
    assert answer.status_code == 200
    groups = answer.get_json()["groups"]
    assert [g["name"] for g in groups] == ["Media", "Network"]
    assert groups[0]["services"][0]["name"] == "Plex"
    assert services.read_text() == before


def test_bookmarks_are_read_as_bookmarks(client):
    typed = "---\n- Developer:\n  - GitHub:\n      - abbr: GH\n        href: https://github.com\n"
    groups = client.post("/api/bookmarks/parse", json={"yaml": typed}).get_json()["groups"]
    assert groups[0]["bookmarks"][0]["name"] == "GitHub"


def test_yaml_that_cannot_be_read_says_where(client):
    answer = client.post("/api/parse", json={"yaml": "- Media:\n  - Plex: [\n"})
    assert answer.status_code == 400 and answer.get_json()["error"].startswith("Line ")


def test_anything_but_a_list_of_groups_is_refused(client):
    answer = client.post("/api/parse", json={"yaml": "Media:\n  Plex: {}\n"})
    assert answer.status_code == 400
    assert (
        answer.get_json()["error"] == "services.yaml has to be a list of groups, each starting with a dash."
    )
    assert client.post("/api/parse", json={}).status_code == 400
