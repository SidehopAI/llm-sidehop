import json
import time

import click
import httpx
import llm
from llm.default_plugins.openai_models import AsyncChat, Chat

API_BASE = "https://api.sidehop.com/v1"
CACHE_SECONDS = 3600


class SidehopChat(Chat):
    needs_key = "sidehop"
    key_env_var = "SIDEHOP_API_KEY"

    def __str__(self):
        return f"Sidehop: {self.model_id}"


class SidehopAsyncChat(AsyncChat):
    needs_key = "sidehop"
    key_env_var = "SIDEHOP_API_KEY"

    def __str__(self):
        return f"Sidehop: {self.model_id}"


def get_models(refresh=False):
    "Chat models from Sidehop's public model list, cached for an hour"
    path = llm.user_dir() / "sidehop_models.json"
    fresh = path.is_file() and time.time() - path.stat().st_mtime < CACHE_SECONDS
    if not fresh or refresh:
        try:
            response = httpx.get(f"{API_BASE}/models", timeout=10)
            response.raise_for_status()
            data = response.json()["data"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
        except (httpx.HTTPError, ValueError, KeyError):
            if refresh:
                raise click.ClickException("Could not fetch the Sidehop model list")
            # Offline or a bad response: use the last list if there is one
            if not path.is_file():
                return []
    models = json.loads(path.read_text())
    return [m for m in models if m.get("endpoint") == "/v1/chat/completions"]


@llm.hookimpl
def register_models(register):
    # Only fetch the list once a key is set
    if not llm.get_key("", "sidehop", "SIDEHOP_API_KEY"):
        return
    for model in get_models():
        kwargs = {
            "model_id": f"sidehop/{model['id']}",
            "model_name": model["id"],
            "api_base": API_BASE,
            "supports_tools": model.get("capabilities", {}).get("tool_calls", False),
            "supports_schema": "response_format"
            in model.get("supported_parameters", []),
        }
        register(SidehopChat(**kwargs), SidehopAsyncChat(**kwargs))


@llm.hookimpl
def register_commands(cli):
    @cli.group()
    def sidehop():
        "Commands for the llm-sidehop plugin"

    @sidehop.command()
    @click.option("json_", "--json", is_flag=True, help="Output as JSON")
    def models(json_):
        "List Sidehop chat models with context length and price"
        available = get_models()
        if json_:
            click.echo(json.dumps(available, indent=2))
            return
        for model in available:
            price = model["pricing"]
            click.echo(
                f"{model['id']}: {model['context_length']:,} tokens, "
                f"${price['input']:g} in / ${price['output']:g} out per 1M tokens"
            )

    @sidehop.command()
    def refresh():
        "Fetch the latest list of Sidehop models"
        click.echo(f"{len(get_models(refresh=True))} models")
