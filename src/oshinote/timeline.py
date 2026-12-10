"""Timeline calculations, artist query classification, diffs, and calendar validation."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")
JST = ZoneInfo("Asia/Tokyo")

NON_MUSIC_KEYWORDS = (
    "잡지",
    "과월호",
    "등번호",
    "유니폼",
    "배번",
    "매거진",
    "magazine",
    "jersey",
)

MUSIC_KEYWORDS = (
    "밴드",
    "가수",
    "아티스트",
    "노래",
    "곡",
    "공연",
    "콘서트",
    "투어",
    "팝업",
    "앨범",
    "유튜브",
    "방송",
    "신곡",
    "티켓",
    "추첨",
    "팬클럽",
    "라이브",
    "주제가",
    "band",
    "music",
    "concert",
    "tour",
    "live",
)


def utc_iso(epoch: int | None) -> str | None:
    if epoch is None:
        return None
    return datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _safe_zone(tzid: str | None) -> ZoneInfo:
    if tzid:
        try:
            return ZoneInfo(tzid)
        except Exception:
            pass
    return JST


def format_epoch(epoch: int, tz: ZoneInfo, precision: str) -> str:
    dt = datetime.fromtimestamp(epoch, tz=tz)
    if precision == "second":
        return dt.strftime("%Y-%m-%d %H:%M:%S %Z")
    if precision == "minute":
        return dt.strftime("%Y-%m-%d %H:%M %Z")
    return dt.strftime("%Y-%m-%d")


def make_stamp(
    *,
    epoch: int | None = None,
    date_local: str | None = None,
    tzid: str | None = None,
    precision: str = "unknown",
    timezone_basis: str = "unknown",
) -> dict[str, Any]:
    if epoch is not None and precision in ("minute", "second"):
        local_tz = _safe_zone(tzid)
        dt_local = datetime.fromtimestamp(epoch, tz=local_tz)
        return {
            "utc": utc_iso(epoch),
            "local_date": dt_local.strftime("%Y-%m-%d"),
            "display_local": format_epoch(epoch, local_tz, precision),
            "display_kst": format_epoch(epoch, KST, precision),
            "tzid": tzid or "Asia/Tokyo",
            "precision": precision,
            "timezone_basis": timezone_basis,
        }
    if date_local:
        return {
            "utc": None,
            "local_date": date_local,
            "display_local": date_local,
            "display_kst": date_local,
            "tzid": tzid,
            "precision": "date",
            "timezone_basis": timezone_basis,
        }
    return {
        "utc": None,
        "local_date": None,
        "display_local": None,
        "display_kst": None,
        "tzid": tzid,
        "precision": "unknown",
        "timezone_basis": "unknown",
    }


def compute_event_status(item: dict[str, Any], as_of: int) -> str:
    if item.get("fact_status") == "cancelled":
        return "cancelled"
    start_at = item.get("start_at")
    end_at = item.get("end_at")
    date_local = item.get("date_local")
    tz = _safe_zone(item.get("tzid"))

    if start_at is not None:
        if end_at is not None:
            if as_of < start_at:
                return "scheduled"
            if start_at <= as_of < end_at:
                return "ongoing"
            return "ended"
        if as_of < start_at:
            return "scheduled"
        return "unknown"

    if date_local:
        try:
            d = datetime.strptime(date_local, "%Y-%m-%d").date()
            today_local = datetime.fromtimestamp(as_of, tz=tz).date()
            if today_local < d:
                return "scheduled"
            if today_local == d:
                return "ongoing"
            return "ended"
        except ValueError:
            return "unknown"

    return "unknown"


def compute_d_day(item: dict[str, Any], as_of: int) -> str:
    status = compute_event_status(item, as_of)
    if status == "ended":
        return "종료됨"
    if status == "cancelled":
        return "취소됨"
    tz = _safe_zone(item.get("tzid"))
    start = item.get("start_at")
    raw_date = item.get("date_local")
    if start is None and not raw_date:
        return "일정 미확인"
    try:
        day = datetime.fromtimestamp(start, tz).date() if start is not None else date.fromisoformat(raw_date)
    except ValueError:
        return "일정 미확인"
    remaining = (day - datetime.fromtimestamp(as_of, tz).date()).days
    if remaining > 0:
        return f"D-{remaining}"
    if remaining == 0:
        return "D-Day"
    return f"D+{-remaining}"


def is_calendar_ready(item: dict[str, Any], as_of: int, *, event_only: bool = False) -> bool:
    targets = [("event_start", None)]
    if not event_only:
        targets.extend(("window_close", window) for window in item.get("windows", []))
    for target, window in targets:
        try:
            validate_calendar_target(
                item=item, window=window, requested_revision=item["revision"], target=target, as_of=as_of,
            )
        except CalendarValidationError:
            continue
        return True
    return False


def compute_window_status(win: dict[str, Any], as_of: int) -> tuple[str, str]:
    """Return (status, availability) for a ticket/campaign window at as_of."""
    reported = win.get("reported_status")
    if reported == "cancelled":
        return "cancelled", "unknown"
    if reported == "sold_out":
        return "sold_out", "sold_out"

    open_at = win.get("open_at")
    close_excl = win.get("close_exclusive_at")
    end_rule = win.get("end_rule", "unknown")

    if close_excl is not None and as_of >= close_excl:
        return "closed", "unknown"
    if reported == "closed":
        return "closed", "unknown"
    if open_at is not None and as_of < open_at:
        return "not_started", "unknown"
    if end_rule == "until_capacity":
        return "capacity_unknown", "unknown"
    if end_rule == "fixed" and close_excl is not None:
        if open_at is None or as_of >= open_at:
            return "in_window", "unknown"
    return "unverified", "unknown"


def compute_period_bounds(period: str, as_of: int) -> tuple[int, int]:
    dt_kst = datetime.fromtimestamp(as_of, tz=KST)
    if period == "week":
        start = dt_kst.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=7)
        return int(start.astimezone(timezone.utc).timestamp()), int(
            end.astimezone(timezone.utc).timestamp()
        )
    if period == "upcoming":
        end_dt = datetime.fromtimestamp(as_of, tz=timezone.utc) + timedelta(days=365)
        return as_of, int(end_dt.timestamp())
    # recent: [as_of - 30d, as_of)
    start_dt = datetime.fromtimestamp(as_of, tz=timezone.utc) - timedelta(days=30)
    return int(start_dt.timestamp()), as_of


def _date_local_bounds(date_local: str | None, tzid: str | None) -> tuple[int | None, int | None]:
    if not date_local:
        return None, None
    try:
        tz = _safe_zone(tzid)
        d = datetime.strptime(date_local, "%Y-%m-%d").replace(tzinfo=tz)
        start = int(d.astimezone(timezone.utc).timestamp())
        end = int((d + timedelta(days=1)).astimezone(timezone.utc).timestamp())
        return start, end
    except ValueError:
        return None, None


def _overlaps(a_start: int | None, a_end: int | None, r_from: int, r_until: int) -> bool:
    if a_start is None and a_end is None:
        return False
    s = a_start if a_start is not None else a_end
    e = a_end if a_end is not None else (s + 1 if s is not None else None)
    assert s is not None and e is not None
    if e <= s:
        e = s + 1
    return s < r_until and e > r_from


def item_in_range(
    item: dict[str, Any], range_from: int, range_until: int, as_of: int
) -> bool:
    # Check published_at / published_date_local
    if _overlaps(item.get("published_at"), None, range_from, range_until):
        return True
    p_start, p_end = _date_local_bounds(
        item.get("published_date_local"), item.get("published_tzid") or item.get("tzid")
    )
    if _overlaps(p_start, p_end, range_from, range_until):
        return True

    # Check event start/end or date_local
    if _overlaps(item.get("start_at"), item.get("end_at"), range_from, range_until):
        return True
    d_start, d_end = _date_local_bounds(item.get("date_local"), item.get("tzid"))
    if _overlaps(d_start, d_end, range_from, range_until):
        return True

    # Ongoing event at as_of
    if compute_event_status(item, as_of) == "ongoing":
        return True

    # Check linked windows (even if event is >1y away, include if window boundary is in range or active)
    for w in item.get("windows", []):
        w_status, _ = compute_window_status(w, as_of)
        if w_status in ("in_window", "capacity_unknown") and (
            range_from <= as_of < range_until or range_until >= as_of
        ):
            return True
        if _overlaps(w.get("open_at"), w.get("close_exclusive_at"), range_from, range_until):
            return True
        if _overlaps(w.get("close_display_at"), None, range_from, range_until):
            return True
        if _overlaps(w.get("result_at"), None, range_from, range_until):
            return True

    return False


def compute_item_sort_key(
    item: dict[str, Any], read_state: str, as_of: int
) -> tuple[int, int, str]:
    """Sort: active deadline / imminent event -> changed -> latest published -> item_id."""
    active_deadlines = []
    for w in item.get("windows", []):
        st, _ = compute_window_status(w, as_of)
        if st == "in_window" and w.get("close_exclusive_at"):
            active_deadlines.append(int(w["close_exclusive_at"]))
    if active_deadlines:
        return (0, min(active_deadlines), item["id"])

    ev_status = compute_event_status(item, as_of)
    if ev_status in ("ongoing", "scheduled"):
        ref_t = item.get("start_at")
        if ref_t is None and item.get("date_local"):
            ref_t, _ = _date_local_bounds(item.get("date_local"), item.get("tzid"))
        if ref_t is not None:
            return (1, int(ref_t), item["id"])

    if read_state == "changed":
        return (2, -int(item.get("updated_at") or 0), item["id"])

    pub = item.get("published_at")
    if pub is None and item.get("published_date_local"):
        pub, _ = _date_local_bounds(
            item.get("published_date_local"), item.get("published_tzid") or item.get("tzid")
        )
    return (3, -int(pub or 0), item["id"])


def _fmt_fact_val(key: str, val: Any, tzid: str | None) -> str | None:
    if val is None:
        return None
    if key in ("start_at", "end_at", "doors_at", "published_at", "open_at", "close_display_at", "result_at"):
        if isinstance(val, int):
            return format_epoch(val, _safe_zone(tzid), "minute")
    return str(val)


def compute_diff(
    old_facts: dict[str, Any] | None,
    new_facts: dict[str, Any] | None,
    tzid: str | None,
) -> list[dict[str, Any]]:
    if not old_facts or not new_facts:
        return []
    diffs: list[dict[str, Any]] = []
    scalar_fields = (
        ("title", "제목"),
        ("fact_status", "공지 상태"),
        ("date_local", "날짜"),
        ("doors_at", "입장 시각"),
        ("start_at", "시작/개연 시각"),
        ("end_at", "종료 시각"),
        ("venue", "장소"),
        ("tzid", "시간대"),
        ("timezone_basis", "시간대 근거"),
    )
    eff_tz = new_facts.get("tzid") or old_facts.get("tzid") or tzid
    for key, label in scalar_fields:
        before = old_facts.get(key)
        after = new_facts.get(key)
        if before != after:
            diffs.append(
                {
                    "field": label,
                    "before": _fmt_fact_val(key, before, eff_tz),
                    "after": _fmt_fact_val(key, after, eff_tz),
                }
            )

    old_wins = {w["id"]: w for w in old_facts.get("windows", [])}
    new_wins = {w["id"]: w for w in new_facts.get("windows", [])}
    for wid in sorted(set(old_wins) | set(new_wins)):
        ow = old_wins.get(wid)
        nw = new_wins.get(wid)
        if ow is None and nw is not None:
            diffs.append({"field": f"신청창({wid})", "before": None, "after": nw.get("provider")})
            continue
        if nw is None and ow is not None:
            diffs.append({"field": f"신청창({wid})", "before": ow.get("provider"), "after": None})
            continue
        assert ow is not None and nw is not None
        wtz = nw.get("tzid") or ow.get("tzid") or eff_tz
        for wkey, wlabel in (
            ("close_display_at", "마감 시각"),
            ("open_at", "접수 시작"),
            ("result_at", "당첨 발표"),
            ("eligibility", "응모 자격"),
            ("reported_status", "접수 상태"),
        ):
            if ow.get(wkey) != nw.get(wkey):
                diffs.append(
                    {
                        "field": f"신청창({wid}).{wlabel}",
                        "before": _fmt_fact_val(wkey, ow.get(wkey), wtz),
                        "after": _fmt_fact_val(wkey, nw.get(wkey), wtz),
                    }
                )
    return diffs[:8]


def classify_query_context(query: str, explicit_context: str) -> str:
    """Return 'non_music', 'music', or 'unspecified'."""
    if explicit_context in ("music", "non_music"):
        return explicit_context
    q = query.casefold()
    if any(kw in q for kw in NON_MUSIC_KEYWORDS):
        return "non_music"
    if any(kw in q for kw in MUSIC_KEYWORDS):
        return "music"
    return "unspecified"


def strip_music_hints(query: str) -> str:
    """Strip common Korean/English music context words around an artist alias."""
    import re

    cleaned = query.strip()
    for token in ("밴드", "가수", "아티스트", "그룹", "band", "artist"):
        cleaned = re.sub(rf"(^|\s){re.escape(token)}(\s|$)", " ", cleaned, flags=re.IGNORECASE)
    return " ".join(cleaned.split())


class CalendarValidationError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def validate_calendar_target(
    *,
    item: dict[str, Any],
    window: dict[str, Any] | None,
    requested_revision: int,
    target: str,
    as_of: int,
) -> dict[str, Any]:
    """Validate whether an item/window is eligible for RFC 5545 ICS issuance.

    Priority order:
      1. REVISION_CHANGED
      2. TARGET_CANCELLED
      3. TARGET_CLOSED
      4. TARGET_UNCONFIRMED
      5. TARGET_REACHED
    """
    if int(item["revision"]) != int(requested_revision):
        raise CalendarValidationError(
            "REVISION_CHANGED",
            f"항목({item['id']})이 최신 판본(r{item['revision']})으로 변경되었습니다. 최신 내용을 다시 확인해 주세요.",
        )

    if target == "event_start":
        if item.get("fact_status") == "cancelled":
            raise CalendarValidationError(
                "TARGET_CANCELLED",
                "취소된 회차는 캘린더 일정을 발급할 수 없습니다.",
            )
        ev_status = compute_event_status(item, as_of)
        if ev_status == "ended":
            raise CalendarValidationError(
                "TARGET_CLOSED",
                "이미 종료된 회차는 캘린더 일정을 발급할 수 없습니다.",
            )
        if item.get("fact_status") in ("unverified", "conflict"):
            raise CalendarValidationError(
                "TARGET_UNCONFIRMED",
                "공식 원문이 미확인되었거나 출처 간 충돌이 있어 캘린더 발급을 보류합니다.",
            )
        if item.get("precision") not in ("minute", "second") or item.get("start_at") is None:
            raise CalendarValidationError(
                "TARGET_UNCONFIRMED",
                "개연 시각(시·분)이 공식 원문에서 확인되지 않은 날짜 단위 일정은 발급할 수 없습니다.",
            )
        if item.get("timezone_basis") not in ("explicit", "venue_local"):
            raise CalendarValidationError(
                "TARGET_UNCONFIRMED",
                "시간대가 추정 또는 불명확한 일정은 캘린더 발급을 보류합니다.",
            )
        start_utc = int(item["start_at"])
        if as_of >= start_utc:
            raise CalendarValidationError(
                "TARGET_REACHED",
                "이미 시작 시각에 도달한 회차는 캘린더 일정을 발급할 수 없습니다.",
            )
        return {
            "starts_at_utc": start_utc,
            "ends_at_utc": int(item["end_at"]) if item.get("end_at") else None,
            "tzid": item.get("tzid") or "Asia/Tokyo",
            "summary": item["title"],
            "venue": item.get("venue"),
            "source_urls": item.get("source_urls", []),
            "verified_on": item.get("verified_on"),
        }

    if window is None:
        raise CalendarValidationError(
            "NOT_FOUND", "지정한 신청 창(window_id)이 해당 항목에 연결되어 있지 않습니다.",
        )

    w_status, _ = compute_window_status(window, as_of)
    if item.get("fact_status") == "cancelled" or w_status == "cancelled":
        raise CalendarValidationError("TARGET_CANCELLED", "취소된 신청 창의 일정은 발급할 수 없습니다.")

    # A lottery result can still be pending after applications have closed.
    if w_status == "sold_out" or (w_status == "closed" and target != "result_announce"):
        raise CalendarValidationError(
            "TARGET_CLOSED", "이미 종료되었거나 매진된 신청 창의 일정은 발급할 수 없습니다.",
        )

    timestamp_key, precision_key, label = {
        "window_close": ("close_display_at", "close_precision", "마감"),
        "window_open": ("open_at", "open_precision", "접수 시작"),
        "result_announce": ("result_at", "result_precision", "당첨 발표"),
    }[target]
    starts_at = window.get(timestamp_key)
    if (
        item.get("fact_status") in ("unverified", "conflict")
        or window.get("reported_status") == "unverified"
        or starts_at is None
        or window.get(precision_key) not in ("minute", "second")
        or window.get("timezone_basis") not in ("explicit", "venue_local")
        or (
            target == "window_close"
            and (window.get("end_rule") != "fixed" or window.get("close_exclusive_at") is None)
        )
    ):
        raise CalendarValidationError(
            "TARGET_UNCONFIRMED", f"{label} 시각과 시간대가 공식 원문에서 확인된 경우에만 발급할 수 있습니다.",
        )
    if as_of >= starts_at:
        raise CalendarValidationError(
            "TARGET_REACHED", f"이미 {label} 시각에 도달하여 캘린더 일정을 발급할 수 없습니다.",
        )

    src_url = window.get("source_url")
    urls = [src_url] if src_url else list(item.get("source_urls", []))
    return {
        "starts_at_utc": starts_at,
        "ends_at_utc": None,
        "tzid": window.get("tzid") or item.get("tzid") or "Asia/Tokyo",
        "summary": f"[{label}] {window['provider']} ({window['kind']})",
        "venue": window.get("market"),
        "source_urls": urls,
        "verified_on": item.get("verified_on"),
    }
