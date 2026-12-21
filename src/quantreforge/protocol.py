"""Per-trial policy shared by Chat Completions, Responses and Messages."""

import json
import random
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path

OUTPUT = 81920
CONTEXT = 131072
RESERVE = 4096
CONTINUATIONS = 4
CONTINUE = "Continue the same task from where you stopped. Give the next visible answer or tool call."
BACKOFF = (5, 15, 45)
CHAT = "chat/completions"
RESPONSES = "responses"
MESSAGES = "messages"


@lru_cache(maxsize=1)
def encoder():
    # Never fetch tokenizer assets, nor import litellm (which can fetch metadata).
    package = find_spec("litellm")
    if package and package.origin and find_spec("tokenizers"):
        source = (
            Path(package.origin).parent
            / "litellm_core_utils/tokenizers/deepseek_tokenizer.json"
        )
        if source.is_file():
            from tokenizers import Tokenizer

            tokenizer = Tokenizer.from_file(str(source))
            tokenizer.no_truncation()
            tokenizer.no_padding()
            return tokenizer
    return None


def estimate(body):
    packed = json.dumps(
        body, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    overhead = 8 * (
        len(body.get("tools", []))
        + sum(
            len(body[k]) for k in ("messages", "input") if isinstance(body.get(k), list)
        )
    )
    tokenizer = encoder() if body["model"].lower().startswith("deepseek") else None
    if tokenizer is None:
        return len(packed.encode()) + overhead
    return (
        sum(
            len(tokenizer.encode(packed[i : i + 32768], add_special_tokens=False).ids)
            for i in range(0, len(packed), 32768)
        )
        + overhead
    )


def allocate(inputs, spent=0, budget=None):
    limits = [OUTPUT, CONTEXT - inputs - RESERVE]
    if budget is not None:
        limits.append(budget - spent - inputs - RESERVE)
    return max(0, min(limits))


def delay(index, header, jitter=random.uniform):
    if header:
        try:
            if header.isascii() and header.isdigit():
                seconds = int(header)
            else:
                seconds = max(
                    0,
                    (parsedate_to_datetime(header) - datetime.now(UTC)).total_seconds(),
                )
            if seconds <= 120:
                return seconds
        except (ValueError, TypeError, OverflowError):
            pass
    return BACKOFF[index] * (1 + jitter(0, 0.25))


def normalize(route, body, model):
    if (
        not isinstance(body, dict)
        or body.get("model") != model
        or type(body.get("stream", False)) is not bool
        or body.get("store", False) is not False
        or body.get("n", 1) != 1
        or body.get("previous_response_id") is not None
        or "conversation" in body
        or body.get("background")
        or "prompt" in body
    ):
        raise ValueError("invalid request")
    body = body.copy()
    field = "input" if route == RESPONSES else "messages"
    if route == RESPONSES and isinstance(body.get(field), str):
        body[field] = [{"role": "user", "content": body[field]}]
    if not isinstance(body.get(field), list) or not body[field]:
        raise ValueError("missing conversation")
    if not isinstance(body.get("tools", []), list):
        raise TypeError("invalid tools")
    for tool in body.get("tools", []):
        if not isinstance(tool, dict) or (
            tool.get("type", "custom")
            not in (("custom",) if route == MESSAGES else ("function", "custom"))
        ):
            raise ValueError("only local tools supported")
    for key in ("max_tokens", "max_output_tokens", "max_completion_tokens"):
        body.pop(key, None)
    if route == CHAT and body.get("stream"):
        body["stream_options"] = {"include_usage": True}
    if route != MESSAGES:
        body["store"] = False
    return body


def continued(route, body):
    field = "input" if route == RESPONSES else "messages"
    return {**body, field: [*body[field], {"role": "user", "content": CONTINUE}]}


def events(payload, streaming):
    if not streaming:
        yield json.loads(payload)
        return
    for block in payload.decode().replace("\r\n", "\n").split("\n\n"):
        data = "\n".join(
            line[5:].strip() for line in block.splitlines() if line.startswith("data:")
        )
        if data:
            yield None if data == "[DONE]" else json.loads(data)


def summarize(route, payload, streaming, model):
    """Inspect a complete upstream reply. Never put deltas or reasoning in receipts."""
    usage = {}
    done = visible = tools = matched = False
    reason = None
    for event in events(payload, streaming):
        if done:
            raise ValueError("unexpected trailing data")
        if event is None:
            if route != CHAT:
                raise ValueError("unexpected terminator")
            done = True
            continue
        kind = event.get("type")
        if event.get("error") or kind in ("error", "response.failed"):
            raise ValueError("upstream error")
        chunk = event
        if route == CHAT:
            for choice in event.get("choices", []):
                delta = choice.get("delta") or choice.get("message") or {}
                content = delta.get("content")
                if isinstance(content, list):
                    content = "".join(
                        p.get("text", "")
                        for p in content
                        if p.get("type") in ("text", "output_text")
                    )
                visible |= bool((content or choice.get("text") or "").strip())
                tools |= bool(delta.get("tool_calls") or delta.get("function_call"))
                reason = (
                    choice.get("finish_reason")
                    or choice.get("stopReason")
                    or delta.get("stopReason")
                    or reason
                )
            reason = event.get("finish_reason") or event.get("stopReason") or reason
        elif route == RESPONSES:
            chunk = event.get("response", {}) if streaming else event
            done = kind in ("response.completed", "response.incomplete")
            if done or not streaming:
                reason = (chunk.get("incomplete_details") or {}).get(
                    "reason"
                ) or chunk.get("status")
            visible |= kind == "response.output_text.delta" and bool(
                event["delta"].strip()
            )
            tools |= kind in (
                "response.function_call_arguments.delta",
                "response.custom_tool_call_input.delta",
            )
            for item in [*chunk.get("output", []), event.get("item", {})]:
                tools |= item.get("type") in ("function_call", "custom_tool_call")
                visible |= any(
                    p.get("text", "").strip()
                    for p in item.get("content", [])
                    if p.get("type") == "output_text"
                )
        else:
            chunk = event.get("message", event)
            done = kind == "message_stop"
            delta = event.get("delta", {})
            reason = delta.get("stop_reason") or chunk.get("stop_reason") or reason
            for part in [
                *chunk.get("content", []),
                event.get("content_block", {}),
                delta,
            ]:
                visible |= bool(part.get("text", "").strip())
                tools |= part.get("type") in ("tool_use", "input_json_delta")
        if chunk.get("model"):
            if chunk["model"] != model:
                raise ValueError("model mismatch")
            matched = True
        usage.update(chunk.get("usage") or {})
    if not matched or not reason or (streaming and not done):
        raise ValueError("incomplete reply")
    keys = (
        ("prompt_tokens", "completion_tokens")
        if route == CHAT
        else ("input_tokens", "output_tokens")
    )
    counts = [usage.get(key) for key in keys]
    if route == MESSAGES:
        counts += [
            usage.get(k, 0)
            for k in ("cache_creation_input_tokens", "cache_read_input_tokens")
        ]
    total = usage.get("total_tokens")
    if all(type(n) is int and n >= 0 for n in counts):
        if total is not None and total < sum(counts):
            raise ValueError("inconsistent usage")
        total = total if total is not None else sum(counts)
    elif any(n is not None for n in counts):
        raise ValueError("invalid usage")
    if type(total) is not int or total <= 0:
        raise ValueError("missing usage")
    truncated = reason in ("length", "max_tokens", "max_output_tokens") and not (
        visible or tools
    )
    return total, truncated
