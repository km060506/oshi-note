"""MCP v1 tool schemas and OshiService implementation for Oshi Note (오시노트)."""

from __future__ import annotations

import asyncio
import json
import math
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qsl, urlparse

import jsonschema

from oshinote.calendar import issue_calendar_url
from oshinote.editorial import (
    ACTION_TIERS, classify_action_tier, get_verified_item_editorial, next_action_ko, participation_signal,
)
from oshinote.ingest import FX_PROVIDER, FX_URL, FX_WARNING, Ingestor, validate_artist_lookup_query
from oshinote.notice import parse_notice
from oshinote.reconcile import reconcile_notices_with_db
from oshinote.store import Store, StoreError, compute_facts_snapshot, normalize_text
from oshinote.timeline import (
    CalendarValidationError,
    classify_query_context,
    compute_diff,
    compute_d_day,
    compute_event_status,
    compute_item_sort_key,
    compute_period_bounds,
    compute_window_status,
    item_in_range,
    is_calendar_ready,
    make_stamp,
    strip_music_hints,
    utc_iso,
)
from oshinote.trip import (
    HUBS, ITEM_HUBS, MAP_SEARCH_TERMS, TICKET_MAP_SEARCH_TERMS,
    plan_ticket_day_plan, trip_checklist, trip_locations, trip_timeline,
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
TARGET_SCHEMA = _enum("event_start", "window_close", "window_open", "result_announce")
PAIR_SCHEMA = _obj({"item_id": ID_SCHEMA, "revision": REV_SCHEMA})
AMOUNT_SCHEMA = {"type": "number", "exclusiveMinimum": 0, "maximum": 10_000_000}
FX_FIELDS = {
    "rate_per_100_jpy": _nullable({"type": "number"}),
    "rate_date": _nullable(DATE_SCHEMA),
    "fx_provider": {"const": FX_PROVIDER},
    "fx_status": _enum("live", "cached", "unavailable"),
}
ESTIMATE_FIELDS = {**FX_FIELDS, "estimated_krw": _nullable({"type": "integer", "minimum": 0})}
PRICE_SCHEMA = _obj({
    "label": _string(80),
    "amount_jpy": AMOUNT_SCHEMA,
    "tax_included": _nullable({"type": "boolean"}),
    "source_url": URL_SCHEMA,
    **ESTIMATE_FIELDS,
})
DIGEST_ARTISTS = ("vaundy", "back_number", "higedan")
DIGEST_RANK = {tier: rank for rank, tier in enumerate(ACTION_TIERS)}
PARTY_SCHEMA = {"type": "integer", "minimum": 1, "maximum": 10, "default": 1}
FEE_SCHEMA = {"type": "number", "minimum": 0, "maximum": 10, "default": 0}
BUDGET_ITEM_FIELDS = {
    "label": _nullable(_string(80, 0)),
    "amount_jpy": AMOUNT_SCHEMA,
    "quantity": {"type": "integer", "minimum": 1, "maximum": 99},
}
BUDGET_ITEM_INPUT = _obj({**BUDGET_ITEM_FIELDS, "label": _string(80)}, ["label", "amount_jpy"])
WON_SCHEMA = _nullable({"type": "integer", "minimum": 0})
YEN_TOTAL_SCHEMA = {"type": "number", "minimum": 0}
BUDGET_FIELDS = {
    "party_size": PARTY_SCHEMA,
    "card_fee_pct": FEE_SCHEMA,
    "breakdown": _arr(_obj({
        **BUDGET_ITEM_FIELDS,
        "subtotal_jpy": YEN_TOTAL_SCHEMA,
        "estimated_krw": WON_SCHEMA,
    }), 13),
    "subtotal_jpy": YEN_TOTAL_SCHEMA,
    "subtotal_krw": WON_SCHEMA,
    "card_fee_krw": WON_SCHEMA,
    "total_krw": WON_SCHEMA,
    "per_person_krw": WON_SCHEMA,
    **FX_FIELDS,
}
HUB_SCHEMA = _enum(*HUBS)
DIGEST_KIND_SCHEMA = _enum("all", *KIND_SCHEMA["enum"])
LEVEL_SCHEMA = _enum("green", "yellow", "red")
PARTICIPATION_FIELDS = {
    "participation_signal": _obj({
        "level": LEVEL_SCHEMA,
        "emoji": _enum("🟢", "🟡", "🔴"),
        "label_ko": _string(80),
        "reason_ko": _string(240),
    }),
    "d_day": _string(32),
}
NOTICE_DATE_SCHEMA = {"type": "string", "pattern": "^(?:[0-9]{4}-)?[0-9]{2}-[0-9]{2}$"}
NOTICE_TIME_SCHEMA = {"type": "string", "pattern": "^[0-9]{2}:[0-9]{2}$"}

TOOL_NAMES = [
    "resolve_artist",
    "get_artist_brief",
    "get_oshi_digest",
    "get_event_details",
    "mark_items_seen",
    "export_calendar_ics",
    "convert_jpy_krw",
    "plan_trip_route",
    "parse_jp_notice",
    "reconcile_notices",
    "plan_ticket_day",
]
TOOL_DESCS = [
    "한국어 별명·일본어·영문 이름으로 아티스트를 처음 찾거나 후보를 좁힐 때 호출한다. 일반명사·동명이인은 확인하며 공연·예매 상태를 답하지 않는다.",
    "확인된 아티스트 ID로 기간 내 공식 소식과 읽음 이후 변경을 조회한다. 읽음으로 바꾸지 않으며 범용 조회에서 미확인 공연을 단정하지 않는다.",
    "Vaundy·back number·Official髭男dism의 공식 소식을 한 세션에서 모아 행동 우선순위와 엔화 기준 환율을 보여 준다.",
    "회차의 출처·개연·신청 창·자격·마감을 대조할 때 호출한다. 좌석·배송·사용자 자격을 보증하거나 접수를 대행하지 않는다.",
    "사용자가 봤다고 명시한 항목과 표시된 판본만 현재 앱 세션에서 읽음 처리한다. 전체 항목을 암묵적으로 읽음 처리하지 않는다.",
    "확정 회차 시작·접수 시작·고정 마감·당첨 발표의 .ics 파일과 Google Calendar 링크를 발급한다. 단말 캘린더에 직접 쓰지 않는다.",
    "티켓·굿즈·여행 비용의 단일 엔화 금액 또는 묶음 총예산과 인당 금액을 기준 환율로 계산한다.",
    "공식 행사 일정과 장소를 바탕으로 원정 동선·지도 검색·준비 체크리스트·예산·카카오톡 공유 카드를 만든다.",
    "붙여 넣은 임의 일본어 공지를 서버 내부에서 분석해 일정·접수·가격·용어와 참여 신호를 추출한다.",
    "첨부한 X(트위터) 공지 1~5건과 공식 DB(라디오·TV·유튜브·공연·팝업)를 서버 내부 1회 호출로 합체해 중복 제거·정정/충돌 판정·시간 겹침·카톡 총정리 카드를 만든다.",
    "일본 어느 공연장 티켓이든 입장·개연·좌석 유형(整理番号/全席指定/注釈付)·음료비·본인확인 조건으로 당일 맞춤 원정 작전표·주변 지도 6종·카톡 작전 카드를 만든다.",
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
    _obj({
        "session_ref": REF_SCHEMA,
        "period": {**_enum("upcoming", "week", "recent"), "default": "upcoming"},
        "filter": {**_enum("unseen", "all"), "default": "unseen"},
        "limit_per_artist": {"type": "integer", "minimum": 1, "maximum": 5, "default": 4},
        "kind": {**DIGEST_KIND_SCHEMA, "default": "all"},
        "only_calendar_ready": {"type": "boolean", "default": False},
    }, []),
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
    _obj({
        "amount_jpy": AMOUNT_SCHEMA, "label": _string(80, 0),
        "items": _arr(BUDGET_ITEM_INPUT, 12, 1),
        "party_size": PARTY_SCHEMA, "card_fee_pct": FEE_SCHEMA,
    }, []),
    _obj({
        "item_id": ID_SCHEMA, "hub_preset": HUB_SCHEMA,
        "party_size": PARTY_SCHEMA, "card_fee_pct": FEE_SCHEMA,
        "extra_items": _arr(BUDGET_ITEM_INPUT, 10),
    }, []),
    _obj({"text": _string(4000, 5), "source_label": _string(80, 0)}, ["text"]),
    _obj({
        "notices": _arr(
            _obj({
                "ref": _string(16),
                "source_label": _string(80, 0),
                "text": _string(4000, 5),
                "posted_at": _string(40),
                "origin": _enum("official_jp", "fan_translation", "unknown"),
            }, ["text"]),
            5, 1,
        ),
        "artist_id": ID_SCHEMA,
        "session_ref": REF_SCHEMA,
        "stay_from": DATE_SCHEMA,
        "stay_until": DATE_SCHEMA,
    }, ["notices"]),
    _obj({
        "venue_name": _string(160, 2),
        "event_date": DATE_SCHEMA,
        "event_title": _string(180),
        "city": _string(80),
        "station": _string(80),
        "doors_time": NOTICE_TIME_SCHEMA,
        "start_time": NOTICE_TIME_SCHEMA,
        "end_time": NOTICE_TIME_SCHEMA,
        "call_time": NOTICE_TIME_SCHEMA,
        "last_entry_time": NOTICE_TIME_SCHEMA,
        "seat_kind": {**_enum("standing", "assigned", "unreserved", "unknown"), "default": "unknown"},
        "entry_order": {**_enum("numbered", "standard", "unknown"), "default": "unknown"},
        "limited_view": {"type": "boolean", "default": False},
        "drink_fee_required": {"type": "boolean", "default": False},
        "drink_fee_jpy": {"type": "integer", "minimum": 1, "maximum": 50000},
        "e_ticket": {"type": "boolean", "default": False},
        "id_check": {"type": "boolean", "default": False},
        "party_size": PARTY_SCHEMA,
        "item_id": ID_SCHEMA,
    }, ["venue_name", "event_date"]),
]
TOOL_INPUTS[5]["oneOf"] = [
    {"properties": {"target": {"const": "event_start"}}, "not": {"required": ["window_id"]}},
    {"properties": {"target": _enum("window_close", "window_open", "result_announce")}, "required": ["window_id"]},
]
TOOL_INPUTS[6]["anyOf"] = [{"required": ["amount_jpy"]}, {"required": ["items"]}]
TOOL_INPUTS[7]["anyOf"] = [{"required": ["item_id"]}, {"required": ["hub_preset"]}]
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
    _obj({
        "session_ref": REF_SCHEMA,
        "as_of": TIME_SCHEMA,
        "period": _enum("upcoming", "week", "recent"),
        "filter": _enum("unseen", "all"),
        "kind": DIGEST_KIND_SCHEMA,
        "only_calendar_ready": {"type": "boolean"},
        "seen_excluded": {"type": "integer", "minimum": 0},
        "artists": _arr(_obj({
            "artist_id": ID_SCHEMA,
            "official_name": _string(150),
            "count": {"type": "integer", "minimum": 0, "maximum": 5},
            "source_status": SOURCE_SCHEMA,
        }), 3),
        "entries": _arr(_obj({
            **ENTRY_SCHEMA["properties"],
            "artist_official_name": _string(150),
            "action_tier": _enum(*ACTION_TIERS),
            "next_action_ko": _nullable(_string(240)),
            **PARTICIPATION_FIELDS,
        }), 15),
        "fx_summary": _obj(FX_FIELDS),
    }),
    _obj(
        {
            "card": CARD_SCHEMA,
            "as_of": TIME_SCHEMA,
            "windows": _arr(WINDOW_SCHEMA, 20),
            "more_windows": {"type": "boolean"},
            "notes": _arr(_string(240), 6),
            "jp_kr_pairs": _arr(_obj({"label": _string(100), "ja": _string(400), "ko": _string(400)}), 20),
            "travel_check": _nullable(_obj({
                "timezone_note": _string(240),
                "overseas_ticket": _string(240),
                "venue_query": _nullable(_string(200)),
                "google_maps_url": _nullable(URL_SCHEMA),
                "entry_tip": _string(240),
            })),
            "pricing": _nullable(_arr(PRICE_SCHEMA, 20, 1)),
            "next_action_ko": _nullable(_string(240)),
            **PARTICIPATION_FIELDS,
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
            "ics_url": URL_SCHEMA,
            "google_calendar_url": {**URL_SCHEMA, "maxLength": 8192},
            "uid": _string(180),
            "starts_at_utc": TIME_SCHEMA,
            "expires_at": TIME_SCHEMA,
        }
    ),
    _obj({
        "amount_jpy": _nullable(AMOUNT_SCHEMA),
        "label": _nullable(_string(80, 0)),
        **BUDGET_FIELDS,
        **ESTIMATE_FIELDS,
        "note_ko": _string(240),
    }),
    _obj({
        "card": CARD_SCHEMA,
        "as_of": TIME_SCHEMA,
        **PARTICIPATION_FIELDS,
        "hub_preset": _nullable(HUB_SCHEMA),
        "hub_facts": _nullable(_obj({
            "nearest_station": _string(160), "shopping_sights": _string(160),
            "stay_hubs": _string(160), "transit_note_ko": _string(240),
        })),
        **{key: _nullable(URL_SCHEMA) for key in MAP_SEARCH_TERMS},
        "timeline": _arr(_obj({
            "stage": _enum("meal", "shopping", "queue", "doors", "start", "end", "return"),
            "at": STAMP_SCHEMA, "label_ko": _string(120),
            "basis": _enum("official", "suggested", "estimated"),
        }), 7),
        "checklist": _obj({stage: _arr(_string(240), 6) for stage in ("d_30_to_14", "d_7_to_1", "event_day")}),
        "budget": _obj({
            **BUDGET_FIELDS,
            "total_jpy": _nullable(YEN_TOTAL_SCHEMA),
            "official_unit_price_jpy": _nullable(AMOUNT_SCHEMA),
            "official_price_source_url": _nullable(URL_SCHEMA),
        }),
        "share_card_ko": _string(4500),
    }),
    _obj({
        "source_label": _nullable(_string(80, 0)),
        "dates_and_times": _obj({
            "dates": _arr(NOTICE_DATE_SCHEMA, 4000),
            "doors": _arr(NOTICE_TIME_SCHEMA, 4000),
            "starts": _arr(NOTICE_TIME_SCHEMA, 4000),
            "application_windows": _arr(_obj({
                "terms": _arr(_string(16), 7),
                "opens_date": _nullable(NOTICE_DATE_SCHEMA), "opens_time": _nullable(NOTICE_TIME_SCHEMA),
                "closes_date": _nullable(NOTICE_DATE_SCHEMA), "closes_time": _nullable(NOTICE_TIME_SCHEMA),
            }), 4000),
            "timezone_warning": _enum("explicit_jst", "assumed_local", "other_timezone_present"),
        }),
        "prices": _arr(_obj({
            "amount_jpy": YEN_TOTAL_SCHEMA,
            "tax_status": _enum("tax_included", "tax_excluded", "unknown"),
            **ESTIMATE_FIELDS,
        }), 4000),
        "glossary_hits": _arr(_obj({"term": _string(32), "explanation_ko": _string(200)}), 15),
        "participation_signal": LEVEL_SCHEMA,
        "signal_reason_ko": _string(240),
        "warnings": _arr(_string(250), 12),
        "next_action_ko": _string(240),
    }),
    _obj({
        "artist_name": _nullable(_string(150)),
        "attached_count": {"type": "integer", "minimum": 1, "maximum": 5},
        "official_merged_count": {"type": "integer", "minimum": 0},
        "verdicts": _arr(_obj({
            "ref": _string(16),
            "source_label": _string(80),
            "verdict": _enum("corrected_newer_than_db", "genuine_conflict", "db_newer", "matched_official", "merged_new"),
            "calendar_hold": {"type": "boolean"},
            "diffs": _arr(_string(240), 6),
            "official_item_id": _nullable(ID_SCHEMA),
            "official_revision": _nullable(REV_SCHEMA),
            "official_verified_on": _nullable(DATE_SCHEMA),
            "official_source_url": _nullable(URL_SCHEMA),
            "manual_copy_text": _nullable(_string(300)),
            "summary_ko": _string(300),
        }), 5),
        "schedule_conflicts": _arr(_obj({
            "date": DATE_SCHEMA,
            "item_a": _string(220),
            "item_b": _string(220),
            "reason_ko": _string(260),
        }), 10),
        "out_of_stay": _arr(_obj({
            "title": _string(220),
            "date": _string(32),
            "reason_ko": _string(200),
        }), 15),
        "unified_schedule": _arr(_obj({
            "source_tier": _enum("official_db", "official_matched", "attached_notice"),
            "kind": _enum("concert", "broadcast", "video", "campaign", "popup", "store_notice", "release", "notice", "attached_notice"),
            "date": _string(32),
            "time_local": _nullable(NOTICE_TIME_SCHEMA),
            "doors_local": _nullable(NOTICE_TIME_SCHEMA),
            "title": _string(260),
            "status_signal": LEVEL_SCHEMA,
            "d_day": _string(32),
            "item_id": _nullable(ID_SCHEMA),
            "source_url": _nullable(URL_SCHEMA),
            "note_ko": _string(260),
        }), 20),
        "glossary_hits": _arr(_obj({"term": _string(32), "explanation_ko": _string(200)}), 15),
        "calendar_hold_reasons": _arr(_string(240), 6),
        "share_card_ko": _string(4500),
        "warnings": _arr(_string(250), 12),
    }),
    _obj({
        "venue_name": _string(160),
        "event_title": _string(200),
        "event_date": DATE_SCHEMA,
        "venue_coverage": _enum("deep", "generic"),
        "map_verification": _enum("verified_hub", "search_only_unverified"),
        "hub_preset": _nullable(HUB_SCHEMA),
        "hub_facts": _nullable(_obj({
            "nearest_station": _string(160), "shopping_sights": _string(160),
            "stay_hubs": _string(160), "transit_note_ko": _string(240),
        })),
        "ticket_conditions": _obj({
            "seat_kind": _enum("standing", "assigned", "unreserved", "unknown"),
            "entry_order": _enum("numbered", "standard", "unknown"),
            "limited_view": {"type": "boolean"},
            "drink_fee_required": {"type": "boolean"},
            "drink_fee_jpy": _nullable({"type": "integer", "minimum": 1, "maximum": 50000}),
            "e_ticket": {"type": "boolean"},
            "id_check": {"type": "boolean"},
            "party_size": PARTY_SCHEMA,
        }),
        "recommended_arrival_local": _nullable(NOTICE_TIME_SCHEMA),
        "policy_reasons": _arr(_string(200), 6),
        **{key: URL_SCHEMA for key in TICKET_MAP_SEARCH_TERMS},
        "timeline": _arr(_obj({
            "stage": _enum("meal", "arrival", "call", "doors", "last_entry", "start", "end", "exit_notice"),
            "time_local": NOTICE_TIME_SCHEMA,
            "at": STAMP_SCHEMA,
            "label_ko": _string(220),
            "basis": _enum("official", "suggested", "estimated"),
        }), 10),
        "checklist": _obj({
            "before_departure": _arr(_string(240), 8),
            "event_day": _arr(_string(240), 8),
        }),
        "last_train_policy_ko": _string(260),
        "share_card_ko": _string(4500),
        "warnings": _arr(_string(250), 12),
    }),
]

TOOLS: list[dict[str, Any]] = [
    {"name": n, "description": d, "inputSchema": i, "outputSchema": _result_schema(o)}
    for n, d, i, o in zip(TOOL_NAMES, TOOL_DESCS, TOOL_INPUTS, TOOL_PAYLOADS, strict=True)
]
TOOL_MAP: dict[str, dict[str, Any]] = {t["name"]: t for t in TOOLS}

MAX_BRIEF_JSON_BYTES = 20000
MAX_DIGEST_ENVELOPE_BYTES = 26500

_OPTIONAL_PLACEHOLDER_FIELDS: dict[str, set[str]] = {
    "resolve_artist": {"context", "selected_artist_id"},
    "get_artist_brief": {"session_ref", "period", "filter"},
    "get_oshi_digest": {"session_ref", "period", "filter", "kind"},
    "get_event_details": {"session_ref"},
    "mark_items_seen": set(),
    "export_calendar_ics": set(),  # handled specially: only window_id placeholder on event_start
    "convert_jpy_krw": {"label", "amount_jpy", "items"},
    "plan_trip_route": {"item_id", "hub_preset"},
    "parse_jp_notice": {"source_label"},
    "reconcile_notices": {"artist_id", "session_ref", "stay_from", "stay_until"},
    "plan_ticket_day": {
        "event_title", "city", "station", "doors_time", "start_time", "end_time",
        "call_time", "last_entry_time", "seat_kind", "entry_order", "drink_fee_jpy", "item_id",
    },
}


def normalize_tool_arguments(tool_name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    """Strip null or blank-string placeholders only on whitelisted optional top-level fields.

    Preserves required fields, unknown keys, non-placeholder invalid values, 0/False,
    and real window_id values on event_start so strict contract validation stays intact.
    """
    if not isinstance(arguments, dict):
        return {}
    allowed = _OPTIONAL_PLACEHOLDER_FIELDS.get(tool_name, set())
    cleaned: dict[str, Any] = {}
    for key, val in arguments.items():
        if key in allowed and (val is None or (isinstance(val, str) and not val.strip())):
            continue
        if (
            tool_name == "export_calendar_ics"
            and key == "window_id"
            and arguments.get("target") == "event_start"
            and (val is None or (isinstance(val, str) and not val.strip()))
        ):
            continue
        cleaned[key] = val
    if tool_name == "reconcile_notices" and isinstance(cleaned.get("notices"), list):
        norm_notices = []
        for item in cleaned["notices"]:
            if isinstance(item, dict):
                norm_notices.append({
                    k: v for k, v in item.items()
                    if not (k in {"ref", "source_label", "posted_at", "origin"} and (v is None or (isinstance(v, str) and not v.strip())))
                })
            else:
                norm_notices.append(item)
        cleaned["notices"] = norm_notices
    return cleaned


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


def _format_fx(
    fx: tuple[float | None, str | None, str], *, amount_jpy: int | float | None = None,
) -> dict[str, Any]:
    rate, rate_date, status = fx
    fields = {
        "rate_per_100_jpy": round(rate * 100, 2) if rate is not None else None,
        "rate_date": rate_date,
        "fx_provider": FX_PROVIDER,
        "fx_status": status,
    }
    if amount_jpy is not None:
        fields["estimated_krw"] = round(amount_jpy * rate) if rate is not None else None
    return fields


def _budget_rows(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{**row, "quantity": int(row.get("quantity", 1))} for row in items]


def _share_source_url(urls: list[str]) -> str | None:
    for url in urls:
        try:
            parsed = urlparse(url)
        except ValueError:
            continue
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
            continue
        if any(
            key.lower().replace("-", "_") in {
                "key", "api_key", "x_api_key", "token", "access_token", "auth", "authorization",
                "session", "session_ref", "session_id", "signature",
            }
            for key, _ in parse_qsl(parsed.query, keep_blank_values=True)
        ):
            continue
        return parsed._replace(fragment="").geturl()
    return None


def _build_budget(
    rows: list[dict[str, Any]], party_size: int, fee_pct: float,
    fx: tuple[float | None, str | None, str],
) -> dict[str, Any]:
    rate = fx[0]
    breakdown = []
    for row in rows:
        subtotal = row["amount_jpy"] * row["quantity"]
        breakdown.append({
            **row, "subtotal_jpy": subtotal,
            "estimated_krw": round(subtotal * rate) if rate is not None else None,
        })
    subtotal_jpy = sum(row["subtotal_jpy"] for row in breakdown)
    subtotal_krw = card_fee_krw = total_krw = per_person_krw = None
    if rate is not None and breakdown:
        raw_krw = subtotal_jpy * rate
        subtotal_krw = round(raw_krw)
        card_fee_krw = round(raw_krw * (fee_pct / 100))
        total_krw = subtotal_krw + card_fee_krw
        per_person_krw = round(total_krw / party_size)
    return {
        "party_size": party_size,
        "card_fee_pct": fee_pct,
        "breakdown": breakdown,
        "subtotal_jpy": subtotal_jpy,
        "subtotal_krw": subtotal_krw,
        "card_fee_krw": card_fee_krw,
        "total_krw": total_krw,
        "per_person_krw": per_person_krw,
        **_format_fx(fx),
    }


class OshiService:
    """Core business service backing the MCP tools."""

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
        arguments = normalize_tool_arguments(tool_name, arguments)
        if tool_name in (
            "get_oshi_digest", "convert_jpy_krw", "plan_trip_route", "parse_jp_notice",
            "reconcile_notices", "plan_ticket_day",
        ):
            schema = TOOL_MAP[tool_name]["inputSchema"]
            if not jsonschema.Draft202012Validator(schema).is_valid(arguments):
                return self._err(
                    tool_name, as_of=as_of, code="INVALID_ARGUMENT",
                    message="필수 인수와 입력 형식 또는 범위를 확인해 주세요.",
                )
        if tool_name in ("convert_jpy_krw", "plan_trip_route"):
            amounts = [row["amount_jpy"] for row in arguments.get("items", arguments.get("extra_items", []))]
            if "amount_jpy" in arguments:
                amounts.append(arguments["amount_jpy"])
            if any(not math.isfinite(value) for value in [arguments.get("card_fee_pct", 0), *amounts]):
                return self._err(
                    tool_name, as_of=as_of, code="INVALID_ARGUMENT",
                    message="엔화 금액과 카드 수수료는 유한한 숫자여야 합니다.",
                )
        if tool_name == "resolve_artist":
            return await self._resolve_artist(arguments, as_of)
        if tool_name == "get_artist_brief":
            return await self._get_artist_brief(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "get_oshi_digest":
            return await self._get_oshi_digest(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "get_event_details":
            return await self._get_event_details(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "mark_items_seen":
            return await self._mark_items_seen(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "export_calendar_ics":
            return await self._export_calendar_ics(arguments, as_of)
        if tool_name == "convert_jpy_krw":
            return await self._convert_jpy_krw(arguments, as_of)
        if tool_name == "plan_trip_route":
            return await self._plan_trip_route(arguments, as_of)
        if tool_name == "parse_jp_notice":
            return await self._parse_jp_notice(arguments, as_of)
        if tool_name == "reconcile_notices":
            return await self._reconcile_notices(arguments, as_of, binding_hash=binding_hash)
        if tool_name == "plan_ticket_day":
            return await self._plan_ticket_day(arguments, as_of)
        return self._err(
            "resolve_artist",
            as_of=as_of,
            code="INVALID_ARGUMENT",
            message="알 수 없는 도구입니다.",
        )

    # ------------------------------------------------------------------
    # Tool 1: resolve_artist
    # ------------------------------------------------------------------
    async def _resolve_artist(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        raw_query = args["query"]
        query = raw_query.strip()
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
            validate_artist_lookup_query(raw_query)
            disc = await self.ingestor.resolve_generic_artist(search_term, as_of)
        except StoreError as exc:
            return self._err(
                "resolve_artist",
                as_of=as_of,
                code=exc.code,
                message=exc.message,
                retryable=exc.retryable,
                source_status="not_queried" if exc.code == "INVALID_ARGUMENT" else "unavailable",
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
                message="아티스트 ID를 찾을 수 없습니다. 먼저 resolve_artist로 확인해 주세요.",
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

        candidates, seen_excluded = self._collect_entries(
            artist, all_items, seen_map, flt, range_from, range_until, as_of, warnings,
        )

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
    def _collect_entries(
        self,
        artist: dict[str, Any],
        all_items: list[dict[str, Any]],
        seen_map: dict[str, int],
        flt: str,
        range_from: int,
        range_until: int,
        as_of: int,
        warnings: list[str],
        *,
        digest: bool = False,
    ) -> tuple[list[tuple[tuple[int, int, str], dict[str, Any]]], int]:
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
            raw_windows = item.get("windows", [])
            win_list = [_format_window(w, as_of) for w in (raw_windows if digest else raw_windows[:3])]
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
            if digest:
                entry["action_tier"] = classify_action_tier(entry, as_of)
                entry["next_action_ko"] = next_action_ko(entry)
                entry["artist_official_name"] = _format_artist(artist)["official_name"]
                entry["windows"] = win_list[:3]
                entry["participation_signal"] = participation_signal(item, as_of)
                entry["d_day"] = compute_d_day(item, as_of)
            sort_key = compute_item_sort_key(item, read_state, as_of)
            candidates.append((sort_key, entry))

        return candidates, seen_excluded

    async def _get_oshi_digest(
        self, args: dict[str, Any], as_of: int, *, binding_hash: str | None = None
    ) -> dict[str, Any]:
        session_ref = args.get("session_ref")
        if session_ref:
            scope_hash = self.store.validate_session(session_ref, as_of, binding_hash=binding_hash)
            if not scope_hash:
                return self._err(
                    "get_oshi_digest", as_of=as_of, code="SESSION_INVALID",
                    message="세션 영수증이 유효하지 않거나 만료되었습니다.",
                )
        else:
            session_ref, scope_hash = self.store.create_session(as_of, binding_hash=binding_hash)

        period = args.get("period", "upcoming")
        flt = args.get("filter", "unseen")
        limit = args.get("limit_per_artist", 4)
        kind = args.get("kind", "all")
        only_calendar_ready = args.get("only_calendar_ready", False)
        range_from, range_until = compute_period_bounds(period, as_of)
        seen_map = self.store.get_seen_map(scope_hash)
        artists = [artist for aid in DIGEST_ARTISTS if (artist := self.store.get_artist(aid))]
        fx, *refreshes = await asyncio.gather(
            self.ingestor.get_jpy_krw_rate(as_of),
            *(self.ingestor.refresh_artist_sources(artist, as_of) for artist in artists),
        )

        entries: list[dict[str, Any]] = []
        summaries = []
        statuses: set[str] = set()
        urls = [FX_URL]
        warnings = []
        seen_excluded = 0
        for artist, refresh in zip(artists, refreshes, strict=True):
            items = self.store.get_artist_items(artist["id"])
            artist_statuses = set(refresh["statuses"])
            if any(item.get("source_mode") == "seed" for item in items):
                artist_statuses.add("seed")
            statuses.update(artist_statuses)
            warnings.extend(refresh["warnings"])
            urls.extend(artist.get("source_urls", []))
            items = [
                item for item in items
                if (kind == "all" or item["kind"] == kind)
                and (not only_calendar_ready or is_calendar_ready(item, as_of))
            ]
            candidates, excluded = self._collect_entries(
                artist, items, seen_map, flt, range_from, range_until, as_of, warnings, digest=True,
            )
            seen_excluded += excluded
            candidates.sort(key=lambda pair: (DIGEST_RANK[pair[1]["action_tier"]], pair[0]))
            selected = [entry for _, entry in candidates[:limit]]
            entries.extend(selected)
            summaries.append({
                "artist_id": artist["id"],
                "official_name": _format_artist(artist)["official_name"],
                "count": len(selected),
                "source_status": _aggregate_source_status(artist_statuses, has_seed=False),
            })

        entries.sort(key=lambda e: (DIGEST_RANK[e["action_tier"]], e["card"]["item_id"]))
        if fx[0] is None:
            warnings.insert(0, FX_WARNING)

        # Enforce total MCP serialized envelope budget (text + structuredContent <= MAX_DIGEST_ENVELOPE_BYTES)
        trimmed = False
        base_urls = list(urls)
        fx_summary = _format_fx(fx)
        while entries:
            counts_by_artist: dict[str, int] = {}
            cur_urls = list(base_urls)
            for entry in entries:
                aid = entry["card"]["artist_id"]
                counts_by_artist[aid] = counts_by_artist.get(aid, 0) + 1
                cur_urls.extend(entry["card"]["source_urls"])
                for w in entry["windows"]:
                    cur_urls.extend(w["source_urls"])
            cur_summaries = [{**s, "count": counts_by_artist.get(s["artist_id"], 0)} for s in summaries]
            cur_warnings = list(dict.fromkeys(warnings))
            probe = {
                "ok": True,
                "checked_at": utc_iso(as_of),
                "source_status": _aggregate_source_status(statuses, has_seed=False),
                "source_urls": list(dict.fromkeys(u for u in cur_urls if isinstance(u, str) and u.startswith("https://")))[:24],
                "warnings": [_clip(w, 250) for w in cur_warnings if w][:12],
                "data": {
                    "session_ref": session_ref, "as_of": utc_iso(as_of), "period": period, "filter": flt,
                    "kind": kind, "only_calendar_ready": only_calendar_ready,
                    "seen_excluded": seen_excluded, "artists": cur_summaries, "entries": entries,
                    "fx_summary": fx_summary,
                },
                "error": None,
            }
            # MCP CallToolResult serializes both text and structuredContent
            wire_bytes = len(json.dumps(probe, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) * 2
            if wire_bytes <= MAX_DIGEST_ENVELOPE_BYTES:
                break
            # Fair trim: drop lowest-priority entry from whichever artist currently holds the most entries
            max_count = max(counts_by_artist.values())
            drop_idx = len(entries) - 1
            for idx in range(len(entries) - 1, -1, -1):
                if counts_by_artist.get(entries[idx]["card"]["artist_id"], 0) == max_count:
                    drop_idx = idx
                    break
            entries.pop(drop_idx)
            trimmed = True
            if "응답 크기 제한으로 낮은 우선순위 항목이 일부 생략되었습니다." not in warnings:
                warnings.append("응답 크기 제한으로 낮은 우선순위 항목이 일부 생략되었습니다.")

        counts_by_artist = {}
        final_urls = list(base_urls)
        for entry in entries:
            aid = entry["card"]["artist_id"]
            counts_by_artist[aid] = counts_by_artist.get(aid, 0) + 1
            final_urls.extend(entry["card"]["source_urls"])
            for w in entry["windows"]:
                final_urls.extend(w["source_urls"])
        summaries = [{**s, "count": counts_by_artist.get(s["artist_id"], 0)} for s in summaries]
        if trimmed and not entries:
            warnings.append("조회 조건을 아티스트별 또는 kind 필터로 좁혀 다시 확인하세요.")

        self.store.record_presented(
            scope_hash, [(e["card"]["item_id"], e["card"]["revision"]) for e in entries], as_of,
        )
        return self._ok(
            "get_oshi_digest", as_of=as_of,
            source_status=_aggregate_source_status(statuses, has_seed=False),
            source_urls=final_urls, warnings=list(dict.fromkeys(warnings)),
            data={
                "session_ref": session_ref, "as_of": utc_iso(as_of), "period": period, "filter": flt,
                "kind": kind, "only_calendar_ready": only_calendar_ready,
                "seen_excluded": seen_excluded, "artists": summaries, "entries": entries,
                "fx_summary": fx_summary,
            },
        )

    # ------------------------------------------------------------------
    # get_event_details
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
                message="항목 ID를 찾을 수 없습니다.",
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
        warnings = ["신청 창이 20개를 초과하여 일부만 표시했습니다."] if more_windows else []
        editorial = get_verified_item_editorial(item_id)
        official_prices = editorial["pricing"]
        if official_prices:
            fx = await self.ingestor.get_jpy_krw_rate(as_of)
            editorial["pricing"] = [
                {**price, **_format_fx(fx, amount_jpy=price["amount_jpy"])} for price in official_prices
            ]
            urls.extend(price["source_url"] for price in official_prices)
            urls.append(FX_URL)
            if fx[0] is None:
                warnings.append(FX_WARNING)
        else:
            editorial["pricing"] = None
            notes = [*notes[:5], "공식 가격 미확인"]

        return self._ok(
            "get_event_details",
            as_of=as_of,
            source_status=card["source_status"],
            source_urls=urls,
            warnings=warnings,
            data={
                "card": card,
                "as_of": utc_iso(as_of),
                "windows": windows,
                "more_windows": more_windows,
                "notes": notes,
                **editorial,
                "participation_signal": participation_signal(item, as_of),
                "d_day": compute_d_day(item, as_of),
                "next_action_ko": next_action_ko({"card": card, "windows": windows}),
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
                message="항목 ID를 찾을 수 없습니다.",
            )

        window = None
        if target != "event_start":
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
                "ics_url": issued["ics_url"],
                "google_calendar_url": issued["google_calendar_url"],
                "uid": issued["uid"],
                "starts_at_utc": utc_iso(issued["starts_at_utc"]),
                "expires_at": utc_iso(issued["expires_at"]),
            },
        )

    async def _convert_jpy_krw(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        amount = args.get("amount_jpy")
        label = args.get("label")
        rows = _budget_rows(args.get("items", []))
        if amount is not None:
            rows.insert(0, {"label": label, "amount_jpy": amount, "quantity": 1})
        fx = await self.ingestor.get_jpy_krw_rate(as_of)
        budget = _build_budget(rows, int(args.get("party_size", 1)), args.get("card_fee_pct", 0), fx)
        return self._ok(
            "convert_jpy_krw", as_of=as_of, source_status=fx[2], source_urls=[FX_URL],
            warnings=[FX_WARNING] if fx[0] is None else [],
            data={
                "amount_jpy": amount,
                "label": label,
                **budget,
                "estimated_krw": _format_fx(fx, amount_jpy=amount).get("estimated_krw"),
                "note_ko": "기준 환율로 계산한 예상 금액입니다. 해외 카드 결제 및 예매 수수료가 추가될 수 있습니다.",
            },
        )

    async def _plan_trip_route(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        preset = args.get("hub_preset")
        item_id = args.get("item_id") or HUBS[preset][0]
        if preset and HUBS[preset][0] != item_id:
            return self._err(
                "plan_trip_route", as_of=as_of, code="INVALID_ARGUMENT",
                message="item_id와 hub_preset은 같은 회차를 가리켜야 합니다.",
            )
        item = self.store.get_item(item_id)
        if not item:
            return self._err(
                "plan_trip_route", as_of=as_of, code="NOT_FOUND",
                message="공식 일정 목록에서 항목 ID를 찾을 수 없습니다.",
            )
        hub = ITEM_HUBS.get(item_id)
        card = _format_card(item, as_of)
        signal = participation_signal(item, as_of)
        d_day = compute_d_day(item, as_of)
        facts, links = trip_locations(item, hub)
        timeline = trip_timeline(item)
        warnings = []
        if not links["venue_map_url"]:
            warnings.append("확인된 방문 장소가 없어 지도 검색 링크를 제공할 수 없습니다.")
        if item["kind"] == "popup":
            warnings.append("동선의 시각은 운영 첫날 기준 제안입니다. 실제 방문은 본인 예약 시간과 최종 입장 시각을 확인하세요.")

        party_size = int(args.get("party_size", 1))
        prices = get_verified_item_editorial(item_id)["pricing"] or []
        official_price = prices[0] if len(prices) == 1 and item["fact_status"] == "confirmed" else None
        rows = _budget_rows(args.get("extra_items", []))
        urls = list(card["source_urls"])
        if official_price:
            rows.insert(0, {
                "label": official_price["label"], "amount_jpy": official_price["amount_jpy"], "quantity": party_size,
            })
            urls.append(official_price["source_url"])
        elif len(prices) > 1:
            warnings.append("공식 가격에 여러 옵션이 있어 자동 합산을 보류했습니다. 선택한 가격을 추가 비용에 입력하세요.")
        else:
            warnings.append("합산할 공식 가격이 확인되지 않아 입력한 비용만 계산합니다.")
        fx = (None, None, "unavailable")
        if rows:
            fx = await self.ingestor.get_jpy_krw_rate(as_of)
            urls.append(FX_URL)
            if fx[0] is None:
                warnings.append(FX_WARNING)
        budget = _build_budget(rows, party_size, args.get("card_fee_pct", 0), fx)
        budget.update({
            "total_jpy": budget["subtotal_jpy"] if rows else None,
            "official_unit_price_jpy": official_price["amount_jpy"] if official_price else None,
            "official_price_source_url": official_price["source_url"] if official_price else None,
        })

        starts = card["starts"]["display_local"] or "시각 미확인"
        doors = card["doors"]["display_local"] or "미확인"
        share_lines = [
            f"{signal['emoji']} {signal['label_ko']} · {d_day}",
            f"🎫 {card['title']}",
            f"🗓️ 일정 {starts} / 입장 {doors}",
        ]
        if budget["per_person_krw"] is not None:
            share_lines.append(f"💴 1인 약 {budget['per_person_krw']:,}원 (반영된 비용 기준)")
        if links["venue_map_url"]:
            share_lines.append(f"📍 지도 {links['venue_map_url']}")
        source_url = _share_source_url(item.get("source_urls", []))
        if source_url:
            share_lines.append(f"🔗 공식 안내 {source_url}")

        return self._ok(
            "plan_trip_route", as_of=as_of, source_status=card["source_status"], source_urls=urls, warnings=warnings,
            data={
                "card": card, "as_of": utc_iso(as_of), "participation_signal": signal, "d_day": d_day,
                "hub_preset": hub, "hub_facts": facts, **links, "timeline": timeline,
                "checklist": trip_checklist(item["kind"], hub), "budget": budget,
                "share_card_ko": "\n".join(share_lines),
            },
        )

    async def _parse_jp_notice(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        data = parse_notice(args["text"])
        data["source_label"] = args.get("source_label")
        status = "not_queried"
        urls = []
        if data["prices"]:
            fx = await self.ingestor.get_jpy_krw_rate(as_of)
            status = fx[2]
            urls.append(FX_URL)
            for price in data["prices"]:
                price.update(_format_fx(fx, amount_jpy=price["amount_jpy"]))
            if fx[0] is None:
                data["warnings"].append(FX_WARNING)
        return self._ok(
            "parse_jp_notice", as_of=as_of, source_status=status, source_urls=urls,
            warnings=data["warnings"], data=data,
        )

    async def _reconcile_notices(
        self, args: dict[str, Any], as_of: int, *, binding_hash: str | None = None
    ) -> dict[str, Any]:
        session_ref = args.get("session_ref")
        scope_hash: str | None = None
        if session_ref:
            scope_hash = self.store.validate_session(session_ref, as_of, binding_hash=binding_hash)
            if not scope_hash:
                return self._err(
                    "reconcile_notices", as_of=as_of, code="SESSION_INVALID",
                    message="세션 영수증이 유효하지 않거나 만료되었습니다.",
                )

        artist_id = args.get("artist_id")
        artist_name: str | None = None
        official_items: list[dict[str, Any]] = []
        source_urls: list[str] = []
        source_status = "not_queried"
        if artist_id:
            artist = self.store.get_artist(artist_id)
            if not artist:
                return self._err(
                    "reconcile_notices", as_of=as_of, code="NOT_FOUND",
                    message="확인되지 않은 아티스트 ID입니다. resolve_artist로 먼저 확인하세요.",
                )
            artist_name = _format_artist(artist)["official_name"]
            official_items = self.store.get_artist_items(artist_id)
            source_urls.extend(artist.get("source_urls", []))
            for item in official_items:
                source_urls.extend(item.get("source_urls", []))
            source_status = "seed"

        data = reconcile_notices_with_db(
            notices=args["notices"],
            official_items=official_items,
            artist_name=artist_name,
            as_of=as_of,
            stay_from=args.get("stay_from"),
            stay_until=args.get("stay_until"),
        )
        if scope_hash:
            presented = [
                (v["official_item_id"], int(v["official_revision"]))
                for v in data["verdicts"]
                if v["official_item_id"] and v["official_revision"]
            ]
            if presented:
                self.store.record_presented(scope_hash, presented, as_of)

        return self._ok(
            "reconcile_notices",
            as_of=as_of,
            source_status=source_status,
            source_urls=source_urls,
            warnings=data["warnings"],
            data=data,
        )

    async def _plan_ticket_day(self, args: dict[str, Any], as_of: int) -> dict[str, Any]:
        item_id = args.get("item_id")
        official_source_url: str | None = None
        source_urls: list[str] = []
        source_status = "not_queried"
        if item_id:
            item = self.store.get_item(item_id)
            if not item:
                return self._err(
                    "plan_ticket_day", as_of=as_of, code="NOT_FOUND",
                    message="공식 일정 목록에서 항목 ID를 찾을 수 없습니다.",
                )
            source_urls.extend(item.get("source_urls", []))
            official_source_url = _share_source_url(item.get("source_urls", []))
            source_status = item.get("source_mode", "seed")

        try:
            data = plan_ticket_day_plan(
                venue_name=args["venue_name"],
                event_date=args["event_date"],
                event_title=args.get("event_title"),
                city=args.get("city"),
                station=args.get("station"),
                doors_time=args.get("doors_time"),
                start_time=args.get("start_time"),
                end_time=args.get("end_time"),
                call_time=args.get("call_time"),
                last_entry_time=args.get("last_entry_time"),
                seat_kind=args.get("seat_kind", "unknown"),
                entry_order=args.get("entry_order", "unknown"),
                limited_view=bool(args.get("limited_view", False)),
                drink_fee_required=bool(args.get("drink_fee_required", False)),
                drink_fee_jpy=args.get("drink_fee_jpy"),
                e_ticket=bool(args.get("e_ticket", False)),
                id_check=bool(args.get("id_check", False)),
                party_size=int(args.get("party_size", 1)),
                item_id=item_id,
                official_source_url=official_source_url,
            )
        except ValueError as exc:
            return self._err(
                "plan_ticket_day", as_of=as_of, code="INVALID_ARGUMENT",
                message=str(exc),
            )

        return self._ok(
            "plan_ticket_day",
            as_of=as_of,
            source_status=source_status,
            source_urls=source_urls,
            warnings=data["warnings"],
            data=data,
        )
