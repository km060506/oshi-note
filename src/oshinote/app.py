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
from starlette.routing import Route
from starlette.types import Receive, Scope, Send

from oshinote.calendar import render_calendar_for_token
from oshinote.demo_ui import DEMO_HTML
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
    if enable_demo:
        routes.insert(0, Route("/", demo_index, methods=["GET"]))
        routes.insert(1, Route("/demo/call/{tool_name:str}", demo_call, methods=["POST"]))
    starlette_app = Starlette(routes=routes, lifespan=lifespan)
    starlette_app.state.store = store
    starlette_app.state.ingestor = ingestor
    starlette_app.state.service = service
    return starlette_app


app = create_app()
