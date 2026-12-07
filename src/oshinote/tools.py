"""MCP v1 tool schemas and OshiService implementation for Oshi Note (오시노트)."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

import jsonschema

from oshinote.calendar import issue_calendar_url
from oshinote.ingest import Ingestor
from oshinote.store import Store, StoreError, compute_facts_snapshot, normalize_text
from oshinote.timeline import (
    CalendarValidationError,
    classify_query_context,
    compute_diff,
    compute_event_status,
    compute_item_sort_key,
    compute_period_bounds,
    compute_window_status,
    item_in_range,
    make_stamp,
    strip_music_hints,
    utc_iso,
)

# ----------------------------------------------------------------------
# Exact MCP Tool Contract v1 (from docs/design/architecture-and-mcp-spec.md)
# ----------------------------------------------------------------------

def _obj(props: dict[str, Any], required: list[str] | None = None) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": list(props) if required is None else required,
        "additionalProperties": False,
    }


def _arr(item: dict[str, Any], max_count: int, min_count: int = 0) -> dict[str, Any]:
    return {"type": "array", "items": item, "minItems": min_count, "maxItems": max_count}


def _enum(*values: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(values)}


def _nullable(schema: dict[str, Any]) -> dict[str, Any]:
    return {"anyOf": [schema, {"type": "null"}]}


def _string(limit: int, minimum: int = 1) -> dict[str, Any]:
    return {"type": "string", "minLength": minimum, "maxLength": limit}


ID_SCHEMA = {"type": "string", "pattern": "^[A-Za-z0-9_-]{1,96}$"}
REF_SCHEMA = {"type": "string", "pattern": "^[A-Za-z0-9_-]{43}$"}
URL_SCHEMA = {"type": "string", "format": "uri", "pattern": "^https://", "maxLength": 2048}
TIME_SCHEMA = {"type": "string", "format": "date-time"}
DATE_SCHEMA = {"type": "string", "format": "date"}
REV_SCHEMA = {"type": "integer", "minimum": 1}
LIMIT_SCHEMA = {"type": "integer", "minimum": 1, "maximum": 10, "default": 5}
SOURCE_SCHEMA = _enum("seed", "live", "cached", "stale", "unavailable", "mixed", "not_queried")
FACT_SCHEMA = _enum("confirmed", "unverified", "conflict", "cancelled")
KIND_SCHEMA = _enum(
    "concert", "broadcast", "video", "campaign", "popup", "store_notice", "release", "notice"
)
ERROR_CODE_SCHEMA = _enum(
    "INVALID_ARGUMENT",
    "NOT_FOUND",
    "SESSION_INVALID",
    "STATE_UNAVAILABLE",
    "NOT_PRESENTED",
    "REVISION_CHANGED",
    "TARGET_CLOSED",
    "TARGET_REACHED",
    "TARGET_UNCONFIRMED",
    "TARGET_CANCELLED",
    "SOURCE_UNAVAILABLE",
    "BUSY",
)
META_SCHEMA = {
    "checked_at": TIME_SCHEMA,
    "source_status": SOURCE_SCHEMA,
    "source_urls": _arr(URL_SCHEMA, 24),
    "warnings": _arr(_string(250), 12),
}
ERRDATA_SCHEMA = _obj(
    {"code": ERROR_CODE_SCHEMA, "message": _string(300), "retryable": {"type": "boolean"}}
)


def _result_schema(payload: dict[str, Any]) -> dict[str, Any]:
    fields = {
        "ok": {"type": "boolean"},
        **META_SCHEMA,
        "data": _nullable(payload),
        "error": _nullable(ERRDATA_SCHEMA),
    }
    schema = _obj(fields)
    schema["oneOf"] = [
        {"properties": {"ok": {"const": True}, "data": {"type": "object"}, "error": {"type": "null"}}},
        {"properties": {"ok": {"const": False}, "data": {"type": "null"}, "error": {"type": "object"}}},
    ]
    return schema


ART_SCHEMA = _obj(
    {
        "artist_id": ID_SCHEMA,
        "official_name": _string(150),
        "coverage": _enum("deep", "generic"),
        "label_ko": _nullable(_string(150)),
        "official_url": _nullable(URL_SCHEMA),
        "qid": _nullable(ID_SCHEMA),
        "source_urls": _arr(URL_SCHEMA, 4),
    }
)
STAMP_SCHEMA = _obj(
    {
        "utc": _nullable(TIME_SCHEMA),
        "local_date": _nullable(DATE_SCHEMA),
        "display_local": _nullable(_string(64)),
        "display_kst": _nullable(_string(64)),
        "tzid": _nullable(_string(48)),
        "precision": _enum("date", "minute", "second", "unknown"),
        "timezone_basis": _enum("explicit", "venue_local", "assumed_local", "unknown"),
    }
)
DIFF_SCHEMA = _obj(
    {"field": _string(100), "before": _nullable(_string(300)), "after": _nullable(_string(300))}
)
WINDOW_SCHEMA = _obj(
    {
        "window_id": ID_SCHEMA,
        "window_type": _enum("fc_lottery", "general", "resale", "campaign", "other"),
        "provider": _string(100),
        "market": _nullable(_string(80)),
        "eligibility": _nullable(_string(250)),
        "opens": STAMP_SCHEMA,
        "closes": STAMP_SCHEMA,
        "close_exclusive_utc": _nullable(TIME_SCHEMA),
        "result": STAMP_SCHEMA,
        "status": _enum(
            "not_started",
            "in_window",
            "closed",
            "sold_out",
            "capacity_unknown",
            "unverified",
            "cancelled",
        ),
        "availability": _enum("unknown", "sold_out"),
        "end_rule": _enum("fixed", "until_capacity", "unknown"),
        "source_urls": _arr(URL_SCHEMA, 4, 1),
    }
)
CARD_SCHEMA = _obj(
    {
        "item_id": ID_SCHEMA,
        "revision": REV_SCHEMA,
        "artist_id": ID_SCHEMA,
        "title": _string(180),
        "kind": KIND_SCHEMA,
        "role": _string(60),
        "fact_status": FACT_SCHEMA,
        "published": STAMP_SCHEMA,
        "doors": STAMP_SCHEMA,
        "starts": STAMP_SCHEMA,
        "ends": STAMP_SCHEMA,
        "venue": _nullable(_string(160)),
        "event_status": _enum("scheduled", "ongoing", "ended", "cancelled", "unknown"),
        "source_status": SOURCE_SCHEMA,
        "source_urls": _arr(URL_SCHEMA, 4, 1),
        "verified_on": _nullable(DATE_SCHEMA),
        "verified_at": _nullable(TIME_SCHEMA),
    }
)
ENTRY_SCHEMA = _obj(
    {
        "card": CARD_SCHEMA,
        "read_state": _enum("new", "changed", "seen"),
        "changes": _arr(DIFF_SCHEMA, 8),
        "windows": _arr(WINDOW_SCHEMA, 3),
    }
)
TARGET_SCHEMA = _enum("event_start", "window_close")
PAIR_SCHEMA = _obj({"item_id": ID_SCHEMA, "revision": REV_SCHEMA})

TOOL_NAMES = [
    "resolve_artist",
    "get_artist_brief",
    "get_event_details",
    "mark_items_seen",
    "export_calendar_ics",
]
TOOL_DESCS = [
    "한국어 별명·일본어·영문 이름으로 아티스트를 처음 찾거나 후보를 좁힐 때 호출한다. 일반명사·동명이인은 확인하며 공연·예매 상태를 답하지 않는다.",
    "확인된 아티스트 ID로 기간 내 공식 소식과 읽음 이후 변경을 조회한다. 읽음으로 바꾸지 않으며 범용 조회에서 미확인 공연을 단정하지 않는다.",
    "회차의 출처·개연·신청 창·자격·마감을 대조할 때 호출한다. 좌석·배송·사용자 자격을 보증하거나 접수를 대행하지 않는다.",
    "사용자가 봤다고 명시한 항목과 표시된 판본만 현재 앱 세션에서 읽음 처리한다. 전체 항목을 암묵적으로 읽음 처리하지 않는다.",
    "사용자가 선택한 확정 회차 시작 또는 고정 접수 마감의 HTTPS 캘린더 파일을 발급한다. 지난·취소·추정 시각은 발급할 수 없으며 단말 캘린더에 직접 쓰지 않는다.",
]
TOOL_INPUTS = [
    _obj(
        {
            "query": _string(100),
            "context": _enum("unspecified", "music", "non_music"),
            "selected_artist_id": ID_SCHEMA,
        },
        ["query"],
    ),
    _obj(
        {
            "artist_id": ID_SCHEMA,
            "session_ref": REF_SCHEMA,
            "period": _enum("week", "upcoming", "recent"),
            "filter": _enum("unseen", "all"),
            "limit": LIMIT_SCHEMA,
        },
        ["artist_id"],
    ),
    _obj({"item_id": ID_SCHEMA, "session_ref": REF_SCHEMA}, ["item_id"]),
    _obj({"session_ref": REF_SCHEMA, "items": _arr(PAIR_SCHEMA, 10, 1)}),
    _obj(
        {
            "item_id": ID_SCHEMA,
            "revision": REV_SCHEMA,
            "target": TARGET_SCHEMA,
            "window_id": ID_SCHEMA,
        },
        ["item_id", "revision", "target"],
    ),
]
TOOL_INPUTS[4]["oneOf"] = [
    {"properties": {"target": {"const": "event_start"}}, "not": {"required": ["window_id"]}},
    {"properties": {"target": {"const": "window_close"}}, "required": ["window_id"]},
]
TOOL_PAYLOADS = [
    _obj(
        {
            "resolution": _enum("matched", "ambiguous", "not_found", "non_music"),
            "artist": _nullable(ART_SCHEMA),
            "candidates": _arr(ART_SCHEMA, 5),
            "question": _nullable(_string(170)),
        }
    ),
    _obj(
        {
            "artist": ART_SCHEMA,
            "session_ref": _nullable(REF_SCHEMA),
            "as_of": TIME_SCHEMA,
            "range_from": TIME_SCHEMA,
            "range_until": TIME_SCHEMA,
            "entries": _arr(ENTRY_SCHEMA, 10),
            "has_more": {"type": "boolean"},
            "seen_excluded": {"type": "integer", "minimum": 0},
        }
    ),
    _obj(
        {
            "card": CARD_SCHEMA,
            "as_of": TIME_SCHEMA,
            "windows": _arr(WINDOW_SCHEMA, 20),
            "more_windows": {"type": "boolean"},
            "notes": _arr(_string(240), 6),
        }
    ),
    _obj({"accepted": _arr(PAIR_SCHEMA, 10, 1)}),
    _obj(
        {
            "item_id": ID_SCHEMA,
            "revision": REV_SCHEMA,
            "target": TARGET_SCHEMA,
            "window_id": _nullable(ID_SCHEMA),
            "url": URL_SCHEMA,
            "uid": _string(180),
            "starts_at_utc": TIME_SCHEMA,
            "expires_at": TIME_SCHEMA,
        }
    ),
]

TOOLS: list[dict[str, Any]] = [
    {"name": n, "description": d, "inputSchema": i, "outputSchema": _result_schema(o)}
    for n, d, i, o in zip(TOOL_NAMES, TOOL_DESCS, TOOL_INPUTS, TOOL_PAYLOADS, strict=True)
]
TOOL_MAP: dict[str, dict[str, Any]] = {t["name"]: t for t in TOOLS}

MAX_BRIEF_JSON_BYTES = 20000


def _clip(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)] + "…"


def _format_artist(art: dict[str, Any]) -> dict[str, Any]:
    urls = [u for u in art.get("source_urls", []) if isinstance(u, str) and u.startswith("https://")]
    return {
        "artist_id": art["id"],
        "official_name": _clip(art["official_name"], 150) or art["id"],
        "coverage": art["coverage"],
        "label_ko": _clip(art.get("label_ko"), 150),
        "official_url": art.get("official_url") if (art.get("official_url") or "").startswith("https://") else None,
        "qid": art.get("qid"),
        "source_urls": list(dict.fromkeys(urls))[:4],
    }


def _format_window(win: dict[str, Any], as_of: int) -> dict[str, Any]:
    status, availability = compute_window_status(win, as_of)
    tzid = win.get("tzid")
    tz_basis = win.get("timezone_basis", "unknown")
    src_url = win.get("source_url")
    urls = [src_url] if (isinstance(src_url, str) and src_url.startswith("https://")) else ["https://be-myagent.ai/"]
    return {
        "window_id": win["id"],
        "window_type": win["kind"],
        "provider": _clip(win["provider"], 100) or "공식 판매처",
        "market": _clip(win.get("market"), 80),
        "eligibility": _clip(win.get("eligibility"), 250),
        "opens": make_stamp(
            epoch=win.get("open_at"),
            date_local=win.get("open_date_local"),
            tzid=tzid,
            precision=win.get("open_precision", "unknown"),
            timezone_basis=tz_basis,
        ),
        "closes": make_stamp(
            epoch=win.get("close_display_at"),
            date_local=win.get("close_date_local"),
            tzid=tzid,
            precision=win.get("close_precision", "unknown"),
            timezone_basis=tz_basis,
        ),
        "close_exclusive_utc": utc_iso(win.get("close_exclusive_at")),
        "result": make_stamp(
            epoch=win.get("result_at"),
            date_local=win.get("result_date_local"),
            tzid=tzid,
            precision=win.get("result_precision", "unknown"),
            timezone_basis=tz_basis,
        ),
        "status": status,
        "availability": availability,
        "end_rule": win.get("end_rule", "unknown"),
        "source_urls": urls[:4],
    }


def _format_card(item: dict[str, Any], as_of: int, artist_fallback_url: str | None = None) -> dict[str, Any]:
    urls = [u for u in item.get("source_urls", []) if isinstance(u, str) and u.startswith("https://")]
    if not urls and artist_fallback_url and artist_fallback_url.startswith("https://"):
        urls = [artist_fallback_url]
    if not urls:
        urls = ["https://be-myagent.ai/"]

    tzid = item.get("tzid")
    tz_basis = item.get("timezone_basis", "unknown")
    prec = item.get("precision", "unknown")

    return {
        "item_id": item["id"],
        "revision": int(item["revision"]),
        "artist_id": item["artist_id"],
        "title": _clip(item["title"], 180) or item["id"],
        "kind": item["kind"],
        "role": _clip(item.get("role") or "official", 60) or "official",
        "fact_status": item.get("fact_status", "confirmed"),
        "published": make_stamp(
            epoch=item.get("published_at"),
            date_local=item.get("published_date_local"),
            tzid=item.get("published_tzid") or tzid,
            precision=item.get("published_precision", "unknown"),
            timezone_basis=item.get("published_tz_basis", "unknown"),
        ),
        "doors": make_stamp(
            epoch=item.get("doors_at"),
            date_local=None,
            tzid=item.get("doors_tzid") or tzid,
            precision=item.get("doors_precision", "unknown"),
            timezone_basis=item.get("doors_tz_basis", "unknown"),
        ),
        "starts": make_stamp(
            epoch=item.get("start_at"),
            date_local=item.get("date_local"),
            tzid=tzid,
            precision=prec,
            timezone_basis=tz_basis,
        ),
        "ends": make_stamp(
            epoch=item.get("end_at"),
            date_local=None,
            tzid=tzid,
            precision=prec if item.get("end_at") is not None else "unknown",
            timezone_basis=tz_basis if item.get("end_at") is not None else "unknown",
        ),
        "venue": _clip(item.get("venue"), 160),
        "event_status": compute_event_status(item, as_of),
        "source_status": item.get("source_mode", "seed")
        if item.get("source_mode") in ("seed", "live", "cached", "stale", "unavailable", "mixed", "not_queried")
        else "seed",
        "source_urls": list(dict.fromkeys(urls))[:4],
        "verified_on": item.get("verified_on"),
        "verified_at": utc_iso(item.get("verified_at")),
    }


def _aggregate_source_status(statuses: set[str], has_seed: bool) -> str:
    clean = set(statuses)
    if has_seed:
        clean.add("seed")
    if not clean:
        return "not_queried"
    if len(clean) == 1:
        return next(iter(clean))
    return "mixed"


class OshiService:
    """Core business service backing all 5 MCP tools."""

    def __init__(
        self,
        store: Store,
        ingestor: Ingestor,
        *,
        public_base_url: str = "https://oshinote.example.com",
        clock: Callable[[], int] | None = None,
    ):
        self.store = store
        self.ingestor = ingestor
        self.public_base_url = public_base_url.rstrip("/")
        parsed = urlparse(self.public_base_url)
        self.uid_domain = parsed.hostname or "oshinote.local"
        self._clock = clock or (lambda: int(time.time()))

    def now(self) -> int:
        return int(self._clock())

    def _ok(
        self,
        tool_name: str,
        *,
        as_of: int,
        source_status: str,
        source_urls: list[str],
        warnings: list[str],
        data: dict[str, Any],
    ) -> dict[str, Any]:
        dedup_urls = list(
            dict.fromkeys(u for u in source_urls if isinstance(u, str) and u.startswith("https://"))
        )[:24]
        clean_warnings = [_clip(w, 250) for w in warnings if w][:12]
        out = {
            "ok": True,
            "checked_at": utc_iso(as_of),
            "source_status": source_status,
            "source_urls": dedup_urls,
            "warnings": clean_warnings,
            "data": data,
            "error": None,
        }
        jsonschema.validate(instance=out, schema=TOOL_MAP[tool_name]["outputSchema"])
        return out

    def _err(
        self,
        tool_name: str,
        *,
        as_of: int,
        code: str,
        message: str,
        retryable: bool = False,
        source_status: str = "not_queried",
        source_urls: list[str] | None = None,
        warnings: list[str] | None = None,
    ) -> dict[str, Any]:
        dedup_urls = list(
            dict.fromkeys(
                u for u in (source_urls or []) if isinstance(u, str) and u.startswith("https://")
            )
        )[:24]
        clean_warnings = [_clip(w, 250) for w in (warnings or []) if w][:12]
        out = {
            "ok": False,
            "checked_at": utc_iso(as_of),
            "source_status": source_status,
            "source_urls": dedup_urls,
            "warnings": clean_warnings,
            "data": None,
            "error": {
                "code": code,
                "message": _clip(message, 300) or code,
                "retryable": retryable,
            },
        }
        jsonschema.validate(instance=out, schema=TOOL_MAP[tool_name]["outputSchema"])
        return out

    async def call(
        self, tool_name: str, arguments: dict[str, Any], *, binding_hash: str | None = None
    ) -> dict[str, Any]:
        as_of = self.now()
        if tool_name == "resolve_artist":
            return await self._resolve_artist(arguments, as_of)
        if tool_name == "get_artist_brief":
            return await self._get_artist_brief(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "get_event_details":
            return await self._get_event_details(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "mark_items_seen":
            return await self._mark_items_seen(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "export_calendar_ics":
            return await self._export_calendar_ics(arguments, as_of)
        return self._err(
            "resolve_artist",
            as_of=as_of,
            code="INVALID_ARGUMENT",
            message=f"알 수 없는 도구입니다: {tool_name}",
        )

    # ------------------------------------------------------------------
    # Tool 1: resolve_artist
    # ------------------------------------------------------------------
    async def _resolve_artist(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        query = args["query"].strip()
        explicit_ctx = args.get("context", "unspecified")
        selected_id = args.get("selected_artist_id")

        if selected_id:
            art = self.store.get_artist(selected_id)
            if not art:
                return self._err(
                    "resolve_artist",
                    as_of=as_of,
                    code="NOT_FOUND",
                    message=f"선택한 아티스트 ID({selected_id})를 찾을 수 없습니다.",
                )
            f_art = _format_artist(art)
            return self._ok(
                "resolve_artist",
                as_of=as_of,
                source_status="seed" if art["coverage"] == "deep" else "cached",
                source_urls=f_art["source_urls"],
                warnings=[],
                data={
                    "resolution": "matched",
                    "artist": f_art,
                    "candidates": [f_art],
                    "question": None,
                },
            )

        ctx = classify_query_context(query, explicit_ctx)
        if ctx == "non_music":
            return self._ok(
                "resolve_artist",
                as_of=as_of,
                source_status="not_queried",
                source_urls=[],
                warnings=[],
                data={
                    "resolution": "non_music",
                    "artist": None,
                    "candidates": [],
                    "question": "잡지 과월호·등번호 등 음악 아티스트가 아닌 맥락으로 보입니다. 일본 밴드 'back number'를 찾으신다면 말씀해 주세요.",
                },
            )

        # Normalize full query and hint-stripped query
        norm_full = normalize_text(query)
        stripped = strip_music_hints(query)
        norm_stripped = normalize_text(stripped)

        matches = self.store.find_aliases(norm_full)
        used_stripped = False
        if not matches and norm_stripped and norm_stripped != norm_full:
            matches = self.store.find_aliases(norm_stripped)
            used_stripped = True

        if matches:
            if len(matches) == 1:
                m = matches[0]
                art = m["artist"]
                f_art = _format_artist(art)
                # Ambiguous common-noun alias (e.g. "백넘버" alone without music context)
                if m["ambiguous"] and ctx != "music" and not used_stripped:
                    return self._ok(
                        "resolve_artist",
                        as_of=as_of,
                        source_status="seed",
                        source_urls=f_art["source_urls"],
                        warnings=[],
                        data={
                            "resolution": "ambiguous",
                            "artist": None,
                            "candidates": [f_art],
                            "question": "일본 록 밴드 'back number'(백넘버)를 찾으시나요, 아니면 일반 용어(잡지 과월호·등번호)인가요?",
                        },
                    )
                return self._ok(
                    "resolve_artist",
                    as_of=as_of,
                    source_status="seed" if art["coverage"] == "deep" else "cached",
                    source_urls=f_art["source_urls"],
                    warnings=[],
                    data={
                        "resolution": "matched",
                        "artist": f_art,
                        "candidates": [f_art],
                        "question": None,
                    },
                )
            cands = [_format_artist(m["artist"]) for m in matches[:5]]
            return self._ok(
                "resolve_artist",
                as_of=as_of,
                source_status="seed",
                source_urls=[u for c in cands for u in c["source_urls"]],
                warnings=[],
                data={
                    "resolution": "ambiguous",
                    "artist": None,
                    "candidates": cands,
                    "question": "일치하는 아티스트 후보가 여러 명입니다. 조회할 아티스트를 선택해 주세요.",
                },
            )

        # Generic discovery path via Wikidata + iTunes JP
        search_term = stripped if (used_stripped or stripped) else query
        try:
            disc = await self.ingestor.resolve_generic_artist(search_term, as_of)
        except StoreError as exc:
            return self._err(
                "resolve_artist",
                as_of=as_of,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
                source_status="unavailable",
            )

        cands_raw = disc["candidates"]
        if not cands_raw:
            return self._ok(
                "resolve_artist",
                as_of=as_of,
                source_status=disc["source_status"],
                source_urls=disc["source_urls"],
                warnings=disc["warnings"],
                data={
                    "resolution": "not_found",
                    "artist": None,
                    "candidates": [],
                    "question": "공식 식별 데이터베이스(Wikidata·iTunes JP)에서 일치하는 음악 아티스트를 찾지 못했습니다.",
                },
            )

        strong = [c for c in cands_raw if c["strong_match"]]
        if len(strong) == 1:
            f_art = _format_artist(strong[0]["artist"])
            return self._ok(
                "resolve_artist",
                as_of=as_of,
                source_status=disc["source_status"],
                source_urls=disc["source_urls"] or f_art["source_urls"],
                warnings=disc["warnings"],
                data={
                    "resolution": "matched",
                    "artist": f_art,
                    "candidates": [f_art],
                    "question": None,
                },
            )

        formatted_cands = [_format_artist(c["artist"]) for c in cands_raw[:5]]
        return self._ok(
            "resolve_artist",
            as_of=as_of,
            source_status=disc["source_status"],
            source_urls=disc["source_urls"],
            warnings=disc["warnings"],
            data={
                "resolution": "ambiguous",
                "artist": None,
                "candidates": formatted_cands,
                "question": "아래 후보 중 어떤 아티스트를 조회할지 선택해 주세요.",
            },
        )

    # ------------------------------------------------------------------
    # Tool 2: get_artist_brief
    # ------------------------------------------------------------------
    async def _get_artist_brief(
        self, args: dict[str, Any], as_of: int, *, binding_hash: str | None = None
    ) -> dict[str, Any]:
        artist_id = args["artist_id"]
        artist = self.store.get_artist(artist_id)
        if not artist:
            return self._err(
                "get_artist_brief",
                as_of=as_of,
                code="NOT_FOUND",
                message=f"아티스트 ID({artist_id})를 찾을 수 없습니다. 먼저 resolve_artist로 확인해 주세요.",
            )

        period = args.get("period", "week")
        flt = args.get("filter", "unseen")
        limit = int(args.get("limit", 5))
        session_ref = args.get("session_ref")

        if session_ref:
            scope_hash = self.store.validate_session(session_ref, as_of, binding_hash=binding_hash)
            if not scope_hash:
                return self._err(
                    "get_artist_brief",
                    as_of=as_of,
                    code="SESSION_INVALID",
                    message="세션 영수증이 유효하지 않거나 만료되었습니다. session_ref 없이 새 기본 브리핑을 호출해 주세요.",
                )
        else:
            session_ref, scope_hash = self.store.create_session(as_of, binding_hash=binding_hash)

        refresh = await self.ingestor.refresh_artist_sources(artist, as_of)
        statuses = set(refresh["statuses"])
        warnings = list(refresh["warnings"])

        all_items = self.store.get_artist_items(artist_id)
        has_seed = any(it.get("source_mode") == "seed" for it in all_items)

        # Generic artist with zero cached/live evidence AND all external feeds failed -> SOURCE_UNAVAILABLE
        if (
            artist["coverage"] == "generic"
            and not all_items
            and statuses
            and statuses.issubset({"unavailable"})
        ):
            return self._err(
                "get_artist_brief",
                as_of=as_of,
                code="SOURCE_UNAVAILABLE",
                message=f"{artist['official_name']}의 공식 피드에 연결하지 못했고 저장된 캐시도 없습니다.",
                retryable=True,
                source_status="unavailable",
                source_urls=artist.get("source_urls", []),
                warnings=warnings,
            )

        if artist["coverage"] == "generic":
            warnings.append(
                "범용 조회 아티스트는 검증된 공식 채널 피드와 공식 링크 범위만 제공합니다. 미확인 공연·예매 일정은 단정하지 않습니다."
            )

        range_from, range_until = compute_period_bounds(period, as_of)
        seen_map = self.store.get_seen_map(scope_hash)

        candidates: list[tuple[tuple[int, int, str], dict[str, Any]]] = []
        seen_excluded = 0
        for item in all_items:
            if not item_in_range(item, range_from, range_until, as_of):
                continue

            rev = int(item["revision"])
            seen_rev = seen_map.get(item["id"])
            if seen_rev is None:
                read_state = "new"
                changes: list[dict[str, Any]] = []
            elif seen_rev >= rev:
                read_state = "seen"
                changes = []
            else:
                read_state = "changed"
                old_facts = self.store.get_version_facts(item["id"], seen_rev)
                cur_facts = self.store.get_version_facts(item["id"], rev) or compute_facts_snapshot(
                    item, item.get("windows", [])
                )
                changes = compute_diff(old_facts, cur_facts, item.get("tzid"))

            if flt == "unseen" and read_state == "seen":
                seen_excluded += 1
                continue

            card = _format_card(item, as_of, artist_fallback_url=artist.get("official_url"))
            win_list = [_format_window(w, as_of) for w in item.get("windows", [])[:3]]
            if len(item.get("windows", [])) > 3:
                warnings.append(
                    f"항목({item['id']})의 신청 창이 3개를 초과하여 일부만 표시했습니다. get_event_details로 전체를 확인하세요."
                )
            entry = {
                "card": card,
                "read_state": read_state,
                "changes": changes,
                "windows": win_list,
            }
            sort_key = compute_item_sort_key(item, read_state, as_of)
            candidates.append((sort_key, entry))

        candidates.sort(key=lambda x: x[0])
        selected = [e for _, e in candidates[:limit]]
        has_more = len(candidates) > len(selected)

        # Respect payload size cap cleanly on entry boundaries
        while selected and len(json.dumps(selected, ensure_ascii=False).encode("utf-8")) > MAX_BRIEF_JSON_BYTES:
            selected.pop()
            has_more = True
            if "응답 길이 제한으로 일부 항목이 생략되었습니다." not in warnings:
                warnings.append("응답 길이 제한으로 일부 항목이 생략되었습니다.")

        # Record presented (item_id, revision) pairs for mark_items_seen validation
        presented_pairs = [(e["card"]["item_id"], e["card"]["revision"]) for e in selected]
        self.store.record_presented(scope_hash, presented_pairs, as_of)

        f_artist = _format_artist(artist)
        all_urls = list(f_artist["source_urls"])
        for e in selected:
            all_urls.extend(e["card"]["source_urls"])
            for w in e["windows"]:
                all_urls.extend(w["source_urls"])

        agg_status = _aggregate_source_status(statuses, has_seed=has_seed)
        return self._ok(
            "get_artist_brief",
            as_of=as_of,
            source_status=agg_status,
            source_urls=all_urls,
            warnings=warnings,
            data={
                "artist": f_artist,
                "session_ref": session_ref,
                "as_of": utc_iso(as_of),
                "range_from": utc_iso(range_from),
                "range_until": utc_iso(range_until),
                "entries": selected,
                "has_more": has_more,
                "seen_excluded": seen_excluded,
            },
        )

    # ------------------------------------------------------------------
    # Tool 3: get_event_details
    # ------------------------------------------------------------------
    async def _get_event_details(
        self, args: dict[str, Any], as_of: int, *, binding_hash: str | None = None
    ) -> dict[str, Any]:
        item_id = args["item_id"]
        item = self.store.get_item(item_id)
        if not item:
            return self._err(
                "get_event_details",
                as_of=as_of,
                code="NOT_FOUND",
                message=f"항목 ID({item_id})를 찾을 수 없습니다.",
            )

        session_ref = args.get("session_ref")
        if session_ref:
            scope_hash = self.store.validate_session(session_ref, as_of, binding_hash=binding_hash)
            if not scope_hash:
                return self._err(
                    "get_event_details",
                    as_of=as_of,
                    code="SESSION_INVALID",
                    message="세션 영수증이 유효하지 않거나 만료되었습니다.",
                )
            self.store.record_presented(scope_hash, [(item["id"], int(item["revision"]))], as_of)

        artist = self.store.get_artist(item["artist_id"])
        card = _format_card(
            item, as_of, artist_fallback_url=artist.get("official_url") if artist else None
        )
        all_wins = item.get("windows", [])
        windows = [_format_window(w, as_of) for w in all_wins[:20]]
        more_windows = len(all_wins) > 20
        notes = [_clip(n, 240) for n in item.get("notes", []) if n][:6]

        urls = list(card["source_urls"])
        for w in windows:
            urls.extend(w["source_urls"])

        return self._ok(
            "get_event_details",
            as_of=as_of,
            source_status=card["source_status"],
            source_urls=urls,
            warnings=["신청 창이 20개를 초과하여 일부만 표시했습니다."] if more_windows else [],
            data={
                "card": card,
                "as_of": utc_iso(as_of),
                "windows": windows,
                "more_windows": more_windows,
                "notes": notes,
            },
        )

    # ------------------------------------------------------------------
    # Tool 4: mark_items_seen
    # ------------------------------------------------------------------
    async def _mark_items_seen(
        self, args: dict[str, Any], as_of: int, *, binding_hash: str | None = None
    ) -> dict[str, Any]:
        session_ref = args["session_ref"]
        scope_hash = self.store.validate_session(session_ref, as_of, binding_hash=binding_hash)
        if not scope_hash:
            return self._err(
                "mark_items_seen",
                as_of=as_of,
                code="SESSION_INVALID",
                message="세션 영수증이 유효하지 않거나 만료되었습니다.",
            )

        pairs = [(p["item_id"], int(p["revision"])) for p in args["items"]]
        try:
            accepted = self.store.mark_items_seen(scope_hash, pairs, as_of)
        except StoreError as exc:
            return self._err(
                "mark_items_seen",
                as_of=as_of,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
            )

        return self._ok(
            "mark_items_seen",
            as_of=as_of,
            source_status="not_queried",
            source_urls=[],
            warnings=[],
            data={"accepted": accepted},
        )

    # ------------------------------------------------------------------
    # Tool 5: export_calendar_ics
    # ------------------------------------------------------------------
    async def _export_calendar_ics(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        item_id = args["item_id"]
        revision = int(args["revision"])
        target = args["target"]
        window_id = args.get("window_id")

        item = self.store.get_item(item_id)
        if not item:
            return self._err(
                "export_calendar_ics",
                as_of=as_of,
                code="NOT_FOUND",
                message=f"항목 ID({item_id})를 찾을 수 없습니다.",
            )

        window = None
        if target == "window_close":
            for w in item.get("windows", []):
                if w["id"] == window_id:
                    window = w
                    break

        try:
            issued = issue_calendar_url(
                store=self.store,
                item=item,
                window=window,
                revision=revision,
                target=target,
                as_of=as_of,
                public_base_url=self.public_base_url,
                uid_domain=self.uid_domain,
            )
        except CalendarValidationError as exc:
            return self._err(
                "export_calendar_ics",
                as_of=as_of,
                code=exc.code,
                message=exc.message,
                source_status=item.get("source_mode", "seed"),
                source_urls=item.get("source_urls", []),
            )

        urls = list(item.get("source_urls", []))
        if window and window.get("source_url"):
            urls.append(window["source_url"])

        return self._ok(
            "export_calendar_ics",
            as_of=as_of,
            source_status=item.get("source_mode", "seed"),
            source_urls=urls,
            warnings=[],
            data={
                "item_id": issued["item_id"],
                "revision": issued["revision"],
                "target": issued["target"],
                "window_id": issued["window_id"],
                "url": issued["url"],
                "uid": issued["uid"],
                "starts_at_utc": utc_iso(issued["starts_at_utc"]),
                "expires_at": utc_iso(issued["expires_at"]),
            },
        )
