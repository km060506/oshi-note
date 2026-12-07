"""Starlette ASGI app serving Streamable HTTP /mcp, /calendar/{token}.ics, /healthz, /readyz."""

from __future__ import annotations

import contextlib
import hmac
import json
import os
from collections.abc import AsyncIterator, Callable
from typing import Any
from urllib.parse import urlparse

import httpx
import jsonschema
import mcp.types as types
from mcp.server.lowlevel import Server
from mcp.server.streamable_http_manager import StreamableHTTPSessionManager
from mcp.server.transport_security import TransportSecuritySettings
from mcp.shared.exceptions import McpError
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.types import Receive, Scope, Send

from oshinote.calendar import render_calendar_for_token
from oshinote.demo_ui import DEMO_HTML
from oshinote.editorial import (
    STATIC_DIR,
    classify_action_tier,
    get_item_enrichment,
    get_roster_metadata,
)
from oshinote.ingest import Ingestor
from oshinote.store import Store
from oshinote.tools import TOOL_MAP, TOOLS, OshiService


def _build_mcp_server(service: OshiService) -> Server:
    server = Server("Oshi Note")

    @server.list_tools()
    async def handle_list_tools() -> list[types.Tool]:
        return [
            types.Tool(
                name=t["name"],
                description=t["description"],
                inputSchema=t["inputSchema"],
                outputSchema=t["outputSchema"],
            )
            for t in TOOLS
        ]

    @server.call_tool(validate_input=False)
    async def handle_call_tool(name: str, arguments: dict[str, Any] | None) -> types.CallToolResult:
        tool_def = TOOL_MAP.get(name)
        if tool_def is None:
            raise McpError(
                types.ErrorData(
                    code=types.INVALID_PARAMS,
                    message=f"Unknown tool: {name}",
                )
            )
        args = arguments or {}
        try:
            jsonschema.validate(instance=args, schema=tool_def["inputSchema"])
        except jsonschema.ValidationError as exc:
            raise McpError(
                types.ErrorData(
                    code=types.INVALID_PARAMS,
                    message=f"Invalid arguments for {name}: {exc.message}",
                )
            ) from exc

        result = await service.call(name, args)
        text = json.dumps(result, ensure_ascii=False, separators=(",", ":"))
        return types.CallToolResult(
            content=[types.TextContent(type="text", text=text)],
            structuredContent=result,
            isError=not bool(result.get("ok")),
        )

    return server


def _extract_auth_token(headers: list[tuple[bytes, bytes]]) -> str | None:
    for k, v in headers:
        kl = k.lower()
        if kl == b"x-api-key":
            return v.decode("utf-8", errors="ignore").strip()
        if kl == b"authorization":
            val = v.decode("utf-8", errors="ignore").strip()
            if val.lower().startswith("bearer "):
                return val[7:].strip()
    return None


class _MCPAuthASGIGate:
    """ASGI wrapper protecting /mcp with constant-time fixed key check when MCP_SERVICE_KEY is set."""

    def __init__(
        self,
        session_manager: StreamableHTTPSessionManager,
        service_key: str | None,
    ):
        self.session_manager = session_manager
        self.service_key = (service_key or "").strip() or None

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and self.service_key:
            provided = _extract_auth_token(scope.get("headers", []))
            if not provided or not hmac.compare_digest(provided, self.service_key):
                resp = JSONResponse(
                    {"error": "unauthorized", "message": "유효한 MCP 인증 헤더가 필요합니다."},
                    status_code=401,
                )
                await resp(scope, receive, send)
                return
        await self.session_manager.handle_request(scope, receive, send)


def create_app(
    *,
    db_path: str | None = None,
    public_base_url: str | None = None,
    scope_secret: str | None = None,
    mcp_service_key: str | None = None,
    feed_ttl_seconds: int | None = None,
    http_client: httpx.AsyncClient | None = None,
    clock: Callable[[], int] | None = None,
    stateless_http: bool = True,
    json_response: bool = False,
    enable_dns_rebinding_protection: bool | None = None,
) -> Starlette:
    resolved_db = db_path or os.environ.get("DB_PATH", "data/oshi.sqlite3")
    hf_host = os.environ.get("SPACE_HOST", "").strip()
    default_base = f"https://{hf_host}" if hf_host else "https://oshinote.local"
    resolved_base = (
        public_base_url
        or os.environ.get("PUBLIC_BASE_URL", "").strip()
        or default_base
    ).rstrip("/")
    resolved_secret = scope_secret or os.environ.get("SCOPE_SECRET", "oshinote-dev-scope-secret")
    resolved_key = (
        mcp_service_key if mcp_service_key is not None else os.environ.get("MCP_SERVICE_KEY", "")
    )
    resolved_ttl = (
        feed_ttl_seconds
        if feed_ttl_seconds is not None
        else int(os.environ.get("FEED_TTL_SECONDS", "900"))
    )

    store = Store(resolved_db, scope_secret=resolved_secret)
    ingestor = Ingestor(
        store,
        http_client=http_client,
        feed_ttl_seconds=resolved_ttl,
        youtube_api_key=os.environ.get("YOUTUBE_API_KEY"),
        kopis_api_key=os.environ.get("KOPIS_API_KEY"),
    )
    service = OshiService(
        store,
        ingestor,
        public_base_url=resolved_base,
        clock=clock,
    )
    mcp_server = _build_mcp_server(service)

    # Configure Host/Origin transport security cleanly for local + proxy deployments
    allowed_hosts_env = [
        h.strip() for h in os.environ.get("ALLOWED_HOSTS", "").split(",") if h.strip()
    ]
    parsed_base = urlparse(resolved_base)
    if parsed_base.netloc and parsed_base.netloc not in allowed_hosts_env:
        allowed_hosts_env.append(parsed_base.netloc)
    if enable_dns_rebinding_protection is None:
        dns_protect = bool(os.environ.get("ALLOWED_HOSTS", "").strip())
    else:
        dns_protect = enable_dns_rebinding_protection

    security_settings = TransportSecuritySettings(
        enable_dns_rebinding_protection=dns_protect,
        allowed_hosts=allowed_hosts_env if dns_protect else [],
        allowed_origins=[],
    )

    session_manager = StreamableHTTPSessionManager(
        app=mcp_server,
        event_store=None,
        json_response=json_response,
        stateless=stateless_http,
        security_settings=security_settings,
    )
    mcp_asgi = _MCPAuthASGIGate(session_manager, resolved_key)

    async def demo_index(_request: Request) -> HTMLResponse:
        return HTMLResponse(DEMO_HTML)

    async def demo_meta(_request: Request) -> JSONResponse:
        return JSONResponse({"roster": get_roster_metadata()})

    async def demo_digest(request: Request) -> JSONResponse:
        """Feature 2: 3-artist combined magazine digest ('My Oshi Issue')."""
        try:
            body = await request.json()
            if not isinstance(body, dict):
                body = {}
        except Exception:
            body = {}
        period = body.get("period", "upcoming")
        if period not in ("week", "upcoming", "recent"):
            period = "upcoming"
        flt = body.get("filter", "unseen")
        if flt not in ("unseen", "all"):
            flt = "unseen"
        session_ref = body.get("session_ref")

        as_of = service.now()
        combined_entries: list[dict[str, Any]] = []
        warnings: list[str] = []
        seen_excluded_total = 0
        artist_summaries: list[dict[str, Any]] = []

        for aid in ("vaundy", "back_number", "higedan"):
            call_args: dict[str, Any] = {
                "artist_id": aid,
                "period": period,
                "filter": flt,
                "limit": 10,
            }
            if session_ref:
                call_args["session_ref"] = session_ref
            res = await service.call("get_artist_brief", call_args)
            if not res.get("ok"):
                warnings.append(f"{aid}: {res['error']['message']}")
                continue
            d = res["data"]
            if not session_ref and d.get("session_ref"):
                session_ref = d["session_ref"]
            seen_excluded_total += int(d.get("seen_excluded", 0))
            warnings.extend(res.get("warnings", []))
            artist_summaries.append(
                {
                    "artist_id": aid,
                    "official_name": d["artist"]["official_name"],
                    "count": len(d["entries"]),
                    "source_status": res["source_status"],
                }
            )
            for entry in d["entries"]:
                enriched = dict(entry)
                enriched["artist_official_name"] = d["artist"]["official_name"]
                enriched["action_tier"] = classify_action_tier(entry, as_of)
                enriched["editorial"] = get_item_enrichment(entry["card"]["item_id"], entry["card"])
                combined_entries.append(enriched)

        tier_rank = {"urgent": 0, "active": 1, "upcoming": 2, "media": 3, "closed": 4}
        combined_entries.sort(
            key=lambda e: (tier_rank.get(e["action_tier"], 9), e["card"]["item_id"])
        )
        return JSONResponse(
            {
                "ok": True,
                "session_ref": session_ref,
                "period": period,
                "filter": flt,
                "seen_excluded": seen_excluded_total,
                "artists": artist_summaries,
                "warnings": list(dict.fromkeys(warnings))[:12],
                "entries": combined_entries,
            }
        )

    async def demo_call(request: Request) -> JSONResponse:
        tool_name = request.path_params.get("tool_name", "")
        tool_def = TOOL_MAP.get(tool_name)
        if tool_def is None:
            return JSONResponse({"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": f"Unknown tool: {tool_name}"}}, status_code=404)
        try:
            args = await request.json()
            if not isinstance(args, dict):
                raise ValueError("JSON object required")
            jsonschema.validate(instance=args, schema=tool_def["inputSchema"])
        except Exception as exc:
            return JSONResponse({"ok": False, "error": {"code": "INVALID_ARGUMENT", "message": str(exc)}}, status_code=400)
        result = await service.call(tool_name, args)
        # Attach non-invasive UI editorial enrichment for demo console (MCP /mcp stays 100% strict v1 schema)
        if result.get("ok") and result.get("data"):
            as_of = service.now()
            if tool_name == "get_artist_brief":
                enrich_map = {}
                tier_map = {}
                for e in result["data"].get("entries", []):
                    iid = e["card"]["item_id"]
                    enrich_map[iid] = get_item_enrichment(iid, e["card"])
                    tier_map[iid] = classify_action_tier(e, as_of)
                result = {**result, "_editorial": {"items": enrich_map, "tiers": tier_map}}
            elif tool_name == "get_event_details":
                card = result["data"]["card"]
                result = {**result, "_editorial": get_item_enrichment(card["item_id"], card)}
        return JSONResponse(result)

    async def healthz(_request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "service": "oshinote"})

    async def readyz(_request: Request) -> JSONResponse:
        try:
            info = store.check_ready()
            return JSONResponse({"status": "ready", **info})
        except Exception as exc:
            return JSONResponse(
                {"status": "not_ready", "error": str(exc)},
                status_code=503,
            )

    async def calendar_download(request: Request) -> Response:
        raw_token = request.path_params.get("token", "")
        if not raw_token or len(raw_token) > 128:
            return PlainTextResponse("Not Found", status_code=404)
        status, ics_bytes, err_msg = render_calendar_for_token(
            store=store,
            raw_token=raw_token,
            as_of=service.now(),
        )
        if status != 200 or ics_bytes is None:
            return PlainTextResponse(err_msg or "Unavailable", status_code=status)
        headers = {
            "Content-Type": "text/calendar; charset=utf-8",
            "Content-Disposition": 'attachment; filename="oshi-event.ics"',
            "Cache-Control": "private, no-store",
        }
        if request.method == "HEAD":
            return Response(content=b"", status_code=200, headers=headers)
        return Response(content=ics_bytes, status_code=200, headers=headers)

    @contextlib.asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        async with session_manager.run():
            try:
                yield
            finally:
                await ingestor.aclose()
                store.close()

    enable_demo = os.environ.get("ENABLE_DEMO_UI", "true").lower() not in ("0", "false", "no")
    routes = [
        Route("/healthz", healthz, methods=["GET"]),
        Route("/readyz", readyz, methods=["GET"]),
        Route("/calendar/{token:str}.ics", calendar_download, methods=["GET", "HEAD"]),
        Route("/mcp", mcp_asgi, methods=["GET", "POST", "DELETE"]),
        Route("/mcp/", mcp_asgi, methods=["GET", "POST", "DELETE"]),
    ]
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    if enable_demo:
        routes.insert(0, Route("/", demo_index, methods=["GET"]))
        routes.insert(1, Route("/demo/meta", demo_meta, methods=["GET"]))
        routes.insert(2, Route("/demo/digest", demo_digest, methods=["POST"]))
        routes.insert(3, Route("/demo/call/{tool_name:str}", demo_call, methods=["POST"]))
        routes.insert(4, Mount("/static", app=StaticFiles(directory=str(STATIC_DIR)), name="static"))
    starlette_app = Starlette(routes=routes, lifespan=lifespan)
    starlette_app.state.store = store
    starlette_app.state.ingestor = ingestor
    starlette_app.state.service = service
    return starlette_app


app = create_app()
