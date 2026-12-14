"""What kind of app each is when nothing it is known by says, and where an app
goes that no section takes: by the apps most like it."""

from dynamic import alike, kinds
from dynamic.sections import BIN


def app(name, key=None, **said):
    found = {"key": key or f"c:m:{name}", "source": "container", "name": name, "image": "", "category": ""}
    return {**found, "typed": "catalog" if said.get("category") else "", **said}


def test_a_family_of_names_is_told_by_its_first_words():
    assert kinds.stem("TS Pro Backup") == kinds.stem("Tspro Test") == "tspro"
    assert kinds.stem("Flatout Hub Hyprlabco") == "flatout"
    assert kinds.stem("The dev box") == ""
    assert kinds.domain("https://glog.hyprlab.co/x") == "hyprlab.co"
    assert kinds.domain("http://10.0.1.14:8899") == ""
    assert kinds.domain("http://nas.lan") == kinds.domain("http://nas.example.com:5000") == ""


def test_ones_own_projects_are_told_by_how_their_images_were_made():
    apps = [
        app("Plex", image="lscr.io/linuxserver/plex", category="media"),
        app("Built", image="shop-web", stack="shop"),
        app("By hand", image="garage-logbook-dev:latest"),
        app("Mine", image="ghcr.io/acme/mine:1"),
        app("Also mine", image="acme/also"),
        app("Theirs", image="someone/theirs"),
        app("Linuxserver's", image="linuxserver/unknown"),
    ]
    kinds.typed(apps, {}, {})
    assert [each["category"] for each in apps] == [
        "media",
        "projects",
        "projects",
        "projects",
        "projects",
        "",
        "",
    ]
    assert apps[1]["typed"] == "own" and apps[0]["typed"] == "catalog"


def test_what_is_not_known_is_told_by_its_page_its_words_and_its_family():
    apps = [
        app("Thing", image="someone/thing"),
        app("Box", image="other/box", about={"title": "Bookmarks for the family", "description": ""}),
        app("Shop", image="third/shop"),
        # The same app in Homepage's file, at its own domain, and another of its family.
        app("Shop", key="s:services:Shop", source="services", href="https://shop.example.com"),
        app("Shop Admin", key="s:services:Shop Admin", source="services"),
        app("Blog", key="s:services:Blog", source="services", href="https://blog.example.com"),
    ]
    looked = {"c:m:Thing": {"page": {"name": "Portainer", "description": ""}}}
    kinds.typed(apps, looked, {"c:m:Shop": "productivity"})
    assert [each["category"] for each in apps] == [
        "system",
        "productivity",
        "",
        "productivity",
        "productivity",
        "productivity",
    ]
    assert [each["typed"] for each in apps] == ["page", "words", "", "family", "family", "family"]
    # What its owner said of the one is not said of it: it was found to be nothing.
    assert apps[2]["category"] == ""


def test_an_app_no_section_takes_goes_where_the_apps_most_like_it_were_put():
    def traits(name, **said):
        return alike.traits({"name": name, "machine": "dev", **said}, said.pop("category", "projects"))

    examples = [
        (traits("Room"), "dev-apps"),
        (traits("Hyprfeed"), "dev-apps"),
        (traits("Shop", machine="prod"), "prod-apps"),
        (traits("Shop Admin", machine="prod"), "prod-apps"),
    ]
    assert alike.likeliest(traits("Room Caddy"), examples) == "dev-apps"
    assert alike.likeliest(traits("Shop Test", machine="prod"), examples) == "prod-apps"
    assert alike.likeliest(traits("Zone dev", category="", href="http://10.0.0.2:8093"), examples) == BIN
    assert alike.likeliest(traits("Nothing alike", machine="x", category="media"), examples) == BIN
