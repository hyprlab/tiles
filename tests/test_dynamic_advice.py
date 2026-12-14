"""Asking a language model about the apps nothing else could place."""

import json
import types

import pytest

from dynamic import advice, catalog, kinds

APPS = [
    {
        "key": "c:m:golf",
        "name": "Fairway",
        "image": "x/golf",
        "href": "http://10.0.0.5:8000",
        "category": "",
        "source": "container",
    },
    {"key": "c:m:odd", "name": "Odd", "source": "container", "image": "y/odd", "href": "", "category": ""},
]


def test_only_what_was_not_asked_about_as_it_is_now_is_asked():
    advised = {"c:m:golf": {"kind": "productivity", "sig": advice.signature(APPS[0])}}
    assert [app["key"] for app in advice.wanted(APPS, advised)] == ["c:m:odd"]
    moved = {**APPS[0], "href": "http://10.0.0.6:8000"}
    assert advice.wanted([moved], advised) == [moved]


def test_an_answer_is_read_for_what_it_is_and_nothing_else(monkeypatch):
    sent = {}

    def post(url, json, headers, timeout):
        sent.update(url=url, body=json)
        text = '{"answers": [{"n": 0, "kind": "productivity"}, {"n": 1, "kind": "unknown"}, {"n": 7, "kind": "media"}]}'
        return types.SimpleNamespace(ok=True, json=lambda: {"message": {"content": text}})

    monkeypatch.setattr(advice.requests, "post", post)
    chosen = {"ai_provider": "ollama", "ai_url": "http://10.0.0.9:11434/", "ai_model": "qwen"}
    found = advice.ask(chosen, "", APPS, catalog.categories(), {})
    assert found == {"c:m:golf": "productivity", "c:m:odd": ""}
    assert sent["url"] == "http://10.0.0.9:11434/api/chat" and sent["body"]["model"] == "qwen"
    assert (
        "infrastructure"
        not in sent["body"]["format"]["properties"]["answers"]["items"]["properties"]["kind"]["enum"]
    )
    assert "Fairway | x/golf | http://10.0.0.5:8000" in sent["body"]["messages"][0]["content"]
    monkeypatch.setattr(
        advice.requests,
        "post",
        lambda *a, **k: types.SimpleNamespace(ok=True, json=lambda: {"message": {"content": "no"}}),
    )
    with pytest.raises(advice.Unanswered, match="JSON"):
        advice.ask(chosen, "", APPS, catalog.categories(), {})


def test_claude_is_asked_with_the_key_and_a_schema(monkeypatch):
    import anthropic

    asked = {}

    class Messages:
        def create(self, **body):
            asked.update(body)
            text = json.dumps({"answers": [{"n": 0, "kind": "productivity"}]})
            return types.SimpleNamespace(
                stop_reason="end_turn", content=[types.SimpleNamespace(type="text", text=text)]
            )

    class Client:
        def __init__(self, api_key, timeout):
            asked["key"] = api_key
            self.beta = types.SimpleNamespace(messages=Messages())

    monkeypatch.setattr(anthropic, "Anthropic", Client)
    with pytest.raises(advice.Unanswered, match="API key"):
        advice.ask({"ai_provider": "anthropic"}, "", APPS, catalog.categories(), {})
    found = advice.ask({"ai_provider": "anthropic"}, "sk-test", APPS, catalog.categories(), {})
    assert found["c:m:golf"] == "productivity" and asked["key"] == "sk-test"
    assert asked["model"] == advice.CLAUDE and asked["output_config"]["format"]["type"] == "json_schema"


def test_what_the_model_said_types_an_app_until_it_changes():
    apps = [dict(each) for each in APPS]
    advised = {"c:m:golf": {"kind": "productivity", "sig": advice.signature(APPS[0])}}
    kinds.typed(apps, {}, {}, advised)
    assert (apps[0]["category"], apps[0]["typed"]) == ("productivity", "ai")
    assert apps[1]["category"] == ""
