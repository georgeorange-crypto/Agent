"""
OpenAI-compatible model client.

This client talks to /v1/chat/completions style APIs. Many providers expose
OpenAI-compatible endpoints, including OpenAI, DeepSeek, Qwen-compatible gateways,
local vLLM servers, LiteLLM proxies, and other model gateways.

Environment variables used by examples:
    MODEL_API_KEY=...
    MODEL_BASE_URL=https://api.openai.com/v1
    MODEL_NAME=gpt-4.1-mini

The framework does not hard-code a provider. You provide the API information.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional
import json
import os
import re
import time
import urllib.error
import urllib.request


@dataclass
class ChatResponse:
    """Normalized model response."""

    content: str
    raw_message: Dict[str, Any]
    tool_calls: List[Dict[str, Any]]


class OpenAICompatibleClient:
    """Minimal client for OpenAI-compatible Chat Completions APIs."""

    TRANSIENT_STATUS_CODES = {429, 500, 502, 503, 504}

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str,
        model: str,
        timeout_seconds: int = 120,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.2,
    ):
        if not api_key:
            raise ValueError("api_key is required. Set MODEL_API_KEY or pass it explicitly.")
        if not base_url:
            raise ValueError("base_url is required. Example: https://api.openai.com/v1")
        if not model:
            raise ValueError("model is required. Example: gpt-4.1-mini")

        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.max_retries = max(0, max_retries)
        self.backoff_base_seconds = max(0.0, backoff_base_seconds)

    @classmethod
    def from_env(cls) -> "OpenAICompatibleClient":
        """Create a client from common environment variables."""
        return cls(
            api_key=os.getenv("MODEL_API_KEY", ""),
            base_url=os.getenv("MODEL_BASE_URL", "https://api.openai.com/v1"),
            model=os.getenv("MODEL_NAME", "gpt-4.1-mini"),
            timeout_seconds=_read_int_env("MODEL_TIMEOUT_SECONDS", 120),
            max_tokens=_read_optional_int_env("MODEL_MAX_TOKENS"),
            temperature=_read_optional_float_env("MODEL_TEMPERATURE"),
            max_retries=_read_int_env("MODEL_MAX_RETRIES", 2),
        )

    def chat(
        self,
        *,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.2,
        max_tokens: Optional[int] = None,
    ) -> ChatResponse:
        """
        Call the chat completions API and normalize the result.

        Some OpenAI-compatible providers vary slightly. This method handles the
        common structure:
            response["choices"][0]["message"]
        and extracts message["tool_calls"] if present.
        """
        request_temperature = self.temperature if self.temperature is not None else temperature
        request_max_tokens = self.max_tokens if max_tokens is None else max_tokens
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": request_temperature,
        }
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        if request_max_tokens is not None:
            payload["max_tokens"] = request_max_tokens

        url = f"{self.base_url}/chat/completions"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url=url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
        )

        data = self._request_json(req)

        try:
            message = data["choices"][0]["message"]
        except Exception as exc:  # noqa: BLE001 - normalize provider errors
            raise RuntimeError(f"Unexpected model API response: {data}") from exc

        content = message.get("content") or ""
        if isinstance(content, list):
            # Some providers return multimodal chunks. Join text-like parts.
            content = "\n".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            )

        return ChatResponse(
            content=str(content),
            raw_message=message,
            tool_calls=_normalize_tool_calls(message),
        )

    def _request_json(self, req: urllib.request.Request) -> Dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout_seconds) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                body = exc.read().decode("utf-8", errors="replace")
                if exc.code in self.TRANSIENT_STATUS_CODES and attempt < self.max_retries:
                    self._sleep_before_retry(attempt)
                    continue
                redacted = _redact_text(body, secrets=[self.api_key])
                raise RuntimeError(f"Model API HTTPError {exc.code}: {redacted[:1000]}") from exc
            except urllib.error.URLError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    self._sleep_before_retry(attempt)
                    continue
                raise RuntimeError(f"Model API connection error after retries: {_redact_text(str(exc), [self.api_key])}") from exc
            except TimeoutError as exc:
                last_error = exc
                if attempt < self.max_retries:
                    self._sleep_before_retry(attempt)
                    continue
                raise RuntimeError("Model API request timed out after retries") from exc

        raise RuntimeError(f"Model API request failed: {last_error}")

    def _sleep_before_retry(self, attempt: int) -> None:
        if self.backoff_base_seconds:
            time.sleep(self.backoff_base_seconds * (2**attempt))


class MockModelClient:
    """
    Tiny deterministic client used by tests and offline demos.

    It does not call a real model. It simply returns a final answer. You can
    modify it to simulate tool calls when learning the agent loop.
    """

    def chat(self, *, messages: List[Dict[str, Any]], tools=None, temperature: float = 0.2, max_tokens=None) -> ChatResponse:
        last_user = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user = str(msg.get("content", ""))
                break
        return ChatResponse(
            content=f"[Mock answer] I received your request: {last_user}",
            raw_message={"role": "assistant", "content": "mock"},
            tool_calls=[],
        )


class MockToolCallingModelClient:
    """
    Deterministic test client that can emit scripted tool calls.

    Each script item may be a ChatResponse or a dict with ``content`` and
    ``tool_calls`` keys. After the script is exhausted, the client returns a
    final answer that includes the last user request.
    """

    def __init__(self, script: Iterable[ChatResponse | Dict[str, Any]] | None = None):
        self.script = list(script or [])
        self.calls = 0

    def chat(
        self,
        *,
        messages: List[Dict[str, Any]],
        tools=None,
        temperature: float = 0.2,
        max_tokens=None,
    ) -> ChatResponse:
        if self.calls < len(self.script):
            item = self.script[self.calls]
            self.calls += 1
            if isinstance(item, ChatResponse):
                return item
            content = str(item.get("content") or "")
            tool_calls = list(item.get("tool_calls") or [])
            raw_message = item.get("raw_message") or {
                "role": "assistant",
                "content": content,
                "tool_calls": tool_calls,
            }
            return ChatResponse(content=content, raw_message=raw_message, tool_calls=tool_calls)

        last_user = ""
        for msg in reversed(messages):
            if msg.get("role") == "user":
                last_user = str(msg.get("content", ""))
                break
        self.calls += 1
        return ChatResponse(
            content=f"[Mock final answer] {last_user}",
            raw_message={"role": "assistant", "content": f"[Mock final answer] {last_user}"},
            tool_calls=[],
        )

    @staticmethod
    def tool_call(name: str, arguments: Dict[str, Any], call_id: str = "mock_call_1") -> Dict[str, Any]:
        """Build an OpenAI-style mock tool call."""
        return {
            "id": call_id,
            "type": "function",
            "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)},
        }


def _normalize_tool_calls(message: Dict[str, Any]) -> List[Dict[str, Any]]:
    tool_calls = message.get("tool_calls") or []
    normalized: List[Dict[str, Any]] = []

    for idx, call in enumerate(tool_calls):
        if not isinstance(call, dict):
            continue
        function = call.get("function") or {}
        name = function.get("name") or call.get("name")
        arguments = function.get("arguments")
        if arguments is None:
            arguments = call.get("arguments", "{}")
        normalized.append(
            {
                "id": call.get("id") or f"call_{idx}",
                "type": call.get("type") or "function",
                "function": {"name": name, "arguments": arguments},
            }
        )

    function_call = message.get("function_call")
    if isinstance(function_call, dict):
        normalized.append(
            {
                "id": "function_call_0",
                "type": "function",
                "function": {
                    "name": function_call.get("name"),
                    "arguments": function_call.get("arguments", "{}"),
                },
            }
        )

    return [call for call in normalized if call["function"].get("name")]


def _read_int_env(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _read_optional_int_env(name: str) -> Optional[int]:
    value = os.getenv(name)
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _read_optional_float_env(name: str) -> Optional[float]:
    value = os.getenv(name)
    if not value:
        return None
    try:
        return float(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a float") from exc


def _redact_text(text: str, secrets: Iterable[str] = ()) -> str:
    redacted = text
    for secret in secrets:
        if secret:
            redacted = redacted.replace(secret, "[REDACTED]")
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", redacted)
    redacted = re.sub(r"(api[_-]?key['\"]?\s*[:=]\s*['\"]?)[^'\"\s,}]+", r"\1[REDACTED]", redacted, flags=re.I)
    return redacted
