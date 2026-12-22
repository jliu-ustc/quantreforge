import asyncio
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import UTC, datetime, timedelta
from email.utils import format_datetime
from unittest.mock import AsyncMock

import pytest
from aiohttp import ClientConnectionError, ClientSession, UnixConnector, web
from aiohttp.test_utils import TestClient, TestServer

from quantreforge import protocol as p
from quantreforge.gateway import Gateway, main

MODEL = "fixture-model"
KEY = "synthetic-upstream-only"


@pytest.mark.parametrize(
    "inputs,expected",
    [(0, 81920), (45056, 81920), (45057, 81919), (126975, 1), (126976, 0)],
)
def test_context_guard(inputs, expected):
    assert p.allocate(inputs) == expected
    assert p.allocate(800, 50, 5000) == 54


def test_estimate_includes_tools():
    base = {"messages": [{"role": "user", "content": "测试"}], "model": MODEL}
    assert p.estimate({**base, "tools": [{"type": "function"}]}) > p.estimate(base)


def test_backoff():
    for header in ("invalid", None, "-1"):
        assert [p.delay(i, header, lambda a, b: a) for i in range(3)] == [5, 15, 45]
        assert [p.delay(i, header, lambda a, b: b) for i in range(3)] == [
            6.25,
            18.75,
            56.25,
        ]
    assert p.delay(1, "300") == 300
    assert p.delay(1, "900") == 600
    assert p.delay(6, None) == 120
    assert p.delay(2, "0") == 0
    date = format_datetime(datetime.now(UTC) + timedelta(seconds=30))
    assert 28 < p.delay(0, date) <= 30


def sse(*events):
    return b"".join(
        b"data: " + (b"[DONE]" if x is None else json.dumps(x).encode()) + b"\n\n"
        for x in events
    )


def chat(reason="stop", **delta):
    return sse(
        {
            "model": MODEL,
            "choices": [{"delta": delta, "finish_reason": reason}],
            "usage": {"total_tokens": 100},
        },
        None,
    )


def responses(short=False):
    status = "incomplete" if short else "completed"
    return sse(
        {
            "type": f"response.{status}",
            "response": {
                "model": MODEL,
                "status": status,
                "output": [],
                "usage": {"input_tokens": 30, "output_tokens": 70},
                "incomplete_details": {"reason": "max_output_tokens"}
                if short
                else None,
            },
        }
    )


def messages(short=False):
    return sse(
        {
            "type": "message_start",
            "message": {
                "model": MODEL,
                "usage": {"input_tokens": 20, "cache_read_input_tokens": 10},
            },
        },
        {
            "type": "message_delta",
            "delta": {"stop_reason": "max_tokens" if short else "end_turn"},
            "usage": {"output_tokens": 70},
        },
        {"type": "message_stop"},
    )


@pytest.mark.parametrize(
    "delta,expected",
    [
        ({"content": "text"}, False),
        ({"content": "   "}, True),
        ({"tool_calls": [{"index": 0}]}, False),
        ({"reasoning_content": "filtered"}, True),
    ],
)
def test_length(delta, expected):
    assert p.summarize(p.CHAT, chat("length", **delta), True, MODEL) == (100, expected)


def test_native_tool_deltas_stop_continuations():
    for route, payload in [
        (
            p.MESSAGES,
            sse({"type": "content_block_start", "content_block": {"type": "tool_use"}})
            + messages(True),
        ),
        (
            p.RESPONSES,
            sse(
                {
                    "type": "response.output_item.added",
                    "item": {"type": "function_call"},
                }
            )
            + responses(True),
        ),
    ]:
        assert p.summarize(route, payload, True, MODEL) == (100, False)


def test_smoke_cli_uses_only_gateway_environment(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "gateway"
    root.mkdir(mode=0o700)
    (tmp_path / ".env").write_text(
        "QB_BASE_URL=https://wrong.invalid/v1\nQB_API_KEY=wrong\n"
    )
    monkeypatch.setenv("QB_GATEWAY_DIR", str(root))
    monkeypatch.setenv("QB_API_KEY", KEY)
    monkeypatch.setenv("QB_BASE_URL", "https://token.pjlab.org.cn/v1")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "gateway",
            "--env-only",
            "--task",
            "IM-CR-01",
            "--seconds",
            "2100",
            "--token-budget",
            "250000",
            "--max-requests",
            "16",
            "--continuations",
            "0",
            "--chat-only",
        ],
    )

    def check(app, *, path, **options):
        assert path == str(root / "IM-CR-01.sock") and options["access_log"] is None
        (route,) = app.router.routes()
        assert route.resource.canonical == "/v1/chat/completions"
        gateway = route.handler.__self__
        assert (
            gateway.max_requests == 16
            and gateway.continuations == 0
            and gateway.budget == 250000
        )
        assert 2095 < gateway.deadline - time.monotonic() <= 2100
        assert (
            gateway.model == "DeepSeek-V4.1-Flash"
            and gateway.base == "https://token.pjlab.org.cn/v1"
        )
        assert gateway.key == KEY and "QB_API_KEY" not in os.environ

    monkeypatch.setattr(web, "run_app", check)
    main()
    captured = capsys.readouterr()
    assert KEY not in captured.out + captured.err and not list(root.iterdir())


class GatewayMock(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.events, self.calls, self.script = [], [], []

        async def fake(req):
            self.calls.append((req.path, dict(req.headers), await req.json()))
            action = self.script.pop(0)
            if isinstance(action, int):
                return web.Response(status=action, headers={"Retry-After": "0"})
            if isinstance(action, dict):
                return web.json_response(action)
            if callable(action):
                action = await action(req)
            if isinstance(action, web.StreamResponse):
                return action
            return web.Response(body=action, content_type="text/event-stream")

        upstream = web.Application()
        upstream.router.add_post("/v1/{tail:.*}", fake)
        server = TestServer(upstream)
        await server.start_server()
        self.addAsyncCleanup(server.close)
        self.gateway = Gateway(
            str(server.make_url("/v1")),
            KEY,
            MODEL,
            record=self.events.append,
            sleep=AsyncMock(),
        )
        self.client = TestClient(TestServer(self.gateway.app()))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)

    async def post(self, route=p.CHAT, **extra):
        field = "input" if route == p.RESPONSES else "messages"
        body = {
            "model": MODEL,
            "stream": True,
            field: [{"role": "user", "content": "fixture-input"}],
            "max_completion_tokens": 12,
            **extra,
        }
        reply = await self.client.post(
            "/v1/" + route, json=body, headers={"Authorization": "Bearer local-only"}
        )
        payload = await reply.read()
        self.assertNotIn(KEY.encode(), payload)
        self.assertNotIn(KEY, json.dumps(self.events))
        self.assertNotIn("fixture-input", json.dumps(self.events))
        return reply.status, payload

    async def test_unix_bridge(self):
        with tempfile.TemporaryDirectory() as tmp:
            socket = f"{tmp}/AR-US-03.sock"
            site = web.UnixSite(self.client.server.runner, socket)
            await site.start()
            try:
                self.script.append(chat(content="ready"))
                async with ClientSession(
                    connector=UnixConnector(path=socket)
                ) as client:
                    reply = await client.post(
                        "http://qb-gateway:8080/v1/chat/completions",
                        json={
                            "model": MODEL,
                            "stream": True,
                            "messages": [{"role": "user", "content": "hello"}],
                        },
                    )
                    self.assertEqual(await reply.read(), chat(content="ready"))
            finally:
                await site.stop()

    async def test_three_protocols(self):
        for route, short, final in [
            (
                p.CHAT,
                chat("length", reasoning_content="filtered"),
                chat(content="ready"),
            ),
            (p.RESPONSES, responses(True), responses()),
            (p.MESSAGES, messages(True), messages()),
        ]:
            self.script.extend([short, 429, final])
            self.assertEqual(await self.post(route), (200, final))
            first, retry, last = self.calls[-3:]
            self.assertEqual(first[0], "/v1/" + route)
            self.assertEqual(retry[2], last[2])
            self.assertNotIn("filtered", json.dumps(last[2]))
            field = "input" if route == p.RESPONSES else "messages"
            self.assertEqual(len(last[2][field]), 2)
            self.assertNotIn("max_completion_tokens", last[2])
            self.assertEqual(
                last[2]["max_output_tokens" if route == p.RESPONSES else "max_tokens"],
                81920,
            )
            if route == p.MESSAGES:
                self.assertEqual(last[1]["x-api-key"], KEY)
                self.assertNotIn("Authorization", last[1])
            else:
                self.assertEqual(last[1]["Authorization"], "Bearer " + KEY)
            self.assertEqual(self.events[-1]["attempts"], 2)
        self.assertEqual(self.gateway.spent, 600)
        self.assertEqual(self.gateway.rounds, 6)
        self.assertEqual(self.gateway.requests, 9)

    async def test_incomplete_stream(self):
        self.script.append(chat()[:-14])
        self.assertEqual((await self.post())[0], 400)
        self.assertTrue(self.gateway.blocked)

    async def test_model_mismatch(self):
        self.script.append(chat().replace(MODEL.encode(), b"unexpected"))
        self.assertEqual((await self.post())[0], 400)
        self.assertTrue(self.gateway.blocked)

    async def test_trial_http_cap_includes_429_and_continuations(self):
        self.gateway.max_requests = 3
        self.script.extend([chat("length"), 429, chat(content="done"), chat()])
        self.assertEqual((await self.post())[0], 200)
        self.assertEqual((await self.post())[0], 400)
        self.assertEqual((await self.post())[0], 403)
        self.assertEqual(len(self.calls), 3)
        self.assertEqual(
            self.events[-1], {"event": "stopped", "reason": "request_limit"}
        )
        self.assertEqual(
            [e["request"] for e in self.events if e["event"] == "request"], [1, 2, 3]
        )

    async def test_chat_only_profile(self):
        gw = Gateway(
            self.gateway.base,
            KEY,
            MODEL,
            max_requests=1,
            chat_only=True,
            record=self.events.append,
        )
        async with TestClient(TestServer(gw.app())) as client:
            for route in (p.MESSAGES, p.RESPONSES):
                reply = await client.post("/v1/" + route, json={})
                self.assertEqual(reply.status, 404)
            self.script.extend([429, chat()])
            reply = await client.post(
                "/v1/" + p.CHAT,
                json={"model": MODEL, "messages": [{"role": "user", "content": "go"}]},
            )
            self.assertEqual(reply.status, 400)
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(
                self.events[-2], {"event": "rejected", "status": 429, "attempt": 1}
            )
            self.assertEqual(self.events[-1]["reason"], "request_limit")
        for invalid in (0, -1, True, 1.1):
            with self.assertRaises(ValueError):
                Gateway(self.gateway.base, KEY, MODEL, max_requests=invalid)

    async def test_429_limit(self):
        self.script.extend([429] * 8 + [chat()])
        self.assertEqual((await self.post())[0], 429)
        self.assertEqual(len(self.calls), 8)
        self.assertEqual(self.gateway.sleep.await_count, 7)
        self.assertEqual((await self.post())[0], 200)
        self.assertEqual(self.events[-1]["round"], 1)

    async def test_long_retry_after(self):
        def limited(seconds):
            return web.Response(status=429, headers={"Retry-After": str(seconds)})

        self.script.extend(
            [limited(300), limited(120), limited(120), chat(), limited(90)]
        )
        self.assertEqual((await self.post())[0], 429)
        self.gateway.sleep.assert_not_awaited()
        self.assertEqual((await self.post())[0], 429)
        self.assertEqual(self.events[-1]["reason"], "backoff_limit")
        self.gateway.sleep.assert_awaited_once_with(120)
        self.assertEqual((await self.post())[0], 200)
        self.gateway.deadline = time.monotonic() + 60
        self.assertEqual((await self.post())[0], 400)
        self.assertEqual(self.events[-1]["reason"], "deadline")
        self.assertEqual((await self.post())[0], 403)
        self.gateway.sleep.assert_awaited_once()

    async def test_disconnect_during_backoff_allows_next_request(self):
        waiting = asyncio.Event()

        async def backoff(seconds):
            waiting.set()
            await asyncio.Event().wait()

        self.gateway.sleep = backoff
        self.script.extend([429, chat()])
        active = asyncio.create_task(self.post())
        await asyncio.wait_for(waiting.wait(), 3)
        active.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await active
        self.assertEqual((await asyncio.wait_for(self.post(), 3))[0], 200)
        self.assertEqual(self.events[2], {"event": "retry_cancelled"})
        self.assertEqual(self.events[-1]["attempts"], 1)

    async def test_upstream_context_limit_allows_compaction(self):
        def rejected(code):
            return web.json_response(
                {"error": {"code": code, "message": KEY}}, status=400
            )

        self.script.extend(
            [429, rejected("context_length_exceeded"), chat(), rejected("other")]
        )
        status, payload = await self.post()
        self.assertEqual(status, 400)
        self.assertEqual(
            json.loads(payload)["error"]["code"], "context_length_exceeded"
        )
        self.assertEqual(self.events[-1], {"event": "context_limit", "attempt": 2})
        self.assertEqual((await self.post())[0], 200)
        self.assertEqual((await self.post())[0], 400)
        self.assertTrue(self.gateway.blocked)

    def assert_failure(self, reason, status, media, **fields):
        body = self.calls[-1][2].copy()
        tokens = body.pop("max_output_tokens" if "input" in body else "max_tokens")
        self.assertEqual(
            self.events[-1],
            {
                "event": "stopped",
                "reason": reason,
                "http_status": status,
                "content_type": media,
                "input_estimate": p.estimate(body),
                "max_tokens": tokens,
                **fields,
            },
        )
        self.assertNotIn("private-detail", json.dumps(self.events))
        self.assertTrue(self.gateway.blocked)

    async def test_json_rejection_after_continuation(self):
        self.gateway.budget = 10000
        error = {
            "code": "unsupported_parameter",
            "type": "invalid_request_error",
            "message": f"private-detail {KEY} fixture-input",
        }
        self.script.extend(
            [responses(True), web.json_response({"error": error}, status=400)]
        )
        status, payload = await self.post(p.RESPONSES)
        self.assertEqual(status, 400)
        self.assertEqual(
            json.loads(payload), {"error": {"message": "upstream_rejected"}}
        )
        self.assert_failure(
            "upstream_rejected",
            400,
            "application/json",
            error_code=error["code"],
            error_type=error["type"],
        )

    async def test_json_bad_gateway(self):
        error = {"code": "E.502", "type": "proxy-error", "message": "private-detail"}
        self.script.append(web.json_response({"error": error}, status=502))
        await self.post()
        self.assert_failure(
            "upstream_rejected",
            502,
            "application/json",
            error_code="E.502",
            error_type="proxy-error",
        )

    async def test_html_rejection(self):
        self.script.append(
            web.Response(
                status=502,
                body=b"private-detail",
                headers={"Content-Type": "Text/HTML; charset=utf-8", "X-Trace": KEY},
            )
        )
        await self.post()
        self.assert_failure("upstream_rejected", 502, "text/html")

    async def test_rejection_drops_echoed_identifiers(self):
        self.script.append(
            web.json_response(
                {"error": {"code": KEY, "type": "fixture-input"}},
                status=400,
            )
        )
        await self.post()
        self.assert_failure("upstream_rejected", 400, "application/json")

    async def test_rejection_drops_invalid_identifiers(self):
        self.script.append(
            web.json_response(
                {"error": {"code": "a" * 65, "type": "private-detail / 错误"}},
                status=400,
            )
        )
        await self.post()
        self.assert_failure("upstream_rejected", 400, "application/json")

    async def test_service_error_diagnostics(self):
        self.script.append({"error": {"code": "busy", "message": "private-detail"}})
        await self.post(stream=False)
        self.assert_failure(
            "model_service_error", 200, "application/json", error_code="busy"
        )

    async def test_disconnect_does_not_reuse_response_fields(self):
        async def disconnect(req):
            req.transport.close()
            return web.Response()

        self.script.extend([chat("length"), 429, disconnect])
        await self.post()
        body = self.calls[-1][2].copy()
        tokens = body.pop("max_tokens")
        self.assertEqual(
            self.events[-1],
            {
                "event": "stopped",
                "reason": "model_service_error",
                "input_estimate": p.estimate(body),
                "max_tokens": tokens,
            },
        )

    async def test_no_retry_on_other_status(self):
        self.script.extend([500, chat()])
        self.assertEqual((await self.post())[0], 400)
        self.assertEqual(len(self.calls), 1)

    async def test_limit(self):
        self.script.extend([chat("length")] * 6)
        await self.post()
        self.assertEqual(self.gateway.spent, 500)
        self.assertIsNone(self.gateway.max_requests)
        self.assertEqual(self.events[-2]["continuation"], p.CONTINUATIONS)
        self.assertEqual((await self.post())[0], 403)
        self.assertEqual(
            self.events[-1], {"event": "stopped", "reason": "continuation_limit"}
        )

    async def test_disabled(self):
        self.gateway.continuations = 0
        self.script.extend([chat("length"), chat()])
        await self.post()
        self.assertEqual(len(self.calls), 1)

    async def test_budget_and_serialization(self):
        self.gateway.budget = 4340
        self.script.extend([chat()] * 2)
        replies = await asyncio.gather(self.post(), self.post())
        self.assertEqual(sorted(r[0] for r in replies), [200, 400])
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.gateway.spent, 100)
        self.assertEqual(
            self.events[-1],
            {
                "event": "stopped",
                "reason": "token_budget_or_context",
                "stop_reason": "token_budget",
            },
        )

    async def test_shutdown_blocks_queued_post_and_cancels_retry(self):
        waiting = asyncio.Event()

        async def backoff(seconds):
            waiting.set()
            await asyncio.Event().wait()

        self.gateway.sleep = backoff
        self.script.extend([429, chat()])
        active = asyncio.create_task(self.post())
        await asyncio.wait_for(waiting.wait(), 3)
        queued = asyncio.create_task(self.post())
        await self.client.server.app.shutdown()
        with self.assertRaises(ClientConnectionError):
            await active
        self.assertEqual((await queued)[0], 403)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual([e["event"] for e in self.events], ["request", "retry"])

    async def test_context_limit_allows_compaction(self):
        for budget in (None, 50000):
            self.gateway.budget = budget
            calls = len(self.calls)
            status, payload = await self.post(
                messages=[{"role": "user", "content": "a" * p.CONTEXT}]
            )
            self.assertEqual(status, 400)
            error = json.loads(payload)["error"]
            self.assertEqual(error["message"], "maximum context length exceeded")
            self.assertEqual(error["code"], "context_length_exceeded")
            self.assertEqual(len(self.calls), calls)
            self.assertEqual(self.events[-1]["event"], "context_limit")
            self.script.append(chat())
            self.assertEqual((await self.post())[0], 200)

    async def test_zero_budget(self):
        self.gateway.budget = 4096
        self.assertEqual((await self.post())[0], 400)
        self.assertFalse(self.calls)

    async def test_deadline(self):
        self.gateway.deadline = time.monotonic() - 1
        self.assertEqual((await self.post())[0], 403)
        self.assertEqual((await self.post())[0], 403)
        self.assertFalse(self.calls)
        self.assertEqual(self.events, [{"event": "stopped", "reason": "deadline"}])

    async def test_inflight_deadline_has_no_usage(self):
        async def timeout(req):
            await asyncio.sleep(1)
            return chat()

        self.script.append(timeout)
        self.gateway.deadline = time.monotonic() + 0.25
        self.assertEqual((await self.post())[0], 400)
        self.assertEqual(
            self.events,
            [
                {"event": "request", "request": 1, "route": p.CHAT},
                {"event": "stopped", "reason": "deadline"},
            ],
        )

    async def test_keepalive(self):
        async def slow(req):
            reply = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            await reply.prepare(req)
            await asyncio.sleep(0.04)
            await reply.write_eof(chat(content="done"))
            return reply

        self.gateway.heartbeat = 0.005
        self.script.append(slow)
        _, payload = await self.post()
        self.assertTrue(payload.startswith(b": waiting\n\n"))
        self.assertTrue(payload.endswith(chat(content="done")))

    async def test_json(self):
        self.script.append(
            {
                "model": MODEL,
                "choices": [
                    {"message": {"content": "answer"}, "finish_reason": "stop"}
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 15},
            }
        )
        self.assertEqual((await self.post(stream=False))[0], 200)
        self.assertEqual(self.gateway.spent, 25)

    async def test_invalid_requests(self):
        for args in (
            {"model": "other"},
            {"store": True},
            {"messages": []},
            {"n": 2},
            {"tools": [{"type": "web_search"}]},
        ):
            self.assertEqual((await self.post(**args))[0], 400)
        self.assertFalse(self.calls)

    async def test_unsafe_response(self):
        self.script.append(chat(content=KEY))
        self.assertEqual((await self.post())[0], 400)
        self.assertTrue(self.gateway.blocked)

    async def test_unknown_usage(self):
        self.script.append(sse({"model": MODEL, "finish_reason": "stop"}, None))
        self.assertEqual((await self.post())[0], 400)
        self.assertTrue(self.gateway.blocked)
