"""Streamable HTTP MCP wire contract tests (2025-03-26, 2025-06-18, 2025-11-25)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from oshinote.app import create_app
from oshinote.tools import TOOL_NAMES


def _parse_mcp_response(resp: httpx.Response) -> dict:
    ctype = resp.headers.get("content-type", "")
    if "application/json" in ctype:
        return resp.json()
    # Parse SSE event: message / data: {...}
    for line in resp.text.splitlines():
        if line.startswith("data:"):
            payload = line[5:].strip()
            if payload:
                return json.loads(payload)
    raise AssertionError(f"Could not parse MCP response ({ctype}): {resp.text!r}")


async def _run_lifespan(app):
    cm = app.router.lifespan_context(app)
    await cm.__aenter__()
    return cm


@pytest.mark.asyncio
async def test_healthz_and_readyz(tmp_path: Path):
    app = create_app(db_path=str(tmp_path / "oshi.sqlite3"), public_base_url="https://oshi.test")
    cm = await _run_lifespan(app)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://oshi.test"
        ) as client:
            h = await client.get("/healthz")
            assert h.status_code == 200
            assert h.json()["status"] == "ok"

            r = await client.get("/readyz")
            assert r.status_code == 200
            body = r.json()
            assert body["status"] == "ready"
            assert body["artists"] >= 3

            meta = await client.get("/demo/meta")
            assert meta.status_code == 200
            roster = meta.json()["roster"]
            assert [a["artist_id"] for a in roster] == ["vaundy", "back_number", "higedan"]
            for a in roster:
                img = await client.get(a["image_url"])
                assert img.status_code == 200
                assert len(img.content) > 10_000
    finally:
        await cm.__aexit__(None, None, None)


@pytest.mark.asyncio
@pytest.mark.parametrize("protocol_version", ["2025-03-26", "2025-06-18", "2025-11-25"])
async def test_streamable_http_protocol_versions(tmp_path: Path, protocol_version: str):
    app = create_app(
        db_path=str(tmp_path / f"oshi_{protocol_version}.sqlite3"),
        public_base_url="https://oshi.test",
        mcp_service_key="secret-mcp-key-123",
    )
    cm = await _run_lifespan(app)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://oshi.test"
        ) as client:
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
                "x-api-key": "secret-mcp-key-123",
            }

            # 1. initialize
            init_resp = await client.post(
                "/mcp",
                headers=headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": protocol_version,
                        "capabilities": {},
                        "clientInfo": {"name": "contract-test", "version": "1.0"},
                    },
                },
            )
            assert init_resp.status_code == 200, init_resp.text
            init_msg = _parse_mcp_response(init_resp)
            assert init_msg["result"]["protocolVersion"] == protocol_version

            # 2. notifications/initialized
            headers_after = {**headers, "MCP-Protocol-Version": protocol_version}
            notif_resp = await client.post(
                "/mcp",
                headers=headers_after,
                json={"jsonrpc": "2.0", "method": "notifications/initialized"},
            )
            assert notif_resp.status_code in (200, 202)

            # 3. tools/list
            list_resp = await client.post(
                "/mcp",
                headers=headers_after,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            assert list_resp.status_code == 200
            list_msg = _parse_mcp_response(list_resp)
            tools = list_msg["result"]["tools"]
            assert [t["name"] for t in tools] == TOOL_NAMES

            # 4. tools/call resolve_artist("히게단")
            call_resp = await client.post(
                "/mcp",
                headers=headers_after,
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {"name": "resolve_artist", "arguments": {"query": "히게단"}},
                },
            )
            assert call_resp.status_code == 200
            call_msg = _parse_mcp_response(call_resp)
            res = call_msg["result"]
            assert res["isError"] is False
            text_payload = json.loads(res["content"][0]["text"])
            assert text_payload["ok"] is True
            assert text_payload["data"]["resolution"] == "matched"
            assert text_payload["data"]["artist"]["artist_id"] == "higedan"
            assert text_payload["data"]["artist"]["qid"] == "Q48748934"
            assert res["structuredContent"] == text_payload
    finally:
        await cm.__aexit__(None, None, None)


@pytest.mark.asyncio
async def test_mcp_auth_and_invalid_params(tmp_path: Path):
    app = create_app(
        db_path=str(tmp_path / "oshi_auth.sqlite3"),
        public_base_url="https://oshi.test",
        mcp_service_key="top-secret-key",
    )
    cm = await _run_lifespan(app)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://oshi.test"
        ) as client:
            base_headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            }
            # Missing auth -> 401
            unauth = await client.post(
                "/mcp",
                headers=base_headers,
                json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            )
            assert unauth.status_code == 401

            # Bearer auth works
            auth_headers = {**base_headers, "Authorization": "Bearer top-secret-key"}
            ok = await client.post(
                "/mcp",
                headers=auth_headers,
                json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            )
            assert ok.status_code == 200

            # Invalid schema args (missing window_id for window_close) -> SDK validation error
            bad = await client.post(
                "/mcp",
                headers=auth_headers,
                json={
                    "jsonrpc": "2.0",
                    "id": 3,
                    "method": "tools/call",
                    "params": {
                        "name": "export_calendar_ics",
                        "arguments": {
                            "item_id": "vaundy_chiba_20271204",
                            "revision": 1,
                            "target": "window_close",
                        },
                    },
                },
            )
            assert bad.status_code == 200
            bad_msg = _parse_mcp_response(bad)
            assert bad_msg["result"]["isError"] is True
            assert "Invalid arguments" in bad_msg["result"]["content"][0]["text"]

            # Unknown JSON-RPC method -> protocol error (-32601)
            bad_method = await client.post(
                "/mcp",
                headers=auth_headers,
                json={"jsonrpc": "2.0", "id": 4, "method": "nonexistent/method", "params": {}},
            )
            assert bad_method.status_code == 200
            bad_method_msg = _parse_mcp_response(bad_method)
            assert "error" in bad_method_msg
    finally:
        await cm.__aexit__(None, None, None)
