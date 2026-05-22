import json
import urllib.error

import pytest

from agent_harness.model_client import (
    MockToolCallingModelClient,
    OpenAICompatibleClient,
    _normalize_tool_calls,
)


def test_env_config_parsing(monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "key")
    monkeypatch.setenv("MODEL_BASE_URL", "https://example.test/v1")
    monkeypatch.setenv("MODEL_NAME", "model")
    monkeypatch.setenv("MODEL_TIMEOUT_SECONDS", "9")
    monkeypatch.setenv("MODEL_MAX_TOKENS", "123")
    monkeypatch.setenv("MODEL_TEMPERATURE", "0.4")
    client = OpenAICompatibleClient.from_env()
    assert client.timeout_seconds == 9
    assert client.max_tokens == 123
    assert client.temperature == 0.4


def test_normalize_function_call_variant():
    calls = _normalize_tool_calls({"function_call": {"name": "calculate", "arguments": "{\"expression\":\"1+1\"}"}})
    assert calls[0]["function"]["name"] == "calculate"


def test_mock_tool_calling_client():
    call = MockToolCallingModelClient.tool_call("calculate", {"expression": "2+2"})
    client = MockToolCallingModelClient([{"tool_calls": [call]}])
    response = client.chat(messages=[{"role": "user", "content": "calc"}])
    assert response.tool_calls[0]["function"]["name"] == "calculate"


def test_http_error_redacts_secret(monkeypatch):
    client = OpenAICompatibleClient(
        api_key="secret-key",
        base_url="https://example.test/v1",
        model="model",
        max_retries=0,
    )

    def fake_urlopen(req, timeout):
        raise urllib.error.HTTPError(
            req.full_url,
            401,
            "unauthorized",
            hdrs=None,
            fp=_BytesReader(b'{"api_key":"secret-key","error":"bad"}'),
        )

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    with pytest.raises(RuntimeError) as excinfo:
        client.chat(messages=[{"role": "user", "content": "hello"}])
    assert "secret-key" not in str(excinfo.value)
    assert "[REDACTED]" in str(excinfo.value)


def test_retry_logic(monkeypatch):
    attempts = {"count": 0}
    client = OpenAICompatibleClient(
        api_key="key",
        base_url="https://example.test/v1",
        model="model",
        max_retries=1,
        backoff_base_seconds=0,
    )

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps({"choices": [{"message": {"content": "ok"}}]}).encode("utf-8")

    def fake_urlopen(req, timeout):
        attempts["count"] += 1
        if attempts["count"] == 1:
            raise urllib.error.URLError("temporary")
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    response = client.chat(messages=[{"role": "user", "content": "hello"}])
    assert response.content == "ok"
    assert attempts["count"] == 2


class _BytesReader:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data
