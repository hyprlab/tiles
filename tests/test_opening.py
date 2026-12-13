"""Which view the app opens on, chosen for everyone in Settings > Appearance."""

import pytest


@pytest.fixture
def opening(app, client, config):
    (config / "services.yaml").write_text("---\n")
    app.settings.set(opens_on=None)
    yield lambda view: client.post("/api/opening", json={"view": view})
    app.settings.set(opens_on=None)


def served(client) -> str:
    return client.get("/").get_data(as_text=True)


def test_it_is_where_each_browser_left_off_until_someone_says(client, opening):
    assert 'dataset.opens = "last"' in served(client)


@pytest.mark.parametrize("view", ["dynamic", "dashboard", "tiles", "list"])
def test_a_view_is_chosen_and_the_page_is_told(app, client, opening, view):
    assert opening(view).get_json() == {"view": view}
    assert f'dataset.opens = "{view}"' in served(client)
    assert opening("last").get_json() == {"view": "last"}
    assert app.settings.get("opens_on") is None and 'dataset.opens = "last"' in served(client)


def test_only_a_view_there_is_can_be_chosen(app, client, opening):
    for bad in ("services", "", None, ["list"], "</script>"):
        answer = opening(bad)
        assert answer.status_code == 400 and answer.get_json() == {
            "error": "Choose one of the views in the list."
        }
    app.settings.set(opens_on="</script>")
    assert 'dataset.opens = "last"' in served(client)
