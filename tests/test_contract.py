"""Streamable HTTP MCP wire contract tests (2025-03-26, 2025-06-18, 2025-11-25)."""

from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

import httpx
import jsonschema
import pytest

from oshinote.app import create_app
from oshinote.ingest import FX_URL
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

            demo = await client.get("/")
            assert demo.status_code == 200
            assert 'data-nav="digest"' in demo.text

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
    def outbound(request: httpx.Request) -> httpx.Response:
        if str(request.url) == FX_URL:
            return httpx.Response(200, json={"base": "JPY", "date": "2026-12-15", "rates": {"KRW": 9.3}})
        return httpx.Response(503)

    upstream = httpx.AsyncClient(transport=httpx.MockTransport(outbound))
    app = create_app(
        db_path=str(tmp_path / f"oshi_{protocol_version}.sqlite3"),
        public_base_url="https://oshi.test",
        mcp_service_key="secret-mcp-key-123",
        http_client=upstream,
        clock=lambda: int(datetime.fromisoformat("2026-12-15T12:00:00+09:00").timestamp()),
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

            assert [t["name"] for t in tools] == [
                "resolve_artist", "get_artist_brief", "get_oshi_digest", "get_event_details",
                "mark_items_seen", "export_calendar_ics", "convert_jpy_krw",
                "plan_trip_route", "parse_jp_notice", "reconcile_notices", "plan_ticket_day",
            ]
            schemas = {tool["name"]: tool for tool in tools}

            async def call(name, arguments):
                schema = schemas[name]
                jsonschema.validate(arguments, schema["inputSchema"])
                response = await client.post(
                    "/mcp", headers=headers_after, json={
                        "jsonrpc": "2.0", "id": name, "method": "tools/call",
                        "params": {"name": name, "arguments": arguments},
                    },
                )
                assert response.status_code == 200
                result = _parse_mcp_response(response)["result"]
                assert result["isError"] is False
                payload = json.loads(result["content"][0]["text"])
                assert result["structuredContent"] == payload
                jsonschema.validate(payload, schema["outputSchema"])
                assert payload["ok"] is True
                return payload["data"]

            resolved = await call("resolve_artist", {"query": "히게단"})
            assert resolved["resolution"] == "matched"
            assert resolved["artist"]["artist_id"] == "higedan"
            assert resolved["artist"]["qid"] == "Q48748934"

            brief = await call("get_artist_brief", {"artist_id": "higedan"})
            session_ref = brief["session_ref"]
            digest = await call("get_oshi_digest", {
                "session_ref": session_ref, "kind": "concert", "only_calendar_ready": True,
            })
            assert digest["session_ref"] == session_ref
            assert len(digest["artists"]) == 3
            assert digest["entries"] and all(e["card"]["kind"] == "concert" for e in digest["entries"])

            item_id = "vaundy_chiba_20271204"
            details = await call("get_event_details", {"item_id": item_id, "session_ref": session_ref})
            assert details["jp_kr_pairs"]
            assert details["pricing"][0]["amount_jpy"] == 9900
            assert details["pricing"][0]["estimated_krw"] == 92070
            assert details["participation_signal"]["emoji"] == "🔴"
            assert details["d_day"] == "D-354"
            item_revision = {"item_id": item_id, "revision": details["card"]["revision"]}
            seen = await call("mark_items_seen", {"session_ref": session_ref, "items": [item_revision]})
            assert seen["accepted"] == [item_revision]

            exported = await call("export_calendar_ics", {**item_revision, "target": "event_start"})
            assert exported["google_calendar_url"].startswith("https://calendar.google.com/")
            assert exported["ics_url"] == exported["url"]

            converted = await call("convert_jpy_krw", {"amount_jpy": 100})
            assert converted["estimated_krw"] == 930
            assert converted["fx_status"] == "cached"

            route = await call("plan_trip_route", {"hub_preset": "chiba_lala"})
            assert route["d_day"] == details["d_day"]
            assert route["venue_map_url"].startswith("https://www.google.com/maps/search/")
            assert route["budget"]["total_krw"] == 92070

            notice = await call("parse_jp_notice", {"text": "開場 17:00 / 開演 18:00 / 税込9,900円"})
            assert notice["dates_and_times"]["starts"] == ["18:00"]
            assert notice["prices"][0]["estimated_krw"] == 92070

            reconciled = await call("reconcile_notices", {
                "artist_id": "vaundy",
                "notices": [{"source_label": "X 정정 트윗", "text": "【訂正】2027/12/04 開場 17:00 / 開演 18:30"}],
            })
            assert reconciled["verdicts"][0]["verdict"] == "corrected_newer_than_db"
            assert reconciled["verdicts"][0]["calendar_hold"] is True

            ticket_day = await call("plan_ticket_day", {
                "venue_name": "東京ドーム",
                "city": "Tokyo",
                "event_date": "2027-05-10",
                "doors_time": "16:00",
                "start_time": "18:00",
                "seat_kind": "assigned",
                "id_check": True,
            })
            assert ticket_day["venue_coverage"] == "generic"
            assert ticket_day["map_verification"] == "search_only_unverified"
            assert ticket_day["locker_station_map_url"].startswith("https://www.google.com/maps/search/")
    finally:
        await cm.__aexit__(None, None, None)
        await upstream.aclose()


@pytest.mark.asyncio
async def test_mcp_auth_and_invalid_params(tmp_path: Path, caplog):
    caplog.set_level(logging.DEBUG)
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

            private_ref = "private-session-value-that-must-not-be-echoed"
            invalid = await client.post(
                "/mcp", headers=auth_headers, json={
                    "jsonrpc": "2.0", "id": 5, "method": "tools/call",
                    "params": {"name": "get_oshi_digest", "arguments": {"session_ref": private_ref}},
                },
            )
            assert _parse_mcp_response(invalid)["result"]["isError"] is True
            assert private_ref not in invalid.text
            assert private_ref not in caplog.text and "top-secret-key" not in caplog.text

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


@pytest.mark.asyncio
async def test_demo_disabled_in_production(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("ENABLE_DEMO_UI", "false")
    app = create_app(db_path=str(tmp_path / "production.sqlite3"))
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://oshi.test",
    ) as client:
        for path in ("/", "/demo/meta", "/demo/digest", "/demo/call/resolve_artist", "/static/"):
            assert (await client.request("POST" if "/digest" in path or "/call/" in path else "GET", path)).status_code == 404
        assert (await client.get("/healthz")).status_code == 200


@pytest.mark.asyncio
async def test_mcp_optional_null_normalization_and_digest_size_cap(tmp_path: Path):
    def outbound(request: httpx.Request) -> httpx.Response:
        if str(request.url) == FX_URL:
            return httpx.Response(200, json={"base": "JPY", "date": "2026-12-15", "rates": {"KRW": 9.3}})
        return httpx.Response(503)

    upstream = httpx.AsyncClient(transport=httpx.MockTransport(outbound))
    app = create_app(
        db_path=str(tmp_path / "oshi_norm.sqlite3"),
        public_base_url="https://oshi.test",
        http_client=upstream,
        clock=lambda: int(datetime.fromisoformat("2026-12-15T12:00:00+09:00").timestamp()),
    )
    cm = await _run_lifespan(app)
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://oshi.test"
        ) as client:
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json, text/event-stream",
            }
            # 1. Null/blank optional session_ref succeeds cleanly
            brief_resp = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 10, "method": "tools/call",
                "params": {"name": "get_artist_brief", "arguments": {"artist_id": "vaundy", "session_ref": None}},
            })
            brief_res = _parse_mcp_response(brief_resp)["result"]
            assert brief_res["isError"] is False

            # 2. event_start with window_id=None succeeds, while real window_id is still rejected
            cal_ok_resp = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 11, "method": "tools/call",
                "params": {
                    "name": "export_calendar_ics",
                    "arguments": {
                        "item_id": "vaundy_chiba_20271204", "revision": 1,
                        "target": "event_start", "window_id": None,
                    },
                },
            })
            cal_ok = _parse_mcp_response(cal_ok_resp)["result"]
            assert cal_ok["isError"] is False
            assert cal_ok["structuredContent"]["data"]["google_calendar_url"].startswith("https://calendar.google.com/")

            cal_bad_resp = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 12, "method": "tools/call",
                "params": {
                    "name": "export_calendar_ics",
                    "arguments": {
                        "item_id": "vaundy_chiba_20271204", "revision": 1,
                        "target": "event_start", "window_id": "win_vaundy_chiba_pia_2026",
                    },
                },
            })
            assert _parse_mcp_response(cal_bad_resp)["result"]["isError"] is True

            # 3. window_close with window_id=None is STILL rejected (required field preserved)
            win_bad_resp = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 13, "method": "tools/call",
                "params": {
                    "name": "export_calendar_ics",
                    "arguments": {
                        "item_id": "vaundy_chiba_20271204", "revision": 1,
                        "target": "window_close", "window_id": None,
                    },
                },
            })
            assert _parse_mcp_response(win_bad_resp)["result"]["isError"] is True

            # 4. get_oshi_digest with limit_per_artist=5 stays under 26.5KB wire budget & keeps all 3 artists
            dig_resp = await client.post("/mcp", headers=headers, json={
                "jsonrpc": "2.0", "id": 14, "method": "tools/call",
                "params": {"name": "get_oshi_digest", "arguments": {"session_ref": "", "limit_per_artist": 5}},
            })
            dig_res = _parse_mcp_response(dig_resp)["result"]
            assert dig_res["isError"] is False
            wire_len = len(dig_res["content"][0]["text"].encode("utf-8")) * 2
            assert wire_len <= 26500
            returned_artists = {e["card"]["artist_id"] for e in dig_res["structuredContent"]["data"]["entries"]}
            assert returned_artists == {"vaundy", "back_number", "higedan"}
    finally:
        await cm.__aexit__(None, None, None)
        await upstream.aclose()
