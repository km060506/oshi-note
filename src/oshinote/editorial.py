"""Editorial metadata, 5-tier action curation, JP-KR fact comparison & fan travel check cards."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

from oshinote.timeline import compute_event_status, compute_window_status, is_calendar_ready

STATIC_DIR = Path(__file__).parent / "static"
ARTIST_STATIC_DIR = STATIC_DIR / "artists"

ARTIST_EDITORIAL_PROFILE: dict[str, dict[str, Any]] = {
    "vaundy": {
        "index": "01",
        "display_en": "VAUNDY",
        "display_jp": "バウンディ",
        "display_ko": "바운디",
        "tagline": "2027–28 ARENA TOUR · NHK 紅白 · MTV SPECIAL",
        "artwork_credit": "Stage Live Visual · Luz ArcSan · Wikimedia Commons (CC BY 4.0)",
        "accent": "#c85a32",
    },
    "back_number": {
        "index": "02",
        "display_en": "BACK NUMBER",
        "display_jp": "バックナンバー",
        "display_ko": "백넘버",
        "tagline": "HARAJUKU POP-UP · ONE ROOM PARTY VOL.8 · DORAEMON 2027",
        "artwork_credit": "Stage Live Visual · AngMoKio · Wikimedia Commons (CC BY-SA 2.5)",
        "accent": "#9a6b3f",
    },
    "higedan": {
        "index": "03",
        "display_en": "OFFICIAL HIGE DANDISM",
        "display_jp": "Official髭男dism",
        "display_ko": "오피셜히게단디즘 (히게단)",
        "tagline": "EVERGREEN CAMPAIGN · OFFICIAL STORE · FM FUJI",
        "artwork_credit": "Stage Live Visual · Maggie St. Thomas · Wikimedia Commons (CC BY-SA 4.0)",
        "accent": "#8c6d46",
    },
}

# Verified Japanese excerpts, venue guidance, and official prices.
# Official prices were checked on 2026-12-10 KST.
ITEM_EDITORIAL_ENRICHMENT: dict[str, dict[str, Any]] = {
    "vaundy_chiba_20271204": {
        "pricing": [
            {
                "label": "전석 공통 (지정석 · 스테이지 사이드백석 · 스탠딩)",
                "amount_jpy": 9900,
                "tax_included": True,
                "source_url": "https://member.vaundy.jp/feature/ARENATOUR_2728",
            },
        ],
        "jp_kr_pairs": [
            {
                "label": "공연 일시",
                "ja": "2027年12月4日(土) 開場 17:00 / 開演 18:00",
                "ko": "2027-12-04 입장 17:00 / 개연 18:00 (JST·KST 동일)",
            },
            {
                "label": "티켓 선행 창",
                "ja": "チケットぴあ先行 11/20 12:00〜11/26 23:59（受付終了）",
                "ko": "Pia 선행 추첨 2026-11-26 23:59 종료 · 당첨 12/03 18:00",
            },
            {
                "label": "공연장",
                "ja": "千葉・LaLa arena TOKYO-BAY（追加公演）",
                "ko": "치바 LaLa arena TOKYO-BAY (아레나 투어 추가 회차)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음 (표시 시각 그대로 적용)",
            "overseas_ticket": "기존 Pia 선행 추첨 종료 · 공식 리세일·해외 창구 후속 공지 미확인",
            "venue_query": "LaLa arena TOKYO-BAY Chiba Japan",
            "entry_tip": "입장(17:00)과 개연(18:00)이 1시간 차이납니다. 캘린더(.ics)는 개연 18:00 기준 저장.",
        },
    },
    "vaundy_kobe_20270814": {
        "pricing": [
            {
                "label": "전석 공통 (지정석 · 스테이지 사이드백석 · 스탠딩)",
                "amount_jpy": 9900,
                "tax_included": True,
                "source_url": "https://vaundy.jp/news/detail/11110",
            },
        ],
        "jp_kr_pairs": [
            {
                "label": "공연 개연",
                "ja": "2027年8月14日 神戸公演 開演 18:00",
                "ko": "2027-08-14 고베 예정 공연 · 개연 18:00 (JST·KST 동일)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음",
            "overseas_ticket": "기존 아레나 투어 회차 · 추가 예매/리세일은 공식 특설 페이지 확인 필요",
            "venue_query": "Kobe Japan arena",
            "entry_tip": "미래 확정 공연이므로 개연 시각 .ics 캘린더 발급이 가능합니다.",
        },
    },
    "vaundy_mtv_best_20261216": {
        "jp_kr_pairs": [
            {
                "label": "단독 특집 편성",
                "ja": "BEST ARTIST COLLECTION: Vaundy (CS323) 12/16 22:00〜23:00",
                "ko": "MTV Japan 단독 특집 2026-12-16 22:00~23:00 (생출연 아님 · MV/특집)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음",
            "overseas_ticket": "일본 유료 위성방송(CS323) 편성 · 한국 실시간 시청 가능 여부 미확인",
            "venue_query": None,
            "entry_tip": "합동 노래방 특집(12/15 06:00)과 구분되는 Vaundy 단독 편성입니다.",
        },
    },
    "vaundy_kohaku_20261231": {
        "jp_kr_pairs": [
            {
                "label": "방송 전체 시간",
                "ja": "第77回NHK紅白歌合戦 12月31日 19:20〜23:45",
                "ko": "제77회 NHK 홍백가합전 전체 방송 19:20~23:45 (개별 무대 시각 미확인)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음",
            "overseas_ticket": "일본 NHK 방송 편성 · 아티스트 개별 출연 순번은 추후 타임테이블 확인 필요",
            "venue_query": None,
            "entry_tip": "전체 방송 시작(19:20)과 개별 출연 시각을 혼동하지 않도록 유의하세요.",
        },
    },
    "higedan_evergreen_campaign_2026": {
        "jp_kr_pairs": [
            {
                "label": "캠페인 기간",
                "ja": "「エバーグリーン」シェアキャンペーン 12/1 0:00〜12/15 23:59",
                "ko": "2026-12-01 00:00 ~ 12-15 23:59 (원문 시간대 미표기 → 일본 현지 해석)",
            },
            {
                "label": "자정 경계 판정",
                "ja": "23:59 마감 표기 (끝 분 포함 규약)",
                "ko": "12/15 23:59:59까지 접수 중 · 12/16 00:00:00부터 마감 (추정 TZ로 .ics 보류)",
            },
        ],
        "travel_check": {
            "timezone_note": "원문 시간대 미표기 → Asia/Tokyo(UTC+9)로 해석",
            "overseas_ticket": "한국 거주자 응모 자격 및 경품 해외 배송 여부 미확인 (원문 확인 필수)",
            "venue_query": None,
            "entry_tip": "추정 시간대이므로 캘린더 발급은 의도적으로 보류(TARGET_UNCONFIRMED)됩니다.",
        },
    },
    "higedan_pokemon_mv_2026": {
        "jp_kr_pairs": [
            {
                "label": "파트너 채널 업로드",
                "ja": "ポケモン30周年特別MV「エバーグリーン」(@PokemonCoJp 公開)",
                "ko": "Pokémon 30주년 특별 MV · 자체 채널이 아닌 파트너 채널 업로드로 분류",
            },
        ],
        "travel_check": {
            "timezone_note": "음원 발매일 2026-12-01 · 공식 MV 공개",
            "overseas_ticket": "YouTube 공개 영상 (공식 원문 링크로 바로 시청)",
            "venue_query": None,
            "entry_tip": "자체 채널 Atom에 안 뜨는 파트너 영상을 검수 시드에서 중복 없이 병합합니다.",
        },
    },
    "higedan_calendar_2027_shipping": {
        "pricing": [
            {
                "label": "2027년 탁상 캘린더",
                "amount_jpy": 1500,
                "tax_included": True,
                "source_url": "https://higedan-store.jp/products/li-ohd-00277",
            },
        ],
        "jp_kr_pairs": [
            {
                "label": "출고 기준일",
                "ja": "12/14以降のご注文・ご入金確認分は 2027/1/6より順次発送",
                "ko": "12/14 이후 주문·결제 확인분은 2027-01-06부터 순차 발송",
            },
        ],
        "travel_check": {
            "timezone_note": "공식 스토어 공지 (연말연시 물류 기준)",
            "overseas_ticket": "실시간 재고·품절 여부 및 한국 배송 도착일은 공식 스토어 원문 확인 필요",
            "venue_query": None,
            "entry_tip": "연내 수령을 원하시면 공식 상품 페이지의 출고 마감 조건을 반드시 확인하세요.",
        },
    },
    "higedan_fmfuji_20261221": {
        "jp_kr_pairs": [
            {
                "label": "멤버 단독 방송",
                "ja": "FM FUJI「ロヂウラベース」楢﨑誠 12/21 21:00〜22:00",
                "ko": "멤버 나라자키 마코토 진행 라디오 · 12/21 21:00~22:00 (JST·KST 동일)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음",
            "overseas_ticket": "일본 FM FUJI 라디오 편성 · 한국 실시간 청취 가능 여부 미확인",
            "venue_query": None,
            "entry_tip": "완전체 출연이 아닌 멤버 단독 고정 프로그램으로 구분 표시됩니다.",
        },
    },
    "bn_tokyo_popup_20261216": {
        "jp_kr_pairs": [
            {
                "label": "팝업 운영 기간",
                "ja": "東京・原宿 12/16〜12/30 11:00〜20:00（最終入場 19:30）",
                "ko": "도쿄 하라주쿠 팝업 12/16~12/30 · 11:00~20:00 (최종 입장 19:30)",
            },
            {
                "label": "예약 방식",
                "ja": "12/16〜20 全時間帯予約制 / 一般先着 12/6 18:00〜（定員に達し次第終了）",
                "ko": "12/16~20 전 시간대 예약제 · 일반 선착은 정원 마감형(실시간 잔여 미확인)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음 (최종 입장 19:30 엄수)",
            "overseas_ticket": "LivePocket 일반 선착 (정원 마감형) · FC 선착은 12/03 23:59 이미 종료",
            "venue_query": "Harajuku Tokyo Japan",
            "entry_tip": "정원 마감형(until_capacity)이므로 고정 마감 .ics는 발급하지 않고 LivePocket 원문에서 잔여 슬롯을 확인하세요.",
        },
    },
    "bn_oneroom_party_vol8_tokyo": {
        "pricing": [
            {
                "label": "one room gold key 회원 티켓 (입장 시 음료비 별도)",
                "amount_jpy": 9900,
                "tax_included": True,
                "source_url": "https://backnumber.info/news/detail/400362",
            },
        ],
        "jp_kr_pairs": [
            {
                "label": "팬클럽 전용 제한",
                "ja": "one room gold key 会員限定（同行者も同資格必須・一般発売なし）",
                "ko": "gold key 유효 회원 및 동행자 동일 자격 필수 · 공식 안내상 일반 판매 없음",
            },
            {
                "label": "추첨 마감",
                "ja": "FC抽選受付 11/24 18:00〜12/4 18:59（受付終了）",
                "ko": "2026-12-04 18:59 이미 마감됨 · 공연은 2027-09-02·03 도쿄 Toyosu PIT",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음",
            "overseas_ticket": "일반 판매 없음 · one room gold key 회원 전용 (추첨 12/04 종료)",
            "venue_query": "Toyosu PIT Tokyo Japan",
            "entry_tip": "일반 예매를 기다려도 열리지 않는 FC 전용 투어입니다. 팝업 일반 선착과 혼동하지 마세요.",
        },
    },
    "bn_nissan_bluray_20261223": {
        "pricing": [
            {
                "label": "FC 한정판 Blu-ray (2BD+포토북+굿즈)",
                "amount_jpy": 15400,
                "tax_included": True,
                "source_url": "https://backnumber.info/feature/stadiumtour2026_news",
            },
            {
                "label": "FC 한정판 DVD (2DVD+포토북+굿즈)",
                "amount_jpy": 14300,
                "tax_included": True,
                "source_url": "https://backnumber.info/feature/stadiumtour2026_news",
            },
            {
                "label": "통상판 Blu-ray (2BD)",
                "amount_jpy": 7700,
                "tax_included": True,
                "source_url": "https://backnumber.info/feature/stadiumtour2026_news",
            },
            {
                "label": "통상판 DVD (2DVD)",
                "amount_jpy": 6600,
                "tax_included": True,
                "source_url": "https://backnumber.info/feature/stadiumtour2026_news",
            },
        ],
    },
    "bn_oneroom_tv_20261223": {
        "jp_kr_pairs": [
            {
                "label": "회원 생방송",
                "ja": "one room TV 生配信 12/23 20:00〜（事前リクエスト 11/23 終了）",
                "ko": "one room TV 회원 생방송 2026-12-23 20:00 (사전 요청 모집은 11/23 종료)",
            },
        ],
        "travel_check": {
            "timezone_note": "UTC+9 · 한국과 시차 없음",
            "overseas_ticket": "one room 회원 전용 온라인 생방송 (해외 시청 가능 여부 원문 확인)",
            "venue_query": None,
            "entry_tip": "같은 날 발매되는 닛산 스타디움 Blu-ray/DVD와는 별개 일정입니다.",
        },
    },
}


def resolve_artist_image_url(artist_id: str) -> str:
    """Return /static/artists/<id>.<ext>, preferring user-supplied jpg/webp over generated png."""
    for ext in ("jpg", "jpeg", "webp", "png"):
        candidate = ARTIST_STATIC_DIR / f"{artist_id}.{ext}"
        if candidate.exists():
            return f"/static/artists/{artist_id}.{ext}"
    return f"/static/artists/{artist_id}.png"


def get_roster_metadata() -> list[dict[str, Any]]:
    roster = []
    for aid in ("vaundy", "back_number", "higedan"):
        prof = ARTIST_EDITORIAL_PROFILE[aid]
        roster.append(
            {
                "artist_id": aid,
                **prof,
                "image_url": resolve_artist_image_url(aid),
            }
        )
    return roster


def _extract_youtube_id(urls: list[str]) -> str | None:
    import re

    for u in urls:
        m = re.search(r"(?:v=|youtu\.be/)([A-Za-z0-9_-]{11})", u or "")
        if m:
            return m.group(1)
    return None


def build_item_visual(item_id: str, card: dict[str, Any] | None) -> dict[str, Any]:
    """Return curated luxury thumbnail metadata for any archive item."""
    c = card or {}
    kind = c.get("kind", "notice")
    artist_id = c.get("artist_id", "vaundy")
    urls = c.get("source_urls", [])
    yt_id = _extract_youtube_id(urls)

    # Extract concise poster date stamp (e.g. '2027 · 12.04')
    starts = c.get("starts") or {}
    pub = c.get("published") or {}
    raw_date = starts.get("local_date") or pub.get("local_date") or c.get("verified_on") or ""
    date_stamp = raw_date.replace("-", ".") if raw_date else "ARCHIVE"

    if yt_id:
        return {
            "type": "youtube",
            "youtube_id": yt_id,
            "thumb_url": f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg",
            "fallback_url": "/static/editorial/vinyl.jpg",
            "kicker": "PARTNER MV" if c.get("role") == "partner_upload" else "OFFICIAL VIDEO",
            "stamp": date_stamp,
            "caption": "YouTube 공식 영상",
        }
    if kind == "popup":
        return {
            "type": "photo_poster",
            "youtube_id": None,
            "thumb_url": "/static/editorial/popup.jpg",
            "fallback_url": "/static/editorial/popup.jpg",
            "kicker": "TOKYO POP-UP",
            "stamp": date_stamp,
            "caption": "《Omotesando Architecture》 · CC BY-SA 3.0",
        }
    if kind == "broadcast":
        return {
            "type": "photo_poster",
            "youtube_id": None,
            "thumb_url": "/static/editorial/broadcast.jpg",
            "fallback_url": "/static/editorial/broadcast.jpg",
            "kicker": "ON AIR · BROADCAST",
            "stamp": date_stamp,
            "caption": "《Tokyo Flipper FM Radio》 · CC0",
        }
    if kind in ("release", "notice", "store_notice"):
        return {
            "type": "photo_poster",
            "youtube_id": None,
            "thumb_url": "/static/editorial/vinyl.jpg",
            "fallback_url": "/static/editorial/vinyl.jpg",
            "kicker": "OFFICIAL STORE" if kind == "store_notice" else "EDITION · RELEASE",
            "stamp": date_stamp,
            "caption": "《Analog Vinyl Groove》 · CC BY-SA 4.0",
        }
    # Concerts & campaigns use the artist's signature editorial artwork as poster backdrop
    artist_img = resolve_artist_image_url(artist_id) if artist_id in ARTIST_EDITORIAL_PROFILE else "/static/editorial/vinyl.jpg"
    return {
        "type": "photo_poster",
        "youtube_id": None,
        "thumb_url": artist_img,
        "fallback_url": "/static/editorial/vinyl.jpg",
        "kicker": "CAMPAIGN" if kind == "campaign" else "LIVE CONCERT",
        "stamp": date_stamp,
        "caption": c.get("venue") or "Official Schedule",
    }


def get_item_enrichment(item_id: str, card: dict[str, Any] | None = None) -> dict[str, Any]:
    visual = build_item_visual(item_id, card)
    raw = ITEM_EDITORIAL_ENRICHMENT.get(item_id)
    if raw and raw.get("travel_check"):
        tc = dict(raw["travel_check"])
        vq = tc.get("venue_query")
        tc["maps_url"] = (
            f"https://www.google.com/maps/search/?api=1&query={quote(vq)}" if vq else None
        )
        return {"jp_kr_pairs": raw["jp_kr_pairs"], "travel_check": tc, "visual": visual}

    # Sensible honest fallback for live Atom / generic items
    venue = (card or {}).get("venue")
    tzid = ((card or {}).get("starts") or {}).get("tzid") or "Asia/Tokyo"
    tz_note = "UTC+9 · 한국과 시차 없음" if tzid in ("Asia/Tokyo", "Asia/Seoul") else f"현지 시간대: {tzid}"
    return {
        "jp_kr_pairs": [
            {
                "label": "공식 원문 제목",
                "ja": (card or {}).get("title") or item_id,
                "ko": f"공식 출처에서 수집된 항목 ({(card or {}).get('kind', 'notice')} · {(card or {}).get('role', 'official')})",
            }
        ],
        "travel_check": {
            "timezone_note": tz_note,
            "overseas_ticket": "공식 원문 링크에서 상세 조건을 확인하세요.",
            "venue_query": venue,
            "maps_url": f"https://www.google.com/maps/search/?api=1&query={quote(venue)}" if venue else None,
            "entry_tip": "실시간 피드 또는 검수 기록 기반 항목입니다.",
        },
        "visual": visual,
    }


ACTION_TIERS = ("urgent", "active", "upcoming", "media", "closed")

PARTICIPATION_LABELS = {
    "green": ("🟢", "공식 공개·일정 확인"),
    "yellow": ("🟡", "참여 조건 확인 필요"),
    "red": ("🔴", "종료·참여 제한"),
}


def participation_signal(item: dict[str, Any], as_of: int) -> dict[str, str]:
    status = compute_event_status(item, as_of)
    windows = item.get("windows", [])
    states = {compute_window_status(window, as_of)[0] for window in windows}
    kind = item["kind"]
    if status in ("ended", "cancelled"):
        level, reason = "red", "공식 일정이 종료되었거나 취소되었습니다."
    elif item.get("fact_status") != "confirmed":
        level, reason = "yellow", "공식 일정 또는 출처 확인이 필요합니다."
    elif item.get("role") == "fc_only" and not any(
        window["kind"] == "general" for window in windows
    ):
        level, reason = "red", "팬클럽 회원 전용입니다. 일반 참여 창은 확인되지 않습니다."
    elif states and states <= {"closed", "sold_out", "cancelled"}:
        level, reason = "red", "확인된 접수 창이 모두 마감·매진·취소됐습니다. 후속 공지는 공식 원문을 확인하세요."
    elif states & {"in_window", "capacity_unknown", "not_started", "unverified"}:
        level, reason = "yellow", "공식 판매처에서 해외 참여 자격과 실시간 접수 가능 여부를 확인하세요."
    elif kind in ("video", "store_notice", "release"):
        level, reason = "green", "공식 공개 콘텐츠 또는 안내입니다. 구매·배송 조건은 원문에서 확인하세요."
    elif kind == "concert" and is_calendar_ready(item, as_of, event_only=True):
        level, reason = "green", "공식 개연 시각을 캘린더에 저장할 수 있습니다. 예매와 해외 참여 조건은 별도 확인이 필요합니다."
    else:
        level, reason = "yellow", "해외 참여·시청 조건 또는 방문 가능 시간을 공식 원문에서 확인하세요."
    emoji, label = PARTICIPATION_LABELS[level]
    return {"level": level, "emoji": emoji, "label_ko": label, "reason_ko": reason}


def get_verified_item_editorial(item_id: str) -> dict[str, Any]:
    raw = ITEM_EDITORIAL_ENRICHMENT.get(item_id, {})
    travel = raw.get("travel_check")
    if travel is not None:
        venue = travel.get("venue_query")
        travel = {
            **travel,
            "google_maps_url": (
                f"https://www.google.com/maps/search/?api=1&query={quote(venue)}" if venue else None
            ),
        }
    return {
        "jp_kr_pairs": raw.get("jp_kr_pairs", []),
        "travel_check": travel,
        "pricing": raw.get("pricing"),
    }


def next_action_ko(entry: dict[str, Any]) -> str | None:
    card = entry["card"]
    if card["fact_status"] == "cancelled":
        return "취소 공지에서 후속 안내를 확인하세요."
    if card["fact_status"] != "confirmed":
        return None
    if entry.get("read_state") == "changed":
        return "변경된 공식 안내를 다시 확인하세요."

    windows = entry.get("windows", [])
    for status, stamp, message in (
        ("in_window", "closes", "{date} 마감 전 공식 원문에서 신청 조건을 확인하세요."),
        ("not_started", "opens", "{date} 접수 시작과 신청 조건을 확인하세요."),
    ):
        dates = [w[stamp]["display_kst"] for w in windows if w["status"] == status and w[stamp]["display_kst"]]
        if dates:
            return message.format(date=min(dates))
    if any(w["status"] == "capacity_unknown" for w in windows):
        return "공식 판매처에서 신청 가능 여부와 잔여 수량을 확인하세요."
    if card["event_status"] == "scheduled":
        if any(w["status"] == "closed" for w in windows):
            return "확인된 신청은 마감됐습니다. 공식 원문에서 예정된 일정과 후속 안내를 확인하세요."
        return "예정된 일정의 날짜와 이용 조건을 공식 원문에서 확인하세요."
    if card["kind"] == "video":
        return "공식 영상 링크에서 시청하세요."
    return "공식 원문에서 최신 안내를 확인하세요."


def classify_action_tier(entry: dict[str, Any], as_of_epoch: int) -> str:
    """Classify an entry into 5 action-first curation tiers (Feature 1).

    Returns one of: 'urgent', 'active', 'upcoming', 'media', 'closed'.
    """
    card = entry["card"]
    windows = entry.get("windows", [])
    read_state = entry.get("read_state", "new")
    ev_status = card.get("event_status", "unknown")
    kind = card.get("kind", "notice")

    if read_state == "changed":
        return "urgent"

    # Check active deadlines within 72 hours
    for w in windows:
        if w.get("status") == "in_window" and w.get("close_exclusive_utc"):
            from oshinote.store import parse_iso_to_epoch

            excl = parse_iso_to_epoch(w["close_exclusive_utc"])
            if excl is not None and 0 < (excl - as_of_epoch) <= 72 * 3600:
                return "urgent"

    if ev_status == "ongoing" or any(w.get("status") in ("in_window", "capacity_unknown") for w in windows):
        return "active"

    if ev_status == "scheduled" and kind in ("concert", "broadcast", "popup", "campaign", "release"):
        return "upcoming"

    if kind in ("video", "store_notice", "notice", "release") and ev_status not in ("ended", "cancelled"):
        return "media"

    if ev_status in ("ended", "cancelled") or (
        windows and all(w.get("status") in ("closed", "sold_out", "cancelled") for w in windows)
    ):
        return "closed"

    return "media"
