"""Verified travel hubs and suggestions relative to official event times."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote

from oshinote.timeline import JST, make_stamp

HUBS = {
    "chiba_lala": (
        "vaundy_chiba_20271204", "LaLa arena TOKYO-BAY Chiba Japan",
        "JR 南船橋駅 (미나미후나바시역, 도보 약 6분)",
        "라라포트 TOKYO-BAY (ららぽーとTOKYO-BAY)",
        "도쿄역 / 마이하마 / 긴시초 / 후나바시",
        "미나미후나바시역은 JR 게이요선·무사시노선 정차역입니다. 숙소 후보역별 환승과 막차를 확인하세요.",
    ),
    "tokyo_harajuku": (
        "bn_tokyo_popup_20261216", "UNIVERSAL MUSIC STORE HARAJUKU 1-20-6 Jingumae Tokyo Japan",
        "JR 하라주쿠역 · 메이지진구마에역",
        "캣스트리트 · 오모테산도 · 다케시타도리 · 요요기공원",
        "시부야 / 신주쿠 / 아오야마",
        "팝업 주소와 본인 예약 시간은 공식 공지를 확인하세요.",
    ),
    "tokyo_toyosu": (
        "bn_oneroom_party_vol8_tokyo", "Toyosu PIT Tokyo Japan",
        "유리카모메 신토요스역 (도보 약 3분) · 도요스역",
        "라라포트 토요스 · 도요스 베이프론트",
        "긴자 / 도요스 / 신바시",
        "공연일별 입장·개연 시각과 참가 조건은 공식 공지를 확인하세요.",
    ),
    "kobe_arena": (
        "vaundy_kobe_20270814", "GLION ARENA KOBE Japan",
        "산노미야역 · 고베 하버랜드 권역",
        "고베 하버랜드 · 모토마치 · 난킨마치",
        "산노미야 / 모토마치 / 신코베",
        "산노미야역은 아레나 접근 거점입니다. 고베 하버랜드는 별도 관광 권역입니다.",
    ),
}
ITEM_HUBS = {value[0]: key for key, value in HUBS.items()}

MAP_SEARCH_TERMS = {
    "venue_map_url": "",
    "restaurants_map_url": " レストラン",
    "cafes_map_url": " カフェ",
    "hotels_map_url": " ホテル",
    "shopping_sights_map_url": " ショッピング 観光",
}


def trip_locations(item: dict[str, Any], hub: str | None) -> tuple[dict[str, Any] | None, dict[str, str | None]]:
    facts = None
    query = None
    if hub:
        _, query, station, shopping, stays, transit = HUBS[hub]
        facts = {
            "nearest_station": station, "shopping_sights": shopping,
            "stay_hubs": stays, "transit_note_ko": transit,
        }
    elif item["kind"] in ("concert", "popup"):
        query = item.get("venue")
    links = {
        key: "https://www.google.com/maps/search/?api=1&query=" + quote(query + suffix, safe="")
        if query else None
        for key, suffix in MAP_SEARCH_TERMS.items()
    }
    return facts, links


def trip_timeline(item: dict[str, Any]) -> list[dict[str, Any]]:
    if item.get("fact_status") != "confirmed":
        return []
    start, doors, end = (item.get(key) for key in ("start_at", "doors_at", "end_at"))
    kind = item["kind"]
    in_person = kind in ("concert", "popup")
    tzid = item.get("tzid")
    steps = []

    def add(stage: str, epoch: int, label: str, basis: str) -> None:
        steps.append((epoch, {
            "stage": stage,
            "at": make_stamp(
                epoch=epoch, tzid=(item.get("doors_tzid") or tzid) if stage == "doors" else tzid,
                precision="minute",
                timezone_basis=item.get("doors_tz_basis", "unknown") if stage == "doors"
                else item.get("timezone_basis", "unknown"),
            ),
            "label_ko": label,
            "basis": basis,
        }))

    if in_person and start is not None:
        arrival = min(doors, start) if doors is not None else start
        add("meal", min(start - 4 * 3600, arrival - 2 * 3600), "식사·카페", "suggested")
        add("shopping", min(start - 150 * 60, arrival - 3600), "쇼핑·굿즈·짐 보관 확인", "suggested")
        add("queue", arrival - 30 * 60, "입장 대기 또는 예약 시간 확인", "suggested")
    if doors is not None:
        add("doors", doors, "입장 시작", "official")
    if start is not None:
        add("start", start, {"concert": "개연", "popup": "팝업 첫날 운영 시작"}.get(kind, "시작"), "official")
    if end is not None:
        add("end", end, "팝업 전체 운영 기간 종료" if kind == "popup" else "종료", "official")
    elif kind == "concert" and start is not None:
        end = start + 2 * 3600
        add("end", end, "종료 시각 미확인 · 약 2시간 기준 예상", "estimated")
    if kind == "concert" and end is not None:
        add("return", end + 30 * 60, "귀가·뒤풀이 또는 숙소 이동", "suggested")
    return [step for _, step in sorted(steps, key=lambda row: row[0])]


def trip_checklist(kind: str, hub: str | None) -> dict[str, list[str]]:
    if kind in ("concert", "popup"):
        prep = ["여권 유효기간과 공식 티켓·예약 자격, 여권 등 인정 신분증 규정을 확인하세요."]
        week = ["eSIM·교통 IC 카드·막차와 해외 카드 결제 수수료를 확인하세요."]
        day = ["예약·티켓 화면과 공지에서 요구하는 신분증을 챙기세요."]
        if kind == "popup":
            prep.append("방문 날짜의 예약제 적용과 일반 선착 창을 확인하세요.")
            day.append("본인 예약 슬롯과 최종 입장 시각을 확인하세요.")
        else:
            week.append("전자티켓 수령 방법, 본인 확인과 동행자 조건을 확인하세요.")
            day.append("입장과 개연 시각을 구분하고 반입·짐 보관 규정을 확인하세요.")
        if hub == "tokyo_toyosu":
            day.append("입장 시 음료비 별도입니다. Toyosu PIT는 현금과 일부 교통 IC 카드 결제를 안내합니다.")
    elif kind == "broadcast":
        prep = ["공식 편성표와 한국 시청·청취 지원 여부를 확인하세요."]
        week = ["필요한 구독·회원 자격과 지원 기기·지역을 확인하세요."]
        day = ["방송 전체 시작과 아티스트 개별 출연 시각을 구분하세요."]
    elif kind == "campaign":
        prep = ["한국 거주자 참가 자격과 경품 배송 범위를 확인하세요."]
        week = ["공식 응모 방식과 마감의 시간대를 확인하세요."]
        day = ["마감 전에 응모를 제출하고 접수 확인 화면을 확인하세요."]
    else:
        prep = ["공식 원문에서 이용 조건을 확인하세요."]
        week = ["공개 일정과 추가 공지를 확인하세요."]
        day = ["최신 공식 안내를 확인하세요."]
    return {"d_30_to_14": prep, "d_7_to_1": week, "event_day": day}


TICKET_MAP_SEARCH_TERMS = {
    **MAP_SEARCH_TERMS,
    "locker_station_map_url": " コインロッカー 駅",
}

_HUB_MATCH_HINTS = {
    "chiba_lala": ("lala arena", "tokyo-bay", "ららアリーナ", "라라 아레나", "라라아레나", "미나미후나바시"),
    "tokyo_harajuku": ("universal music store harajuku", "하라주쿠 팝업", "原宿"),
    "tokyo_toyosu": ("toyosu pit", "豊洲pit", "도요스", "토요스"),
    "kobe_arena": ("glion arena", "ジーライオン", "고베 아레나", "고베아레나"),
}

_UNSAFE_VENUE_RE = re.compile(r"https?://|www\.|[\x00-\x1f\x7f]|@\S+\.\S+", re.I)


def _match_hub_by_venue(venue_name: str, item_id: str | None) -> str | None:
    if item_id and item_id in ITEM_HUBS:
        return ITEM_HUBS[item_id]
    lowered = unicodedata.normalize("NFKC", venue_name).lower()
    for hub_key, hints in _HUB_MATCH_HINTS.items():
        if any(h in lowered for h in hints):
            return hub_key
    return None


def _parse_local_dt(event_date: str, clock: str | None) -> datetime | None:
    if not clock:
        return None
    try:
        return datetime.strptime(f"{event_date} {clock}", "%Y-%m-%d %H:%M").replace(tzinfo=JST)
    except ValueError:
        return None


def _fmt_hhmm(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def plan_ticket_day_plan(
    *,
    venue_name: str,
    event_date: str,
    event_title: str | None = None,
    city: str | None = None,
    station: str | None = None,
    doors_time: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    call_time: str | None = None,
    last_entry_time: str | None = None,
    seat_kind: str = "unknown",
    entry_order: str = "unknown",
    limited_view: bool = False,
    drink_fee_required: bool = False,
    drink_fee_jpy: int | None = None,
    e_ticket: bool = False,
    id_check: bool = False,
    party_size: int = 1,
    item_id: str | None = None,
    official_source_url: str | None = None,
) -> dict[str, Any]:
    """Build a deterministic, hallucination-free venue day operation plan for any Japanese venue."""
    clean_venue = unicodedata.normalize("NFKC", venue_name).strip()
    if not clean_venue or _UNSAFE_VENUE_RE.search(clean_venue):
        raise ValueError("공연장 이름에는 URL, 이메일 또는 제어 문자를 포함할 수 없습니다.")

    clean_city = unicodedata.normalize("NFKC", city).strip() if city else None
    clean_station = unicodedata.normalize("NFKC", station).strip() if station else None
    if (clean_city and _UNSAFE_VENUE_RE.search(clean_city)) or (clean_station and _UNSAFE_VENUE_RE.search(clean_station)):
        raise ValueError("도시·역 이름에는 URL, 이메일 또는 제어 문자를 포함할 수 없습니다.")

    hub = _match_hub_by_venue(clean_venue, item_id)
    venue_coverage = "deep" if hub else "generic"
    map_verification = "verified_hub" if hub else "search_only_unverified"

    hub_facts = None
    if hub:
        _, query_base, nearest_station, shopping, stays, transit = HUBS[hub]
        hub_facts = {
            "nearest_station": nearest_station,
            "shopping_sights": shopping,
            "stay_hubs": stays,
            "transit_note_ko": transit,
        }
    else:
        parts = [clean_venue]
        if clean_city:
            parts.append(clean_city)
        elif clean_station:
            parts.append(clean_station)
        if "japan" not in clean_venue.lower() and "日本" not in clean_venue:
            parts.append("Japan")
        query_base = " ".join(parts)

    map_links = {
        key: "https://www.google.com/maps/search/?api=1&query=" + quote(query_base + suffix, safe="")
        for key, suffix in TICKET_MAP_SEARCH_TERMS.items()
    }

    doors_dt = _parse_local_dt(event_date, doors_time)
    start_dt = _parse_local_dt(event_date, start_time)
    end_dt = _parse_local_dt(event_date, end_time)
    call_dt = _parse_local_dt(event_date, call_time)
    last_entry_dt = _parse_local_dt(event_date, last_entry_time)

    warnings: list[str] = []
    if venue_coverage == "generic":
        warnings.append(
            "검수 4개 권역 외 범용 공연장입니다. 지도 링크는 검색 전용(search_only_unverified)이며 식당·로커 운영은 Google Maps에서 직접 확인하세요."
        )
    if doors_dt and start_dt and doors_dt > start_dt:
        warnings.append("입장 시각이 개연 시각보다 늦게 입력되었습니다. 티켓 원문의 開場·開演 시각을 다시 확인하세요.")

    # Policy-buffer arrival calculation (zero hallucination, deterministic rules)
    policy_reasons: list[str] = []
    anchor_dt = call_dt or doors_dt or start_dt
    recommended_arrival_dt: datetime | None = None

    if anchor_dt is not None:
        candidates: list[tuple[datetime, str]] = []
        if entry_order == "numbered" or call_dt is not None:
            base = call_dt or doors_dt or start_dt
            assert base is not None
            candidates.append((base - timedelta(minutes=60), "整理番号(번호순 입장) · 호출 60분 전 도착 및 코인로커 선점"))
        elif seat_kind == "standing" or seat_kind == "unreserved":
            base = doors_dt or start_dt
            assert base is not None
            candidates.append((base - timedelta(minutes=45), "스탠딩·자유석 · 입장 45분 전 도착 및 짐 보관"))
        elif seat_kind == "assigned":
            base = start_dt or doors_dt
            assert base is not None
            candidates.append((base - timedelta(minutes=30), "全席指定(지정석) · 개연 30분 전 여유 도착"))
        else:
            base = doors_dt or start_dt
            assert base is not None
            candidates.append((base - timedelta(minutes=30), "기본 정책 · 입장/개연 30분 전 도착"))

        if id_check or party_size >= 2:
            base = doors_dt or start_dt
            assert base is not None
            label = "본인확인·동행 합류 여유 (최소 45분 전)" if (id_check and party_size >= 2) else (
                "본인확인 절차 여유 (최소 45분 전)" if id_check else "동행자 합류 여유 (최소 45분 전)"
            )
            candidates.append((base - timedelta(minutes=45), label))

        if last_entry_dt is not None:
            candidates.append((last_entry_dt - timedelta(minutes=10), "최종 입장 마감 10분 전 하드 컷"))

        earliest_dt = min(dt for dt, _ in candidates)
        recommended_arrival_dt = earliest_dt
        policy_reasons = [reason for _, reason in candidates]

    timeline: list[dict[str, Any]] = []

    def add_step(stage: str, dt: datetime, label_ko: str, basis: str) -> None:
        timeline.append({
            "stage": stage,
            "time_local": _fmt_hhmm(dt),
            "at": make_stamp(
                epoch=int(dt.timestamp()),
                tzid="Asia/Tokyo",
                precision="minute",
                timezone_basis="venue_local",
            ),
            "label_ko": label_ko,
            "basis": basis,
        })

    if recommended_arrival_dt is not None:
        meal_dt = recommended_arrival_dt - timedelta(minutes=90)
        add_step("meal", meal_dt, "공연장 인근 식사·카페 (혼잡 전 여유 확보)", "suggested")
        locker_label = (
            "공연장·역 도착 및 코인로커 선점 (스탠딩/번호순 필수)"
            if (entry_order == "numbered" or seat_kind == "standing")
            else "공연장 도착·짐 보관·물판 확인"
        )
        add_step("arrival", recommended_arrival_dt, f"{locker_label} [정책권장]", "suggested")
    if call_dt is not None:
        add_step("call", call_dt, "整理番号 번호 호출·집합 시각", "official")
    if doors_dt is not None:
        add_step("doors", doors_dt, "입장 시작 (開場)", "official")
    if last_entry_dt is not None:
        add_step("last_entry", last_entry_dt, "최종 입장 마감", "official")
    if start_dt is not None:
        add_step("start", start_dt, "개연 (開演)", "official")
    if end_dt is not None:
        add_step("end", end_dt, "공연 종료", "official")
    elif start_dt is not None:
        est_end = start_dt + timedelta(hours=2)
        add_step("end", est_end, "예상 종료 (공식 종료 미확인 · 약 2시간 기준 추정)", "estimated")
        end_dt = est_end

    if end_dt is not None:
        add_step(
            "exit_notice",
            end_dt + timedelta(minutes=30),
            "퇴장·귀가 이동 (대형 공연장은 규제 퇴장으로 30분 이상 지연될 수 있으니 귀가 막차를 공식 시간표로 확인하세요)",
            "suggested",
        )

    timeline.sort(key=lambda row: row["at"]["utc"] or "")

    # Condition-specific checklist
    before_dep = [
        "티켓 원문의 날짜·입장(開場)·개연(開演) 시각과 공연장 주소를 최종 대조하세요.",
        "귀가 막차는 공연일·요일·방향에 따라 달라지므로 공식 교통 앱·철도 시간표에서 직접 확인하세요.",
    ]
    event_day: list[str] = []

    if entry_order == "numbered":
        event_day.append("整理番号(번호순 입장): 호출 시각에 늦으면 번호 순서가 밀릴 수 있으니 호출 60분 전 도착을 권장합니다.")
    if seat_kind == "standing" or entry_order == "numbered":
        event_day.append("스탠딩/번호순 관람: 큰 가방은 역·공연장 코인로커에 먼저 보관하고 가벼운 복장·편한 신발로 입장하세요.")
    if seat_kind == "assigned":
        event_day.append("全席指定(지정석): 좌석 번호가 확정되어 있으므로 개연 30분 전 전후로 여유 있게 입장 가능합니다.")
    if limited_view:
        before_dep.append("注釈付(시야 제한석): 무대 일부가 가려질 수 있으며 환불·교환 불가 조건을 사전 인지하세요.")
    if drink_fee_required:
        fee_note = f" (¥{drink_fee_jpy:,} × {party_size}인 = ¥{drink_fee_jpy * party_size:,})" if drink_fee_jpy else ""
        event_day.append(f"ドリンク代(음료비 별도){fee_note}: 입장 줄 앞에서 결제하므로 현금 동전과 교통 IC 카드를 미리 준비하세요.")
    if e_ticket:
        before_dep.append("電子チケット(전자티켓): 출국 전 앱 로그인·티켓 수령·동행자 분배(分配) 및 현지 데이터(eSIM)를 확인하세요.")
        event_day.append("전자티켓 표시용 스마트폰 배터리를 넉넉히 유지하고 보조 배터리를 지참하세요.")
    if id_check:
        before_dep.append("本人確認(본인확인): 여권 원본 등 공지에서 인정하는 신분증을 반드시 지참하세요.")
    if party_size >= 2:
        event_day.append(f"동행 {party_size}인: 전자티켓 동시 입장(同時入場) 조건이 있다면 대표자 합류 시각을 미리 맞추세요.")

    if not event_day:
        event_day.append("입장 전 반입 금지 품목과 짐 보관 규정을 공식 안내에서 확인하세요.")

    # Shareable KakaoTalk operation card
    title_display = event_title or f"{clean_venue} 공연"
    cond_tags = []
    if entry_order == "numbered":
        cond_tags.append("整理番号 번호순")
    if seat_kind == "standing":
        cond_tags.append("스탠딩")
    elif seat_kind == "assigned":
        cond_tags.append("全席指定 지정석")
    if limited_view:
        cond_tags.append("注釈付 시야제한")
    if id_check:
        cond_tags.append("本人確認 필수")
    if drink_fee_required:
        cond_tags.append(f"음료비 별도{f' ¥{drink_fee_jpy:,}' if drink_fee_jpy else ''}")

    card_lines = [
        f"🎫 {title_display}",
        f"📍 {clean_venue} · 📅 {event_date} ({'검수 허브' if venue_coverage == 'deep' else '범용 공연장'})",
    ]
    if cond_tags:
        card_lines.append("🎟️ 조건: " + " · ".join(cond_tags))
    card_lines.append("")
    card_lines.append("⏰ 당일 원정 작전표")
    basis_tag = {"official": "⭐공식", "suggested": "(정책권장)", "estimated": "(추정)"}
    for step in timeline:
        card_lines.append(f"- {step['time_local']}  {step['label_ko']} {basis_tag.get(step['basis'], '')}".strip())
    card_lines.append("")
    card_lines.append(f"🗺️ 공연장 지도: {map_links['venue_map_url']}")
    card_lines.append(f"🧳 코인로커·역: {map_links['locker_station_map_url']}")
    if official_source_url:
        card_lines.append(f"🔗 공식 안내: {official_source_url}")
    card_lines.append("※ 막차 시각과 식당 영업시간은 공연일 기준 공식 정보에서 직접 확인하세요.")

    return {
        "venue_name": clean_venue,
        "event_title": title_display,
        "event_date": event_date,
        "venue_coverage": venue_coverage,
        "map_verification": map_verification,
        "hub_preset": hub,
        "hub_facts": hub_facts,
        "ticket_conditions": {
            "seat_kind": seat_kind,
            "entry_order": entry_order,
            "limited_view": limited_view,
            "drink_fee_required": drink_fee_required,
            "drink_fee_jpy": drink_fee_jpy,
            "e_ticket": e_ticket,
            "id_check": id_check,
            "party_size": party_size,
        },
        "recommended_arrival_local": _fmt_hhmm(recommended_arrival_dt) if recommended_arrival_dt else None,
        "policy_reasons": policy_reasons,
        **map_links,
        "timeline": timeline,
        "checklist": {
            "before_departure": before_dep[:8],
            "event_day": event_day[:8],
        },
        "last_train_policy_ko": "귀가 막차 시각은 공연일·요일·방향·임시편에 따라 달라지므로 추정하지 않습니다. 퇴장 혼잡(30분 이상)을 감안해 공식 철도 시간표를 확인하세요.",
        "share_card_ko": "\n".join(card_lines),
        "warnings": warnings,
    }
