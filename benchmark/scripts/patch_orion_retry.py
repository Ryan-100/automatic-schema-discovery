"""
patch_orion_retry.py
Updates stream_orion in populate_mse2_pilot.py to include exponential backoff on HTTP 429.
"""
from pathlib import Path
import re

target_file = Path("benchmark/scripts/populate_mse2_pilot.py")
content = target_file.read_text(encoding="utf-8")

old_code = '''def stream_orion(model: str, prompt: str, api_key: str) -> tuple[str, dict[str, Any] | None, str | None]:
    """Call Orion through the OpenAI SDK, passing provider options via extra_body."""
    client = OpenAI(
        base_url=BASE_URL,
        api_key=api_key,
        timeout=900,
        max_retries=0,
    )
    text_parts: list[str] = []
    usage: dict[str, Any] | None = None
    finish_reason: str | None = None

    def collect_text(value: Any) -> None:
        if isinstance(value, str):
            text_parts.append(value)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, str):
                    text_parts.append(item)
                elif isinstance(item, dict) and isinstance(item.get("text"), str):
                    text_parts.append(item["text"])
                elif isinstance(getattr(item, "text", None), str):
                    text_parts.append(item.text)

    try:
        stream = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You extract scientific facts into relational JSON. Follow the provided evidence and schema rules exactly."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            max_tokens=MAX_OUTPUT_TOKENS,
            stream=True,
            extra_body={"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
        )
        for event in stream:
            event_usage = getattr(event, "usage", None)
            if event_usage is not None:
                usage = event_usage.model_dump() if hasattr(event_usage, "model_dump") else dict(event_usage)
            for choice in event.choices:
                collect_text(getattr(choice.delta, "content", None))
                if choice.finish_reason:
                    finish_reason = choice.finish_reason
        stream.close()
    except Exception as exc:
        status = getattr(exc, "status_code", None)
        body = getattr(exc, "body", None)
        if status is not None:
            detail = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False) if body is not None else str(exc)
            raise RuntimeError(f"Orion HTTP {status}: {detail[:1500]}") from None
        raise RuntimeError(f"Orion SDK request failed ({type(exc).__name__}): {str(exc)[:1000]}") from None
    finally:
        client.close()

    result = "".join(text_parts).strip()
    if not result:
        raise RuntimeError(
            "Orion returned no message content; "
            f"finish_reason={finish_reason}. The response may have exhausted its output limit before the answer."
        )
    return result, usage, finish_reason'''

new_code = '''def stream_orion(model: str, prompt: str, api_key: str, max_retries: int = 5) -> tuple[str, dict[str, Any] | None, str | None]:
    """Call Orion through the OpenAI SDK with automatic exponential backoff on HTTP 429 and transient errors."""
    for attempt in range(1, max_retries + 1):
        client = OpenAI(
            base_url=BASE_URL,
            api_key=api_key,
            timeout=900,
            max_retries=0,
        )
        text_parts: list[str] = []
        usage: dict[str, Any] | None = None
        finish_reason: str | None = None

        def collect_text(value: Any) -> None:
            if isinstance(value, str):
                text_parts.append(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict) and isinstance(item.get("text"), str):
                        text_parts.append(item["text"])
                    elif isinstance(getattr(item, "text", None), str):
                        text_parts.append(item.text)

        try:
            stream = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You extract scientific facts into relational JSON. Follow the provided evidence and schema rules exactly."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                max_tokens=MAX_OUTPUT_TOKENS,
                stream=True,
                extra_body={"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
            )
            for event in stream:
                event_usage = getattr(event, "usage", None)
                if event_usage is not None:
                    usage = event_usage.model_dump() if hasattr(event_usage, "model_dump") else dict(event_usage)
                for choice in event.choices:
                    collect_text(getattr(choice.delta, "content", None))
                    if choice.finish_reason:
                        finish_reason = choice.finish_reason
            stream.close()

            result = "".join(text_parts).strip()
            if not result:
                raise RuntimeError(
                    f"Orion returned no message content; finish_reason={finish_reason}."
                )
            return result, usage, finish_reason

        except Exception as exc:
            status = getattr(exc, "status_code", None)
            body = getattr(exc, "body", None)
            detail = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False) if body is not None else str(exc)

            # Catch 429 rate limit / max_parallel_requests throttling
            if status == 429 or "429" in str(exc) or "Rate limit" in detail or "max_parallel_requests" in detail:
                wait_time = 4.0 * attempt + 1.0
                print(f"\\n[!] [Orion 429 Throttling] Attempt {attempt}/{max_retries}: Hit gateway limit. Pausing {wait_time:.1f}s before retry...", flush=True)
                time.sleep(wait_time)
                continue

            # Catch transient 5xx server errors
            if attempt < max_retries and (status in (500, 502, 503, 504) or "timeout" in str(exc).lower()):
                wait_time = 3.0 * attempt
                print(f"\\n[!] [Orion Server {status}] Attempt {attempt}/{max_retries}: Retrying in {wait_time:.1f}s...", flush=True)
                time.sleep(wait_time)
                continue

            if status is not None:
                raise RuntimeError(f"Orion HTTP {status}: {detail[:1500]}") from None
            raise RuntimeError(f"Orion SDK request failed ({type(exc).__name__}): {str(exc)[:1000]}") from None
        finally:
            client.close()

    raise RuntimeError(f"Orion request failed after {max_retries} attempts.")'''

# Normalize line endings
content_norm = content.replace("\r\n", "\n")
old_code_norm = old_code.replace("\r\n", "\n")

if old_code_norm in content_norm:
    content_norm = content_norm.replace(old_code_norm, new_code.replace("\r\n", "\n"))
    target_file.write_text(content_norm, encoding="utf-8")
    print("SUCCESS: Patched stream_orion with robust retry handler.")
else:
    print("ERROR: old_code not found in content.")

