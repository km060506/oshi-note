"""Deterministic extraction from user-pasted Japanese notices."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any

GLOSSARY = {
    "開場": "공연장 입장을 시작하는 시각입니다.",
    "開演": "공연이 시작되는 시각입니다.",
    "抽選": "접수 기간에 응모하고 추첨 결과를 확인하는 방식입니다.",
    "先着": "접수 순서대로 배정하며 정원에 도달하면 마감될 수 있습니다.",
    "FC先行": "팬클럽 회원을 대상으로 먼저 접수하는 방식입니다.",
    "一般発売": "일반 판매를 뜻하며 판매처의 신청 조건을 확인해야 합니다.",
    "ドリンク代": "음료 비용으로, 입장 시 별도 결제 조건을 확인하세요.",
    "注釈付": "무대 일부가 가려지는 등 안내 조건이 붙을 수 있는 좌석입니다.",
    "立見": "좌석 없이 서서 관람하는 구역입니다.",
    "本人確認": "입장 또는 신청 시 본인 확인이 있을 수 있습니다.",
    "リセール": "공식 재판매 창구와 이용 조건을 확인하세요.",
    "電子チケット": "스마트폰 앱이나 웹에서 표시하는 티켓입니다.",
    "整理番号": "입장 순서를 정하는 번호입니다.",
    "税込": "소비세가 포함된 가격입니다.",
    "受付終了": "해당 접수는 종료됐다는 표기입니다.",
}

_JP_DATE = r"(?:(?P<year>[0-9]{4})年\s*)?(?P<month>[0-9]{1,2})月\s*(?P<day>[0-9]{1,2})日"
_SLASH_DATE = r"(?:(?P<slash_year>[0-9]{4})/)?(?P<slash_month>[0-9]{1,2})/(?P<slash_day>[0-9]{1,2})"
_DATE = rf"(?<![0-9/])(?:{_JP_DATE}|{_SLASH_DATE})(?![0-9/])"
_TIME = r"(?:[01]?[0-9]|2[0-3]):[0-5][0-9](?![0-9])"
_WINDOW_TIME = r"(?:[01]?[0-9]|2[0-4]):[0-5][0-9](?![0-9])"
_NUM = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?"
_PRICE = re.compile(rf"(?<![0-9,.])(?:¥\s*(?P<prefix>{_NUM})|(?P<suffix>{_NUM})[ \t]*円)(?![0-9,.])")
_TAX = r"税込(?:み)?|税抜(?:き)?|税別"
_TAX_AFTER = re.compile(rf"[ \t]*(?:\([ \t]*(?P<wrapped>{_TAX})[ \t]*\)|(?P<bare>{_TAX}))")
_TAX_BEFORE = re.compile(rf"(?:\([ \t]*(?P<wrapped>{_TAX})[ \t]*\)|(?P<bare>{_TAX}))[ \t]*$")
_WINDOW_MARKERS = re.compile(r"受付|抽選|先着|一般発売|申込|申し込み")
_CLOSED = re.compile(r"(?:受付[ \t]*終了|販売[ \t]*終了|完売|公演中止)(?![ \t]*(?:予定|の場合|時刻|まで|前|後))")
_FC_ONLY = re.compile(
    r"(?:FC|ファンクラブ)[ \t]*(?:会員[ \t]*)?限定(?![ \t]*(?:の?先行|ではない))"
    r"|一般発売[ \t]*(?:は|が)?[ \t]*(?:なし|無し|ありません)",
    re.I,
)
_PUBLIC = re.compile(r"一般公開|入場無料|どなたでも|誰でも|一般発売[ \t]*(?:中|受付中)")
_DISCLAIMER = "붙여 넣은 공지를 서버 내부에서 분석했습니다. 공식성·게시일·최신 접수 상태는 원문과 대조하세요."


def _date_parts(match: re.Match[str]) -> str | None:
    parts = match.groupdict()
    year = parts["year"] or parts["slash_year"]
    month = int(parts["month"] or parts["slash_month"])
    day = int(parts["day"] or parts["slash_day"])
    try:
        # A leap year lets a yearless February 29 remain a valid date mention.
        parsed = date(int(year) if year else 2000, month, day)
    except ValueError:
        return None
    return parsed.isoformat() if year else parsed.strftime("%m-%d")


def _clock_times(body: str, label: str) -> list[str]:
    return list(dict.fromkeys(
        match.zfill(5)
        for match in re.findall(rf"{label}[ \t:]*({_TIME})", body)
    ))


def _application_windows(body: str) -> list[dict[str, Any]]:
    windows = []
    heading_terms = []
    for line in body.splitlines():
        if not line.strip():
            continue
        markers = list(dict.fromkeys(_WINDOW_MARKERS.findall(line)))
        if not markers and heading_terms and re.match(rf"[ \t]*(?:{_DATE}|[〜~～])", line):
            markers = heading_terms
        heading_terms = []
        deadline_only = re.match(r"[ \t]*[〜~～][ \t]*[0-9]", line)
        if not markers and not deadline_only:
            continue
        dates = []
        for match in re.finditer(_DATE, line):
            parsed = _date_parts(match)
            if parsed is None:
                continue
            time = re.match(rf"[ \t]*(?:\([^)]{{1,8}}\)[ \t]*)?({_WINDOW_TIME})", line[match.end():])
            clock = time[1].zfill(5) if time else None
            if clock and clock.startswith("24:") and clock != "24:00":
                clock = None
            dates.append((match.start(), parsed, clock))
        separators = list(re.finditer(r"[〜~～]", line))
        if separators:
            # Pair endpoints only within the same range, never across separate ranges.
            previous_end = 0
            for index, separator in enumerate(separators):
                next_separator = separators[index + 1].start() if index + 1 < len(separators) else len(line)
                starts = [d for d in dates if previous_end <= d[0] < separator.start()]
                ends = [d for d in dates if separator.end() <= d[0] < next_separator]
                start = starts[-1] if starts else None
                end = ends[0] if ends else None
                if start or end:
                    windows.append(_window(markers, start, end))
                previous_end = end[0] + 1 if end else separator.end()
        elif dates:
            if re.search(r"まで|締切|締め切り|〆切", line):
                windows.append(_window(markers, None, dates[-1]))
            elif re.search(r"から|開始", line):
                windows.append(_window(markers, dates[0], None))
            else:
                windows.append(_window(markers, None, None))
        elif markers:
            if re.search(r"期間|日程|日時", line) and not _CLOSED.search(line):
                heading_terms = markers
            else:
                windows.append(_window(markers, None, None))
    return windows


def _window(
    terms: list[str], start: tuple[int, str, str | None] | None, end: tuple[int, str, str | None] | None,
) -> dict[str, Any]:
    return {
        "terms": terms,
        "opens_date": start[1] if start else None,
        "opens_time": start[2] if start else None,
        "closes_date": end[1] if end else None,
        "closes_time": end[2] if end else None,
    }


def _prices(body: str) -> list[dict[str, Any]]:
    prices = []
    previous_end = 0
    for match in _PRICE.finditer(body):
        raw = (match["prefix"] or match["suffix"]).replace(",", "")
        before = _TAX_BEFORE.search(body[max(previous_end, match.start() - 16):match.start()])
        after = _TAX_AFTER.match(body, match.end())
        # A bare tax marker before the next amount belongs to that next amount.
        if after and after["bare"]:
            next_amount = body[after.end():].lstrip(" \t")
            if _PRICE.match(next_amount):
                after = None
        previous_end = after.end() if after else match.end()
        if len(raw) > 12:
            continue
        amount = float(raw) if "." in raw else int(raw)
        taxes = {m["wrapped"] or m["bare"] for m in (before, after) if m}
        statuses = {"tax_included" if tax.startswith("税込") else "tax_excluded" for tax in taxes}
        prices.append({"amount_jpy": amount, "tax_status": statuses.pop() if len(statuses) == 1 else "unknown"})
    return prices


def parse_notice(text: str) -> dict[str, Any]:
    body = unicodedata.normalize("NFKC", text)
    body = re.sub(r"https?://\S+", " ", body, flags=re.I)
    dates = list(dict.fromkeys(parsed for match in re.finditer(_DATE, body) if (parsed := _date_parts(match))))
    explicit_jst = bool(re.search(r"\bJST\b|日本時間", body, re.I | re.ASCII))
    other_zone = bool(re.search(r"\b(?:UTC|GMT|KST|PST|EST|CST|CET)(?:[+-][0-9:]+)?\b", body, re.I | re.ASCII))
    warnings = [_DISCLAIMER]
    if other_zone:
        timezone_warning = "other_timezone_present"
        warnings.append("JST 외 시간대 표기가 있습니다. 각 시각의 적용 시간대를 원문에서 확인하세요.")
    elif explicit_jst:
        timezone_warning = "explicit_jst"
    else:
        timezone_warning = "assumed_local"
        warnings.append("일본시간 명시가 없어 현지 시각으로만 해석했습니다. 원문에서 시간대를 확인하세요.")
    if any(len(day) == 5 for day in dates):
        warnings.append("연도 미표기 날짜는 월·일만 표시했습니다.")
    if "ドリンク代" in body and re.search(r"ドリンク代[ \t]*別途", body):
        warnings.append("음료비 별도 표기가 있습니다. 실제 금액과 결제 수단은 원문을 확인하세요.")

    if _CLOSED.search(body):
        level, reason = "red", "종료·매진·취소 표기가 있습니다. 해당 접수 창과 회차를 확인하세요."
    elif _FC_ONLY.search(body):
        level, reason = "red", "팬클럽 회원 전용 또는 일반 판매 없음 표기가 있습니다."
    elif re.search(r"先着|抽選|先行|本人確認|国内限定|海外不可|予約制", body, re.I):
        level, reason = "yellow", "접수 방식이나 참가 조건이 있습니다. 한국 거주자 자격과 잔여 여부를 원문에서 확인하세요."
    elif _PUBLIC.search(body):
        level, reason = "green", "붙여 넣은 공지에 일반 공개 또는 참여 가능 표기가 있습니다."
    else:
        level, reason = "yellow", "공개 여부나 참여 자격을 판단할 명시적인 안내가 부족합니다."

    return {
        "dates_and_times": {
            "dates": dates,
            "doors": _clock_times(body, "開場"),
            "starts": _clock_times(body, "開演"),
            "application_windows": _application_windows(body),
            "timezone_warning": timezone_warning,
        },
        "prices": _prices(body),
        "glossary_hits": [
            {"term": term, "explanation_ko": explanation}
            for term, explanation in GLOSSARY.items()
            if re.search(re.escape(term).replace("FC先行", "FC[ \t]*先行").replace("受付終了", "受付[ \t]*終了"), body, re.I)
        ],
        "participation_signal": level,
        "signal_reason_ko": reason,
        "next_action_ko": "공식 원문에서 적용 회차와 마감, 본인 확인 및 해외 신청·결제 조건을 대조하세요.",
        "warnings": warnings,
    }
