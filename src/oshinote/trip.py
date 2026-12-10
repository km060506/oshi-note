"""Verified travel hubs and suggestions relative to official event times."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

from oshinote.timeline import make_stamp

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
