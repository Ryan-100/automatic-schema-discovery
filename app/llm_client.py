"""Thread-safe OpenAI-compatible streaming client with Orion support and 429 retry backoff."""
from __future__ import annotations

import json
import random
import threading
import time
from typing import Any, Callable

import httpx
from openai import OpenAI

_CLIENT_LOCK = threading.Lock()
_CLIENT_CACHE: dict[tuple[str, str], OpenAI] = {}
_REQUEST_SEMAPHORE = threading.Semaphore(4)


def is_orion_url(base_url: str) -> bool:
    return "orion.cmkl.ai" in (base_url or "").lower()


def get_client(base_url: str, api_key: str) -> OpenAI:
    key_tuple = (base_url.rstrip("/"), api_key)
    with _CLIENT_LOCK:
        client = _CLIENT_CACHE.get(key_tuple)
        if client is None:
            http_client = httpx.Client(
                limits=httpx.Limits(max_keepalive_connections=10, max_connections=20, keepalive_expiry=120.0),
                timeout=httpx.Timeout(600.0, connect=45.0),
            )
            client = OpenAI(
                base_url=base_url.rstrip("/"),
                api_key=api_key,
                http_client=http_client,
                max_retries=0,
            )
            _CLIENT_CACHE[key_tuple] = client
        return client


def _collect_text(value: Any, parts: list[str]) -> None:
    if isinstance(value, str):
        parts.append(value)
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
            elif isinstance(getattr(item, "text", None), str):
                parts.append(item.text)


def stream_chat_completion(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float = 0.0,
    max_tokens: int | None = None,
    tools: list[dict[str, Any]] | None = None,
    retries: int = 5,
    on_retry: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Stream a chat completion (with optional tool calls) and handle 429/5xx retries."""
    if not api_key or not api_key.strip():
        raise RuntimeError(
            "API key is not configured. Set LLM_API_KEY (or ORION_API_KEY) in .env or open API Settings."
        )

    client = get_client(base_url, api_key)
    request_kwargs: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "stream": True,
    }
    if max_tokens is not None:
        request_kwargs["max_tokens"] = max_tokens
    if tools:
        request_kwargs["tools"] = tools
        request_kwargs["tool_choice"] = "auto"
    if is_orion_url(base_url):
        request_kwargs["extra_body"] = {
            "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}
        }

    for attempt in range(1, retries + 1):
        content_parts: list[str] = []
        calls: dict[int, dict[str, Any]] = {}
        finish_reason: str | None = None
        usage: dict[str, Any] = {}
        try:
            with _REQUEST_SEMAPHORE:
                stream = client.chat.completions.create(**request_kwargs)
                try:
                    for chunk in stream:
                        chunk_usage = getattr(chunk, "usage", None)
                        if chunk_usage is not None:
                            usage = (
                                chunk_usage.model_dump()
                                if hasattr(chunk_usage, "model_dump")
                                else dict(chunk_usage)
                            )
                        choices = getattr(chunk, "choices", None) or []
                        if not choices:
                            continue
                        choice = choices[0]
                        delta = getattr(choice, "delta", None)
                        if delta is not None:
                            _collect_text(getattr(delta, "content", None), content_parts)
                            for tc in getattr(delta, "tool_calls", None) or []:
                                item = calls.setdefault(
                                    tc.index,
                                    {
                                        "id": "",
                                        "type": "function",
                                        "function": {"name": "", "arguments": ""},
                                    },
                                )
                                if tc.id:
                                    item["id"] = tc.id
                                if tc.type:
                                    item["type"] = tc.type
                                if tc.function:
                                    if tc.function.name:
                                        item["function"]["name"] += tc.function.name
                                    if tc.function.arguments:
                                        item["function"]["arguments"] += tc.function.arguments
                        if getattr(choice, "finish_reason", None):
                            finish_reason = choice.finish_reason
                finally:
                    stream.close()

            tool_calls = [calls[idx] for idx in sorted(calls)]
            content = "".join(content_parts).strip()
            if not content and not tool_calls:
                raise RuntimeError(f"Empty model response (finish_reason={finish_reason}).")
            return {
                "content": content,
                "tool_calls": tool_calls,
                "finish_reason": finish_reason,
                "usage": usage,
            }

        except Exception as exc:
            status = getattr(exc, "status_code", None)
            body = getattr(exc, "body", None)
            detail = (
                body
                if isinstance(body, str)
                else json.dumps(body, ensure_ascii=False)
                if body is not None
                else str(exc)
            )
            err_lower = f"{exc} {detail}".lower()
            is_auth = status in (401, 403) or "invalid api key" in err_lower or "unauthorized" in err_lower
            if is_auth:
                raise RuntimeError(f"API authentication failed (HTTP {status or '401'}). Check your API key.") from None

            is_429 = status == 429 or "429" in err_lower or "rate limit" in err_lower or "max_parallel_requests" in err_lower
            is_transient = status in (500, 502, 503, 504) or "timeout" in err_lower or "connection" in err_lower

            if attempt < retries and (is_429 or is_transient):
                wait_s = min(
                    60.0,
                    ((4.0 if is_429 else 2.0) * (2.0 ** (attempt - 1))) + random.uniform(0.5, 2.5),
                )
                msg = (
                    f"Rate limited (attempt {attempt}/{retries}); waiting {wait_s:.1f}s..."
                    if is_429
                    else f"Transient API error ({status or type(exc).__name__}, attempt {attempt}/{retries}); retrying in {wait_s:.1f}s..."
                )
                if on_retry:
                    on_retry(msg)
                time.sleep(wait_s)
                continue

            if status is not None:
                raise RuntimeError(f"LLM API HTTP {status}: {detail[:600]}") from None
            raise RuntimeError(f"LLM API request failed ({type(exc).__name__}): {str(exc)[:600]}") from None

    raise RuntimeError(f"LLM API failed after {retries} attempts.")
