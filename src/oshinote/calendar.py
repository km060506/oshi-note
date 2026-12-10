"""RFC 5545 iCalendar (.ics) serialization and token issuance."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from icalendar import Calendar, Event

from oshinote.store import Store
from oshinote.timeline import KST, format_epoch, validate_calendar_target

MAX_LINK_TTL_SECONDS = 7 * 24 * 3600


def build_uid(target: str, item_id: str, window_id: str | None, domain: str) -> str:
    if target == "window_close" and window_id:
        return f"w.{window_id}@{domain}"
    if window_id:
        return f"w.{window_id}.{target}@{domain}"
    return f"e.{item_id}@{domain}"


def build_google_calendar_url(validated: dict[str, Any], uid: str) -> str:
    start = validated["starts_at_utc"]
    end = validated["ends_at_utc"]
    dates = "/".join(
        datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        for epoch in (start, end if end is not None and end > start else start)
    )
    sources = validated["source_urls"]
    details = [f"공식 출처: {sources[0]}"] if sources else []
    details.append(f"UID: {uid}")
    return "https://calendar.google.com/calendar/render?" + urlencode({
        "action": "TEMPLATE",
        "text": validated["summary"],
        "dates": dates,
        "location": validated["venue"] or "",
        "details": "\n".join(details),
    })


def build_ics_bytes(
    *,
    uid: str,
    sequence: int,
    summary: str,
    starts_at_utc: int,
    ends_at_utc: int | None,
    tzid: str,
    venue: str | None,
    source_urls: list[str],
    verified_on: str | None,
    dtstamp_utc: int,
) -> bytes:
    cal = Calendar()
    cal.add("prodid", "-//Oshi Note//J-POP Official Schedule//KO")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")

    ev = Event()
    ev.add("uid", uid)
    ev.add("sequence", sequence)
    ev.add("dtstamp", datetime.fromtimestamp(dtstamp_utc, tz=timezone.utc))
    ev.add("dtstart", datetime.fromtimestamp(starts_at_utc, tz=timezone.utc))
    if ends_at_utc is not None and ends_at_utc > starts_at_utc:
        ev.add("dtend", datetime.fromtimestamp(ends_at_utc, tz=timezone.utc))

    ev.add("summary", summary)
    if venue:
        ev.add("location", venue)

    try:
        local_tz = ZoneInfo(tzid)
    except Exception:
        local_tz = ZoneInfo("Asia/Tokyo")

    local_str = format_epoch(starts_at_utc, local_tz, "minute")
    kst_str = format_epoch(starts_at_utc, KST, "minute")
    desc_lines = [
        f"현지 시각: {local_str}",
        f"한국 시각: {kst_str}",
    ]
    if verified_on:
        desc_lines.append(f"마지막 확인일: {verified_on}")
    if source_urls:
        desc_lines.append(f"공식 출처: {source_urls[0]}")
        ev.add("url", source_urls[0])
    ev.add("description", "\n".join(desc_lines))

    cal.add_component(ev)
    return cal.to_ical()


def compute_calendar_content_hash(validated: dict[str, Any]) -> str:
    payload = {
        "summary": validated["summary"],
        "starts_at_utc": validated["starts_at_utc"],
        "ends_at_utc": validated["ends_at_utc"],
        "tzid": validated["tzid"],
        "venue": validated["venue"],
        "source_url": validated["source_urls"][0] if validated["source_urls"] else None,
    }
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def issue_calendar_url(
    *,
    store: Store,
    item: dict[str, Any],
    window: dict[str, Any] | None,
    revision: int,
    target: str,
    as_of: int,
    public_base_url: str,
    uid_domain: str,
) -> dict[str, Any]:
    validated = validate_calendar_target(
        item=item,
        window=window,
        requested_revision=revision,
        target=target,
        as_of=as_of,
    )
    window_id = window["id"] if target != "event_start" and window else None
    uid = build_uid(target, item["id"], window_id, uid_domain)
    content_hash = compute_calendar_content_hash(validated)
    starts_at_utc = int(validated["starts_at_utc"])
    expires_at = min(as_of + MAX_LINK_TTL_SECONDS, starts_at_utc)

    raw_token, _sequence = store.issue_calendar_link(
        item_id=item["id"],
        window_id=window_id,
        target=target,
        revision=revision,
        uid=uid,
        starts_at_utc=starts_at_utc,
        content_hash=content_hash,
        now=as_of,
        expires_at=expires_at,
    )
    base = public_base_url.rstrip("/")
    ics_url = f"{base}/calendar/{raw_token}.ics"
    return {
        "item_id": item["id"],
        "revision": revision,
        "target": target,
        "window_id": window_id,
        "url": ics_url,
        "ics_url": ics_url,
        "google_calendar_url": build_google_calendar_url(validated, uid),
        "uid": uid,
        "starts_at_utc": starts_at_utc,
        "expires_at": expires_at,
    }


def render_calendar_for_token(
    *,
    store: Store,
    raw_token: str,
    as_of: int,
) -> tuple[int, bytes | None, str | None]:
    """Re-verify token against live DB revision/cancellation/expiry on every GET/HEAD.

    Returns (http_status, ics_bytes_or_none, error_message_or_none).
    404 = unknown token, 410 = expired / superseded / cancelled / target reached, 200 = valid ICS.
    """
    link = store.lookup_calendar_link(raw_token)
    if not link:
        return 404, None, "존재하지 않는 캘린더 링크입니다."
    if as_of >= int(link["expires_at"]):
        return 410, None, "만료된 캘린더 링크입니다."

    item = store.get_item(link["item_id"])
    if not item:
        return 410, None, "삭제되었거나 유효하지 않은 항목입니다."

    window = None
    if link["target"] != "event_start" and link["window_id"]:
        for w in item.get("windows", []):
            if w["id"] == link["window_id"]:
                window = w
                break

    try:
        validated = validate_calendar_target(
            item=item,
            window=window,
            requested_revision=int(link["revision"]),
            target=link["target"],
            as_of=as_of,
        )
    except Exception as exc:
        return 410, None, f"일정이 변경되었거나 만료되었습니다({exc}). 최신 내용을 다시 확인해 재발급해 주세요."

    ics_bytes = build_ics_bytes(
        uid=link["uid"],
        sequence=int(link.get("sequence") or 0),
        summary=validated["summary"],
        starts_at_utc=int(validated["starts_at_utc"]),
        ends_at_utc=validated["ends_at_utc"],
        tzid=validated["tzid"],
        venue=validated["venue"],
        source_urls=validated["source_urls"],
        verified_on=validated["verified_on"],
        dtstamp_utc=as_of,
    )
    return 200, ics_bytes, None
