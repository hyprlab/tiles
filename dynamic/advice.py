"""Asking a language model what kind of app each is, for the apps nothing else
could place (kinds.py). Off unless chosen: then the model asked is one you run
(Ollama, or anything that speaks OpenAI's chat API) or Claude, with your own key.
Only what tells an app apart is sent: its name, image, address, and what its
page and its description say of it. Each app is asked about once, and again
only when one of those changes."""

import json

import requests

PROVIDERS = ("off", "ollama", "openai", "anthropic")
EVERY = 600  # seconds between asks
MOST = 40  # apps in one ask
WAIT = (5, 120)
CLAUDE = "claude-opus-5-5"
UNKNOWN = "unknown"


class Unanswered(Exception):
    """The model couldn't be asked, or its answer couldn't be read; the message
    says which, for a person."""


def signature(app: dict) -> str:
    return "|".join(str(app.get(key) or "") for key in ("name", "image", "href", "description"))


def wanted(apps: list[dict], advised: dict) -> list[dict]:
    """The apps with no kind that haven't been asked about as they are now."""
    return [
        app
        for app in apps
        if not app["category"]
        and not app.get("background")
        and advised.get(app["key"], {}).get("sig") != signature(app)
    ][:MOST]


def _schema(kinds: list[str]) -> dict:
    answer = {
        "type": "object",
        "properties": {"n": {"type": "integer"}, "kind": {"type": "string", "enum": [*kinds, UNKNOWN]}},
        "required": ["n", "kind"],
        "additionalProperties": False,
    }
    return {
        "type": "object",
        "properties": {"answers": {"type": "array", "items": answer}},
        "required": ["answers"],
        "additionalProperties": False,
    }


def prompt(apps: list[dict], categories: list[dict], looked: dict) -> str:
    kinds = "\n".join(f"- {each['id']}: {each['name']}" for each in categories)
    rows = []
    for n, app in enumerate(apps):
        page = (looked.get(app["key"]) or {}).get("page") or {}
        said = [
            app["name"],
            app.get("image"),
            app.get("href"),
            page.get("name"),
            page.get("description"),
            app.get("description"),
        ]
        rows.append(f"{n}. " + " | ".join(str(each) for each in said if each))
    return (
        "These are apps and services on a home server dashboard. For each numbered one, "
        "choose the kind of app it is from this list, by id:\n"
        f"{kinds}\n- {UNKNOWN}: when you can't tell\n\n"
        "Choose 'projects' only for something its owner clearly built. Answer with JSON: "
        '{"answers": [{"n": 0, "kind": "media"}, ...]}, one answer for each.\n\n' + "\n".join(rows)
    )


def answers(text: str, many: int) -> list[tuple[int, dict]]:
    """(n, answer) of each answer the model gave about one of many things asked."""
    try:
        found = json.loads(text)["answers"]
    except (ValueError, KeyError, TypeError) as err:
        raise Unanswered("The model's answer wasn't the JSON it was asked for.") from err
    found = [each for each in found if isinstance(each, dict)] if isinstance(found, list) else []
    return [(each["n"], each) for each in found if isinstance(each.get("n"), int) and 0 <= each["n"] < many]


def _read(text: str, apps: list[dict], kinds: list[str]) -> dict:
    """{app key: kind or ""} of what the model answered."""
    found = {app["key"]: "" for app in apps}
    for n, each in answers(text, len(apps)):
        if each.get("kind") in kinds:
            found[apps[n]["key"]] = each["kind"]
    return found


def _post(url: str, body: dict, headers: dict | None = None) -> dict:
    try:
        resp = requests.post(url, json=body, headers=headers or {}, timeout=WAIT)
    except requests.Timeout as err:
        raise Unanswered(
            f"The model at {url} took over two minutes to answer. It is asked again later."
        ) from err
    except requests.RequestException as err:
        raise Unanswered(f"Nothing answers at {url}.") from err
    if not resp.ok:
        raise Unanswered(f"{url} answered {resp.status_code}: {resp.text[:200]}")
    try:
        return resp.json()
    except ValueError as err:
        raise Unanswered(f"What answers at {url} isn't the model's API.") from err


def _ollama(chosen: dict, text: str, schema: dict) -> str:
    url = (chosen.get("ai_url") or "http://localhost:11434").rstrip("/")
    # Sorting names needs no long thought, and a model that thinks first takes minutes.
    body = {"model": chosen.get("ai_model") or "llama3.1", "stream": False, "format": schema, "think": False}
    found = _post(f"{url}/api/chat", {**body, "messages": [{"role": "user", "content": text}]})
    return str((found.get("message") or {}).get("content") or "")


def _openai(chosen: dict, key: str, text: str) -> str:
    url = (chosen.get("ai_url") or "https://api.openai.com/v1").rstrip("/")
    body = {
        "model": chosen.get("ai_model") or "gpt-4o-mini",
        "messages": [{"role": "user", "content": text}],
        "response_format": {"type": "json_object"},
    }
    found = _post(f"{url}/chat/completions", body, {"Authorization": f"Bearer {key}"} if key else None)
    try:
        return str(found["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError) as err:
        raise Unanswered("The model's answer had nothing in it.") from err


def _claude(chosen: dict, key: str, text: str, schema: dict) -> str:
    import anthropic  # only for those who ask Claude

    if not key:
        raise Unanswered("Claude needs an API key: add one in Settings > Dynamic.")
    client = anthropic.Anthropic(api_key=key, timeout=120.0)
    try:
        response = client.beta.messages.create(
            model=chosen.get("ai_model") or CLAUDE,
            max_tokens=16000,
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": text}],
        )
    except anthropic.AuthenticationError as err:
        raise Unanswered("Claude didn't take that API key.") from err
    except anthropic.RateLimitError as err:
        raise Unanswered("Claude is busy for this key; it is asked again later.") from err
    except anthropic.APIStatusError as err:
        raise Unanswered(f"Claude answered {err.status_code}: {str(err.message)[:200]}") from err
    except anthropic.APIConnectionError as err:
        raise Unanswered("Claude can't be reached from here.") from err
    if response.stop_reason == "refusal":
        raise Unanswered("Claude declined to answer.")
    return next((block.text for block in response.content if block.type == "text"), "")


def said(chosen: dict, key: str, text: str, schema: dict) -> str:
    """What the model chosen answers to text, as JSON of the schema; "" when none
    is chosen. Raises Unanswered."""
    provider = chosen.get("ai_provider", "off")
    if provider == "ollama":
        return _ollama(chosen, text, schema)
    if provider == "openai":
        return _openai(chosen, key, text)
    if provider == "anthropic":
        return _claude(chosen, key, text, schema)
    return ""


def ask(chosen: dict, key: str, apps: list[dict], categories: list[dict], looked: dict) -> dict:
    """{app key: its kind, or "" when the model can't tell}. chosen: the options.
    Raises Unanswered."""
    offered = [each for each in categories if each["id"] != "infrastructure"]
    kinds = [each["id"] for each in offered]
    answer = said(chosen, key, prompt(apps, offered, looked), _schema(kinds))
    return _read(answer, apps, kinds) if answer else {}
