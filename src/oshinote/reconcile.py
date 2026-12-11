"""Deterministic multi-notice reconciliation and official DB schedule merger."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from typing import Any

from oshinote.editorial import participation_signal
from oshinote.notice import parse_notice
from oshinote.timeline import JST, compute_d_day, compute_event_status, compute_window_status, format_epoch

_CORRECTION_RE = re.compile(r"訂正|変更|お詫び|修正|時刻変更|時間変更|정정|시간\s*변경")
_URL_RE = re.compile(r"https?://\S+", re.I)

KIND_EMOJI = {
    "concert": "🎤",
    "broadcast": "📺",
    "video": "🎬",
    "popup": "🛍️",
    "campaign": "🎁",
    "store_notice": "📦",
    "release": "💿",
    "notice": "📢",
    "attached_notice": "📎",
}


def _mmdd(date_str: str | None) -> str | None:
    if not date_str:
        return None
    if len(date_str) == 10 and date_str[4] == "-" and date_str[7] == "-":
        return date_str[5:10]
    if len(date_str) == 5 and date_str[2] == "-":
        return date_str
    return None


def _time_to_min(clock: str | None) -> int | None:
    if not clock or len(clock) != 5 or clock[2] != ":":
        return None
    try:
        hh, mm = int(clock[:2]), int(clock[3:])
    except ValueError:
        return None
    if not (0 <= hh <= 24 and 0 <= mm <= 59):
        return None
    return hh * 60 + mm


def _item_local_date(item: dict[str, Any]) -> str | None:
    if item.get("start_at") is not None:
        return datetime.fromtimestamp(int(item["start_at"]), JST).strftime("%Y-%m-%d")
    if item.get("date_local"):
        return str(item["date_local"])
    if item.get("published_at") is not None:
        return datetime.fromtimestamp(int(item["published_at"]), JST).strftime("%Y-%m-%d")
    return None


def _item_local_clock(epoch: int | None) -> str | None:
    if epoch is None:
        return None
    return datetime.fromtimestamp(int(epoch), JST).strftime("%H:%M")


def _in_stay_window(day: str | None, stay_from: str | None, stay_until: str | None) -> bool | None:
    if not day or len(day) != 10 or (not stay_from and not stay_until):
        return None
    if stay_from and day < stay_from:
        return False
    if stay_until and day > stay_until:
        return False
    return True


def _clean_snippet(text: str, limit: int = 120) -> str:
    cleaned = _URL_RE.sub("", unicodedata.normalize("NFKC", text))
    first = next((ln.strip() for ln in cleaned.splitlines() if ln.strip()), "")
    if len(first) <= limit:
        return first
    return first[: limit - 1] + "…"


def reconcile_notices_with_db(
    *,
    notices: list[dict[str, Any]],
    official_items: list[dict[str, Any]],
    artist_name: str | None,
    as_of: int,
    stay_from: str | None = None,
    stay_until: str | None = None,
) -> dict[str, Any]:
    """Reconcile 1..5 attached notices against each other and official DB items (0 outbound calls)."""
    warnings: list[str] = [
        "첨부 공지는 서버 내부에서 분석했습니다. 공식 DB와 어긋나는 정정 주장이 있으면 틀린 시각 저장을 막기 위해 캘린더 발급을 보류합니다."
    ]
    parsed_docs: list[dict[str, Any]] = []
    for idx, doc in enumerate(notices, start=1):
        ref = doc.get("ref") or f"N{idx}"
        label = doc.get("source_label") or f"첨부 {idx}"
        raw_text = unicodedata.normalize("NFKC", doc["text"])
        parsed = parse_notice(raw_text)
        has_correction = bool(_CORRECTION_RE.search(raw_text))
        dt = parsed["dates_and_times"]
        primary_date = dt["dates"][0] if dt["dates"] else None
        primary_doors = dt["doors"][0] if dt["doors"] else None
        primary_start = dt["starts"][0] if dt["starts"] else None
        parsed_docs.append({
            "ref": ref,
            "source_label": label,
            "origin": doc.get("origin") or "unknown",
            "posted_at": doc.get("posted_at"),
            "snippet": _clean_snippet(raw_text, 90),
            "has_correction": has_correction,
            "dates": dt["dates"],
            "primary_date": primary_date,
            "doors": dt["doors"],
            "starts": dt["starts"],
            "primary_doors": primary_doors,
            "primary_start": primary_start,
            "application_windows": dt["application_windows"],
            "glossary_hits": parsed["glossary_hits"],
            "participation_signal": parsed["participation_signal"],
            "signal_reason_ko": parsed["signal_reason_ko"],
            "warnings": parsed["warnings"],
        })

    # Index official DB items by date (YYYY-MM-DD and MM-DD)
    official_by_full: dict[str, list[dict[str, Any]]] = {}
    official_by_mmdd: dict[str, list[dict[str, Any]]] = {}
    for item in official_items:
        day = _item_local_date(item)
        if not day:
            continue
        official_by_full.setdefault(day, []).append(item)
        mmdd = _mmdd(day)
        if mmdd:
            official_by_mmdd.setdefault(mmdd, []).append(item)

    verdicts: list[dict[str, Any]] = []
    matched_item_ids: set[str] = set()
    unified: list[dict[str, Any]] = []
    out_of_stay: list[dict[str, Any]] = []
    calendar_hold_reasons: list[str] = []

    # 1. Cross-check each attached notice against official DB and other notices
    for doc in parsed_docs:
        pdate = doc["primary_date"]
        candidates: list[dict[str, Any]] = []
        if pdate and len(pdate) == 10:
            candidates = official_by_full.get(pdate, [])
        elif pdate and len(pdate) == 5:
            candidates = official_by_mmdd.get(pdate, [])

        # Narrow candidates if multiple items share the same date
        matched_item: dict[str, Any] | None = None
        if len(candidates) == 1:
            matched_item = candidates[0]
        elif len(candidates) > 1:
            # Prefer concert/popup/broadcast with matching start/doors clock
            for cand in candidates:
                c_start = _item_local_clock(cand.get("start_at"))
                c_doors = _item_local_clock(cand.get("doors_at"))
                if (doc["primary_start"] and c_start == doc["primary_start"]) or (
                    doc["primary_doors"] and c_doors == doc["primary_doors"]
                ):
                    matched_item = cand
                    break
            if matched_item is None:
                matched_item = next((c for c in candidates if c["kind"] in ("concert", "popup", "broadcast")), candidates[0])

        # Also check notice-to-notice conflicts on the same date
        peer_conflicts: list[str] = []
        for other in parsed_docs:
            if other["ref"] == doc["ref"]:
                continue
            if pdate and other["primary_date"] and _mmdd(pdate) == _mmdd(other["primary_date"]):
                if doc["primary_start"] and other["primary_start"] and doc["primary_start"] != other["primary_start"]:
                    peer_conflicts.append(
                        f"{other['ref']}({other['source_label']}) 개연 {other['primary_start']} vs {doc['ref']} 개연 {doc['primary_start']}"
                    )
                if doc["primary_doors"] and other["primary_doors"] and doc["primary_doors"] != other["primary_doors"]:
                    peer_conflicts.append(
                        f"{other['ref']}({other['source_label']}) 입장 {other['primary_doors']} vs {doc['ref']} 입장 {doc['primary_doors']}"
                    )

        if matched_item is not None:
            matched_item_ids.add(matched_item["id"])
            db_start = _item_local_clock(matched_item.get("start_at"))
            db_doors = _item_local_clock(matched_item.get("doors_at"))
            db_date = _item_local_date(matched_item)
            db_status = compute_event_status(matched_item, as_of)
            win_statuses = [compute_window_status(w, as_of)[0] for w in matched_item.get("windows", [])]

            diffs: list[str] = []
            if doc["primary_doors"] and db_doors and doc["primary_doors"] != db_doors:
                diffs.append(f"입장: 첨부 {doc['primary_doors']} vs 검수DB {db_doors}")
            if doc["primary_start"] and db_start and doc["primary_start"] != db_start:
                diffs.append(f"개연: 첨부 {doc['primary_start']} vs 검수DB {db_start}")

            calendar_hold = False
            manual_copy = None
            if diffs and doc["has_correction"]:
                verdict_code = "corrected_newer_than_db"
                calendar_hold = True
                manual_copy = f"{db_date or pdate} 개연 {doc['primary_start'] or db_start or '미확인'} / {matched_item['title']}"
                summary_ko = (
                    f"정정 표기가 있는 {doc['source_label']}이(가) 검수 기록({matched_item.get('verified_on') or '기준일 미확인'})보다 최신일 수 있습니다. "
                    "틀린 구 시각을 캘린더에 저장하지 않도록 캘린더 발급을 보류했습니다."
                )
                calendar_hold_reasons.append(f"{doc['ref']}: 정정 시각({', '.join(diffs)})으로 캘린더 발급 보류")
            elif diffs or peer_conflicts:
                verdict_code = "genuine_conflict"
                calendar_hold = True
                summary_ko = "공지 간 또는 검수 DB와 시각이 다릅니다. 공식 원문에서 최신 시각을 확인하기 전까지 캘린더 발급을 보류합니다."
                calendar_hold_reasons.append(f"{doc['ref']}: 시각 불일치({', '.join(diffs or peer_conflicts)})로 캘린더 발급 보류")
            elif (db_status == "ended" or (win_statuses and all(s in ("closed", "sold_out", "cancelled") for s in win_statuses))) and doc["participation_signal"] != "red":
                verdict_code = "db_newer"
                summary_ko = "첨부 공지보다 공식 검수 DB 상태가 최신입니다. 해당 접수 창 또는 일정이 이미 종료되었습니다."
            else:
                verdict_code = "matched_official"
                summary_ko = "공식 검수 DB 회차와 일치합니다. 중복을 합치고 공식 원문·캘린더 검증 경로를 연결했습니다."

            verdicts.append({
                "ref": doc["ref"],
                "source_label": doc["source_label"],
                "verdict": verdict_code,
                "calendar_hold": calendar_hold,
                "diffs": (diffs + peer_conflicts)[:6],
                "official_item_id": matched_item["id"],
                "official_revision": int(matched_item["revision"]),
                "official_verified_on": matched_item.get("verified_on"),
                "official_source_url": (matched_item.get("source_urls") or [None])[0],
                "manual_copy_text": manual_copy,
                "summary_ko": summary_ko,
            })
        else:
            verdict_code = "genuine_conflict" if peer_conflicts else "merged_new"
            calendar_hold = True
            summary_ko = (
                "첨부 공지끼리 시각이 충돌합니다. 원문에서 최신 공지를 확인하세요."
                if peer_conflicts
                else "공식 DB에 없는 새 X 공지입니다. 통합 스케줄에 반영했으며, 캘린더는 검수 공식 회차만 발급하므로 수동 등록용 텍스트를 제공합니다."
            )
            manual_copy = (
                f"{pdate or '날짜 미확인'} {doc['primary_start'] or doc['primary_doors'] or ''} / {doc['source_label']} ({doc['snippet']})"
            ).strip()
            verdicts.append({
                "ref": doc["ref"],
                "source_label": doc["source_label"],
                "verdict": verdict_code,
                "calendar_hold": calendar_hold,
                "diffs": peer_conflicts[:6],
                "official_item_id": None,
                "official_revision": None,
                "official_verified_on": None,
                "official_source_url": None,
                "manual_copy_text": manual_copy,
                "summary_ko": summary_ko,
            })

            entry = {
                "source_tier": "attached_notice",
                "kind": "attached_notice",
                "date": pdate or "미확인",
                "time_local": doc["primary_start"] or doc["primary_doors"],
                "doors_local": doc["primary_doors"],
                "title": f"[{doc['source_label']}] {doc['snippet']}",
                "status_signal": doc["participation_signal"],
                "d_day": "첨부 공지",
                "item_id": None,
                "source_url": None,
                "note_ko": "공식 DB 미등록 첨부 공지(원문 대조 필요)",
            }
            stay_ok = _in_stay_window(pdate, stay_from, stay_until)
            if stay_ok is False:
                out_of_stay.append({
                    "title": entry["title"],
                    "date": entry["date"],
                    "reason_ko": f"체류 기간({stay_from or ''}~{stay_until or ''}) 밖 일정입니다.",
                })
            else:
                unified.append(entry)

    # 2. Merge official DB items (radio, TV, YouTube, concerts, popups, releases, store)
    for item in official_items:
        ev_status = compute_event_status(item, as_of)
        if ev_status == "ended" and item["id"] not in matched_item_ids:
            continue
        day = _item_local_date(item) or "미확인"
        sig = participation_signal(item, as_of)
        d_day = compute_d_day(item, as_of)
        start_clock = _item_local_clock(item.get("start_at"))
        doors_clock = _item_local_clock(item.get("doors_at"))
        is_matched = item["id"] in matched_item_ids
        entry = {
            "source_tier": "official_matched" if is_matched else "official_db",
            "kind": item["kind"],
            "date": day,
            "time_local": start_clock,
            "doors_local": doors_clock,
            "title": item["title"],
            "status_signal": sig["level"],
            "d_day": d_day,
            "item_id": item["id"],
            "source_url": (item.get("source_urls") or [None])[0],
            "note_ko": "첨부 공지와 대조 완료(중복 통합)" if is_matched else sig["reason_ko"],
        }
        stay_ok = _in_stay_window(day, stay_from, stay_until)
        if stay_ok is False and not is_matched:
            out_of_stay.append({
                "title": entry["title"],
                "date": entry["date"],
                "reason_ko": f"체류 기간({stay_from or ''}~{stay_until or ''}) 밖 일정입니다.",
            })
        else:
            unified.append(entry)

    # Sort unified schedule chronologically (known YYYY-MM-DD first, then MM-DD, then unknown)
    def _sort_key(row: dict[str, Any]) -> tuple[int, str, str]:
        d = row["date"]
        if len(d) == 10 and d[4] == "-":
            bucket = 0
        elif len(d) == 5 and d[2] == "-":
            bucket = 1
        else:
            bucket = 2
        return (bucket, d, row["time_local"] or "99:99")

    unified.sort(key=_sort_key)

    # 3. Detect same-date overlapping time windows among unified items
    schedule_conflicts: list[dict[str, Any]] = []
    for i in range(len(unified)):
        a = unified[i]
        a_min = _time_to_min(a["time_local"])
        if len(a["date"]) != 10 or a_min is None:
            continue
        for j in range(i + 1, len(unified)):
            b = unified[j]
            if b["date"] != a["date"]:
                continue
            b_min = _time_to_min(b["time_local"])
            if b_min is None:
                continue
            # Assume standard 2h block if end time unknown; flag overlap when starts are within 120 min
            if abs(a_min - b_min) < 120:
                schedule_conflicts.append({
                    "date": a["date"],
                    "item_a": f"{a['title']} ({a['time_local']})",
                    "item_b": f"{b['title']} ({b['time_local']})",
                    "reason_ko": f"같은 날({a['date']}) {a['time_local']}와 {b['time_local']}로 2시간 이내 일정이 겹칩니다. 동시 참석 가능 여부를 확인하세요.",
                })

    # 4. Build shareable KakaoTalk / fandom summary card
    header_target = artist_name or "J-POP 첨부 공지"
    card_lines = [
        f"📅 {header_target} 통합 스케줄 총정리 (공식 DB + 첨부 {len(parsed_docs)}건)",
    ]
    if stay_from or stay_until:
        card_lines.append(f"✈️ 적용 기간: {stay_from or '시작 미지정'} ~ {stay_until or '종료 미지정'}")
    alert_verdicts = [v for v in verdicts if v["verdict"] in ("corrected_newer_than_db", "genuine_conflict", "db_newer")]
    if alert_verdicts:
        card_lines.append("")
        card_lines.append("🚨 확인 필요 (정정·충돌·종료)")
        for v in alert_verdicts[:4]:
            detail = f" ({', '.join(v['diffs'])})" if v["diffs"] else ""
            card_lines.append(f"- [{v['source_label']}] {v['summary_ko']}{detail}")
    if schedule_conflicts:
        card_lines.append("")
        card_lines.append("⚠️ 시간 겹침 주의")
        for c in schedule_conflicts[:3]:
            card_lines.append(f"- {c['date']}: {c['item_a']} ↔ {c['item_b']}")
    card_lines.append("")
    card_lines.append("🗓️ 날짜순 통합 일정 (라디오·TV·유튜브·공연·X 공지)")
    for row in unified[:10]:
        emoji = KIND_EMOJI.get(row["kind"], "•")
        sig_emoji = {"green": "🟢", "yellow": "🟡", "red": "🔴"}.get(row["status_signal"], "🟡")
        tm = f" {row['time_local']}" if row["time_local"] else ""
        tag = "📎첨부" if row["source_tier"] == "attached_notice" else "✅공식"
        card_lines.append(f"- {row['date']}{tm} {emoji} {row['title']} [{sig_emoji} {tag}]")
    if len(unified) > 10:
        card_lines.append(f"  …외 {len(unified) - 10}건")
    card_lines.append("※ 첨부 공지의 공식성·최신 변경은 원문에서 최종 확인하세요.")

    all_glossary: list[dict[str, str]] = []
    seen_terms: set[str] = set()
    for doc in parsed_docs:
        for hit in doc["glossary_hits"]:
            if hit["term"] not in seen_terms:
                seen_terms.add(hit["term"])
                all_glossary.append(hit)

    return {
        "artist_name": artist_name,
        "attached_count": len(parsed_docs),
        "official_merged_count": sum(1 for row in unified if row["source_tier"] != "attached_notice"),
        "verdicts": verdicts,
        "schedule_conflicts": schedule_conflicts[:10],
        "out_of_stay": out_of_stay[:15],
        "unified_schedule": unified[:20],
        "glossary_hits": all_glossary[:15],
        "calendar_hold_reasons": calendar_hold_reasons[:6],
        "share_card_ko": "\n".join(card_lines),
        "warnings": list(dict.fromkeys(warnings)),
    }
