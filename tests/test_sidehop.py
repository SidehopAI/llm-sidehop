import json
import os

import pytest
from click.testing import CliRunner
from llm.cli import cli

import llm_sidehop

MODELS = {
    "data": [
        {
            "id": "glm-5.3",
            "context_length": 1048576,
            "pricing": {"input": 0.47, "output": 1.57},
            "endpoint": "/v1/chat/completions",
            "supported_parameters": ["tools", "response_format"],
            "capabilities": {"tool_calls": True},
        },
        {
            "id": "venice-uncensored-1.2",
            "context_length": 128000,
            "pricing": {"input": 0.13, "output": 0.56},
            "endpoint": "/v1/chat/completions",
            "supported_parameters": [],
            "capabilities": {"tool_calls": False},
        },
        {"id": "jev-1.14", "endpoint": "/v1/decisions"},
    ]
}


@pytest.fixture(autouse=True)
def user_path(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_USER_PATH", str(tmp_path))
    monkeypatch.setenv("SIDEHOP_API_KEY", "test-key")
    return tmp_path


def registered():
    found = {}
    llm_sidehop.register_models(
        lambda model, async_model: found.update({model.model_id: model})
    )
    return found


def test_registers_chat_models_only(httpx_mock):
    httpx_mock.add_response(url="https://api.sidehop.com/v1/models", json=MODELS)
    models = registered()
    assert set(models) == {"sidehop/glm-5.3", "sidehop/venice-uncensored-1.2"}
    assert models["sidehop/glm-5.3"].supports_tools
    assert models["sidehop/glm-5.3"].supports_schema
    assert not models["sidehop/venice-uncensored-1.2"].supports_tools


def test_no_key_makes_no_request(monkeypatch):
    monkeypatch.delenv("SIDEHOP_API_KEY")
    assert registered() == {}


def test_offline_without_cache(httpx_mock):
    httpx_mock.add_response(status_code=500)
    assert registered() == {}


def test_offline_uses_old_list(httpx_mock, user_path):
    cache = user_path / "sidehop_models.json"
    cache.write_text(json.dumps(MODELS["data"]))
    os.utime(cache, (0, 0))
    httpx_mock.add_response(status_code=500)
    assert "sidehop/glm-5.3" in registered()


def test_prompt(httpx_mock):
    httpx_mock.add_response(url="https://api.sidehop.com/v1/models", json=MODELS)
    httpx_mock.add_response(
        url="https://api.sidehop.com/v1/chat/completions",
        json={
            "id": "x",
            "object": "chat.completion",
            "created": 1,
            "model": "glm-5.3",
            "choices": [
                {
                    "index": 0,
                    "finish_reason": "stop",
                    "message": {"role": "assistant", "content": "Hello"},
                }
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        },
        is_reusable=True,
    )
    model = registered()["sidehop/glm-5.3"]
    assert model.prompt("Hi", stream=False, key="test-key").text() == "Hello"
    request = httpx_mock.get_requests()[-1]
    assert request.headers["authorization"] == "Bearer test-key"
    body = json.loads(request.content)
    assert body["model"] == "glm-5.3"
    assert "zdr" not in body

    model.prompt(
        "Hi", stream=False, key="test-key", zdr=True, service_tier="eco"
    ).text()
    body = json.loads(httpx_mock.get_requests()[-1].content)
    assert body["zdr"] is True
    assert body["service_tier"] == "eco"


def test_models_command(httpx_mock):
    httpx_mock.add_response(url="https://api.sidehop.com/v1/models", json=MODELS)
    result = CliRunner().invoke(cli, ["sidehop", "models"])
    assert result.exit_code == 0
    assert (
        "glm-5.3: 1,048,576 tokens, $0.47 in / $1.57 out per 1M tokens" in result.output
    )
    assert "jev-1.14" not in result.output
