"""One local Unix-socket gateway per Harbor trial. No SDK or model calls at import."""

import argparse
import asyncio
import hashlib
import json
import os
import re
import time
from contextlib import nullcontext
from pathlib import Path
from urllib.parse import urlsplit

import aiohttp
from aiohttp import web

from . import protocol as p
from .prepare import TASK

MAX_REPLY = 32 << 20
MAX_BACKOFF = 225  # Leave headroom under the clients' 300s header timeout.


class Failure(Exception):
    """Only constant, non-sensitive codes may cross the proxy boundary."""

    def __init__(self, reason, *, stop_reason=None):
        super().__init__(reason)
        self.stop_reason = stop_reason


def reply_error(data, streaming=False):
    try:
        for event in p.events(data, streaming):
            error = event.get("error") if isinstance(event, dict) else None
            if isinstance(error, dict):
                return error
    except (ValueError, RecursionError):
        pass  # A malformed error body has no trustworthy identifiers.
    return {}


def error_fields(error, body, key):
    """Keep only short identifiers, never messages or echoed request data."""
    if not error:
        return {}
    request = json.dumps(body, ensure_ascii=False)
    return {
        f"error_{name}": value
        for name in ("code", "type")
        if isinstance(value := error.get(name), str)
        and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", value)
        and key.lower() not in value.lower()
        and value not in request
    }


class Gateway:
    def __init__(
        self,
        base,
        key,
        model,
        *,
        seconds=3600,
        budget=None,
        continuations=p.CONTINUATIONS,
        heartbeat=45,
        max_requests=None,
        chat_only=False,
        route=None,
        sleep=asyncio.sleep,
        record=lambda row: print(json.dumps(row), flush=True),
    ):
        url = urlsplit(base)
        local = url.scheme == "http" and url.hostname in ("127.0.0.1", "::1")
        if (
            not url.hostname
            or (url.scheme != "https" and not local)
            or url.username is not None
            or url.query
            or url.fragment
            or url.path.rstrip("/") != "/v1"
        ):
            raise ValueError("expected trusted HTTPS /v1 endpoint or loopback mock")
        if not key or not all(33 <= ord(c) <= 126 for c in key) or not model:
            raise ValueError("missing or invalid upstream configuration")
        if seconds <= 0 or continuations < 0 or (budget is not None and budget <= 0):
            raise ValueError("invalid trial limits")
        if max_requests is not None and (
            type(max_requests) is not int or max_requests < 1
        ):
            raise ValueError("invalid upstream request cap")
        self.max_requests = max_requests
        self.route = p.CHAT if chat_only else route
        self.streaming = False
        self.requests = 0
        self.base, self.key, self.model = base.rstrip("/"), key, model
        self.budget, self.continuations = budget, continuations
        self.deadline = time.monotonic() + seconds
        self.heartbeat, self.sleep, self.record = heartbeat, sleep, record
        self.spent = self.rounds = 0
        self.blocked = False
        self.pending = None
        self.lock = asyncio.Lock()

    async def client_context(self, app):
        async with aiohttp.ClientSession(
            trust_env=False,
            cookie_jar=aiohttp.DummyCookieJar(),
            timeout=aiohttp.ClientTimeout(total=None, connect=30, sock_read=300),
        ) as self.client:
            yield

    async def shutdown(self, app):
        # aiohttp drains active handlers after closing the listener. Do not let
        # queued POSTs, retries or continuations run during that grace period.
        self.blocked = True
        if self.pending is not None:
            self.pending.cancel()

    def app(self):
        app = web.Application(client_max_size=MAX_REPLY)
        app.cleanup_ctx.append(self.client_context)
        app.on_shutdown.append(self.shutdown)
        for route in (self.route,) if self.route else (p.CHAT, p.RESPONSES, p.MESSAGES):
            app.router.add_post("/v1/" + route, self.handle)
        return app

    async def request(self, route, body, diagnostics):
        if route == p.MESSAGES:
            headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01"}
        else:
            headers = {"Authorization": "Bearer " + self.key}
        self.streaming = False
        for attempt in range(1, p.MAX_ATTEMPTS + 1):
            # Serialized by handle(). Count every POST, including 429 retries,
            # continuations and attempts with unknown billing after a disconnect.
            if self.max_requests is not None and self.requests >= self.max_requests:
                raise Failure("request_limit")
            self.requests += 1
            self.record({"event": "request", "request": self.requests, "route": route})
            async with self.client.post(
                f"{self.base}/{route}",
                headers=headers,
                json=body,
                allow_redirects=False,
            ) as reply:
                if reply.status == 429:
                    wait = p.delay(attempt - 1, reply.headers.get("Retry-After"))
                    if self.requests == self.max_requests:
                        reason = "request_limit"
                    elif attempt == p.MAX_ATTEMPTS or wait > self.backoff_remaining:
                        reason = "rate_limit"
                    elif time.monotonic() + wait >= self.deadline:
                        reason = "deadline"
                    else:
                        reason = None
                    if reason:
                        event = {"event": "rejected", "status": 429, "attempt": attempt}
                        if reason == "rate_limit" and attempt < p.MAX_ATTEMPTS:
                            event["reason"] = "backoff_limit"
                        self.record(event)
                        raise Failure(reason)
                    # A retry event settles this POST before shutdown can cancel sleep.
                    self.record({"event": "retry", "attempt": attempt, "wait_s": wait})
                else:
                    diagnostics["http_status"] = reply.status
                    media = reply.content_type.lower()
                    if (
                        "Content-Type" in reply.headers
                        and re.fullmatch(
                            r"[a-z0-9.+_-]{1,64}/[a-z0-9.+_-]{1,64}", media
                        )
                        and self.key.lower() not in media
                    ):
                        diagnostics["content_type"] = media
                    expected = (
                        "text/event-stream"
                        if body.get("stream")
                        else "application/json"
                    )
                    rejected = reply.status != 200 or media != expected
                    if (
                        rejected
                        and media != "application/json"
                        and not media.endswith("+json")
                    ):
                        raise Failure("upstream_rejected")
                    self.streaming = not rejected
                    data = bytearray()
                    async for part in reply.content.iter_chunked(65536):
                        if len(data) + len(part) > MAX_REPLY:
                            raise Failure("reply_too_large")
                        data.extend(part)
                    if rejected:
                        error = reply_error(data)
                        if (
                            reply.status == 400
                            and media == "application/json"
                            and error.get("code") == "context_length_exceeded"
                        ):
                            self.record({"event": "context_limit", "attempt": attempt})
                            raise Failure("context_limit")
                        diagnostics.update(error_fields(error, body, self.key))
                        raise Failure("upstream_rejected")
                    if self.key.encode() in data:
                        raise Failure("unsafe_reply")
                    return bytes(data), attempt
            self.backoff_remaining -= wait
            self.backing_off = True
            await self.sleep(wait)
            self.backing_off = False

    async def complete(self, route, body, diagnostics):
        limit = "max_output_tokens" if route == p.RESPONSES else "max_tokens"
        for index in range(self.continuations + 1):
            diagnostics.clear()
            inputs = p.estimate(body)
            tokens = p.allocate(inputs, self.spent, self.budget)
            if not tokens:
                if not p.allocate(inputs) and p.allocate(0, self.spent, self.budget):
                    self.record({"event": "context_limit"})
                    raise Failure("context_limit")
                raise Failure("token_budget_or_context", stop_reason="token_budget")
            diagnostics.update(input_estimate=inputs, max_tokens=tokens)
            payload, attempts = await self.request(
                route, {**body, limit: tokens}, diagnostics
            )
            self.rounds += 1
            streaming = body.get("stream")
            try:
                used, truncated = p.summarize(route, payload, streaming, self.model)
            except ValueError:
                error = reply_error(payload, streaming)
                diagnostics.update(error_fields(error, body, self.key))
                raise
            self.spent += used
            self.record(
                {
                    "event": "usage",
                    "round": self.rounds,
                    "route": route,
                    "continuation": index,
                    "attempts": attempts,
                    "input_estimate": inputs,
                    "max_tokens": tokens,
                    "tokens": used,
                    "spent": self.spent,
                }
            )
            if self.budget is not None and self.spent > self.budget:
                raise Failure("budget_exceeded")
            if not truncated:
                return payload
            if index == self.continuations:
                self.blocked = True
                self.record({"event": "stopped", "reason": "continuation_limit"})
                return payload
            body = p.continued(route, body)

    async def handle(self, req):
        route = req.path.removeprefix("/v1/")
        try:
            body = p.normalize(route, json.loads(await req.read()), self.model)
        except (ValueError, TypeError, RecursionError):
            return web.json_response(
                {"error": {"message": "invalid_request"}}, status=400
            )
        async with self.lock:
            if not self.blocked and time.monotonic() >= self.deadline:
                self.blocked = True
                self.record({"event": "stopped", "reason": "deadline"})
            if self.blocked:
                return web.json_response(
                    {"error": {"message": "trial_closed"}}, status=403
                )
            headers = {
                "Content-Type": "text/event-stream"
                if body.get("stream")
                else "application/json",
                "Cache-Control": "no-store",
            }
            self.backoff_remaining = MAX_BACKOFF
            self.backing_off = False
            diagnostics = {}
            pending = self.pending = asyncio.create_task(
                self.complete(route, body, diagnostics)
            )
            out = None
            deadline = asyncio.timeout(self.deadline - time.monotonic())
            try:
                async with deadline:
                    if body.get("stream"):
                        # Buffer until usage, termination and continuation are known.
                        while not (
                            await asyncio.wait({pending}, timeout=self.heartbeat)
                        )[0]:
                            # Do not commit HTTP 200 while waiting on a possible 429.
                            if not self.streaming:
                                continue
                            if out is None:
                                out = web.StreamResponse(headers=headers)
                                await out.prepare(req)
                            await out.write(b": waiting\n\n")
                    payload = await pending
                    if out is not None:
                        await out.write_eof(payload)
                        return out
                    return web.Response(body=payload, headers=headers)
            except asyncio.CancelledError:
                if self.backing_off and not self.blocked:
                    # Only a settled 429 is safe to abandon; never reopen shutdown.
                    self.record({"event": "retry_cancelled"})
                else:
                    self.blocked = True
                raise
            except Exception as exc:  # noqa: BLE001 - sanitize all transport and parsing failures
                reason = str(exc) if isinstance(exc, Failure) else "model_service_error"
                if isinstance(exc, TimeoutError) and deadline.expired():
                    reason = "deadline"
                error = {"error": {"message": reason}}
                status = 400
                if reason == "context_limit":
                    error["error"] = {
                        "message": "maximum context length exceeded",
                        "type": "invalid_request_error",
                        "code": "context_length_exceeded",
                    }
                elif reason == "rate_limit":
                    status = 429
                else:
                    # Unknown billing or failed streams must never be retried.
                    self.blocked = True
                    event = {"event": "stopped", "reason": reason}
                    if reason in ("upstream_rejected", "model_service_error"):
                        event.update(diagnostics)
                    if isinstance(exc, Failure) and exc.stop_reason:
                        event["stop_reason"] = exc.stop_reason
                    self.record(event)
                if out is not None:
                    await out.write_eof(
                        b"data: " + json.dumps(error).encode() + b"\n\n"
                    )
                    return out
                return web.json_response(error, status=status)
            finally:
                self.pending = None
                pending.cancel()
                await asyncio.gather(pending, return_exceptions=True)


def main():
    from dotenv import load_dotenv

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True)
    env = parser.add_mutually_exclusive_group()
    env.add_argument("--env-file", type=Path, default=Path(".env"))
    env.add_argument("--env-only", action="store_true", help="Do not load dotenv files")
    parser.add_argument("--model", default="DeepSeek-V4.1-Flash")
    parser.add_argument("--seconds", type=int, default=3600)
    parser.add_argument("--token-budget", type=int)
    parser.add_argument(
        "--audit-log",
        type=Path,
        help="Write events here and emit a close receipt on stdout",
    )
    parser.add_argument(
        "--max-requests",
        type=int,
        help="Hard cap including 429 retries and continuations",
    )
    routes = parser.add_mutually_exclusive_group()
    routes.add_argument(
        "--chat-only", action="store_true", help="Expose only Chat Completions"
    )
    routes.add_argument("--route", choices=(p.CHAT, p.RESPONSES, p.MESSAGES))
    parser.add_argument("--continuations", type=int, default=p.CONTINUATIONS)
    args = parser.parse_args()
    if not TASK.fullmatch(args.task):
        parser.error("invalid task ID")
    if not args.env_only:
        load_dotenv(args.env_file, override=True)
    root = Path(os.getenv("QB_GATEWAY_DIR", ""))
    if (
        not root.is_absolute()
        or root.is_symlink()
        or not root.is_dir()
        or any(root.iterdir())
        or root.stat().st_mode & 0o077
    ):
        parser.error(
            "QB_GATEWAY_DIR must be an empty private absolute directory (0700)"
        )
    digest = hashlib.sha256()

    def record(row):
        line = json.dumps({"task": args.task, **row})
        if audit is None:
            print(line, flush=True)
        else:
            data = (line + "\n").encode()
            digest.update(data)
            audit.write(data)
            audit.flush()

    gateway = Gateway(
        os.getenv("QB_BASE_URL", "https://token.pjlab.org.cn/v1"),
        os.environ.pop("QB_API_KEY", ""),
        args.model,
        seconds=args.seconds,
        budget=args.token_budget,
        max_requests=args.max_requests,
        chat_only=args.chat_only,
        route=args.route,
        continuations=args.continuations,
        record=record,
    )
    with args.audit_log.open("xb") if args.audit_log else nullcontext() as audit:
        web.run_app(
            gateway.app(),
            path=str(root / f"{args.task}.sock"),
            print=None,
            access_log=None,
            handler_cancellation=True,
        )
    if args.audit_log:
        # Independent of disk contents: only the owning process receives this
        # receipt, and only after graceful shutdown and a successful log close.
        print(
            json.dumps(
                {
                    "task": args.task,
                    "upstream": {"base_url": gateway.base, "model": gateway.model},
                    "token_budget": gateway.budget,
                    "max_requests": gateway.max_requests,
                    "requests": gateway.requests,
                    "tokens": gateway.spent,
                    "sha256": digest.hexdigest(),
                }
            )
        )


if __name__ == "__main__":
    main()
