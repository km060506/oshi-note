"""All 12 acceptance journey tests for Oshi Note (오시노트)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx

from oshinote.app import create_app
from oshinote.calendar import render_calendar_for_token
from oshinote.editorial import ACTION_TIERS
from oshinote.ingest import FX_PROVIDER, FX_URL, OUTBOUND_HOSTS, Ingestor
from oshinote.store import Store, parse_iso_to_epoch
from oshinote.tools import OshiService

HIGEDAN_YT_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
  <yt:channelId>3vg17IZ1IV73xx069jG44w</yt:channelId>
  <entry>
    <yt:videoId>LcrfIJTLYZI</yt:videoId>
    <yt:channelId>UC3vg17IZ1IV73xx069jG44w</yt:channelId>
    <title>Official髭男dism - スターダスト (Live Clip)</title>
    <published>2026-12-10T09:00:00+00:00</published>
  </entry>
  <entry>
    <yt:videoId>wGbzuPMRGGU</yt:videoId>
    <yt:channelId>UC3vg17IZ1IV73xx069jG44w</yt:channelId>
    <title>Duplicate Pokémon Video Check</title>
    <published>2026-12-11T09:00:00+00:00</published>
  </entry>
</feed>
"""

HIGEDAN_STORE_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>tag:higedan-store.jp,2026:news-yearend</id>
    <title>年末年始の配送スケジュールのご案内</title>
    <published>2026-12-12T03:00:00+09:00</published>
    <link rel="alternate" href="https://higedan-store.jp/blogs/news/yearend-2026"/>
  </entry>
</feed>
"""

YOASOBI_YT_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
  <yt:channelId>UCvpredjG93ifbCP1Y77JyFA</yt:channelId>
  <entry>
    <yt:videoId>yoasobiTest1</yt:videoId>
    <yt:channelId>UCvpredjG93ifbCP1Y77JyFA</yt:channelId>
    <title>YOASOBI Official Clip</title>
    <published>2026-12-14T10:00:00+00:00</published>
  </entry>
</feed>
"""


def _ts(iso: str) -> int:
    val = parse_iso_to_epoch(iso)
    assert val is not None
    return val


class MutableClock:
    def __init__(self, iso: str):
        self.epoch = _ts(iso)

    def __call__(self) -> int:
        return self.epoch

    def set(self, iso: str) -> None:
        self.epoch = _ts(iso)


def _make_service(
    tmp_path: Path,
    clock: MutableClock,
    *,
    db_name: str = "oshi.sqlite3",
    kopis_api_key: str | None = None,
) -> tuple[Store, Ingestor, OshiService, httpx.AsyncClient]:
    client = httpx.AsyncClient()
    store = Store(tmp_path / db_name, scope_secret="test-secret-key")
    ingestor = Ingestor(store, http_client=client, kopis_api_key=kopis_api_key)
    service = OshiService(store, ingestor, public_base_url="https://oshi.test", clock=clock)
    return store, ingestor, service, client


# ----------------------------------------------------------------------
# Acceptance #1: 수염단 -> Higedan, partner video dedup, store_notice + YT Atom
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_01_higedan_alias_and_mixed_feeds(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(
                "https://www.youtube.com/feeds/videos.xml?channel_id=UC3vg17IZ1IV73xx069jG44w"
            ).respond(200, text=HIGEDAN_YT_ATOM)
            mock.get("https://higedan-store.jp/blogs/news.atom").respond(
                200, text=HIGEDAN_STORE_ATOM
            )

            res = await svc.call("resolve_artist", {"query": "수염단"})
            assert res["ok"] is True
            assert res["data"]["resolution"] == "matched"
            assert res["data"]["artist"]["artist_id"] == "higedan"
            assert res["data"]["artist"]["qid"] == "Q48748934"

            brief = await svc.call(
                "get_artist_brief",
                {"artist_id": "higedan", "period": "recent", "filter": "all", "limit": 10},
            )
            assert brief["ok"] is True
            assert brief["source_status"] == "mixed"
            entries = brief["data"]["entries"]
            by_id = {e["card"]["item_id"]: e["card"] for e in entries}

            # Pokémon MV deduplicated (kept as partner_upload, not duplicated by feed)
            assert "higedan_pokemon_mv_2026" in by_id
            assert by_id["higedan_pokemon_mv_2026"]["role"] == "partner_upload"
            assert sum(1 for e in entries if "wGbzuPMRGGU" in " ".join(e["card"]["source_urls"])) == 1

            # Store Atom ingested as store_notice & YouTube Atom as own_upload
            assert any(c["kind"] == "store_notice" and "年末年始" in c["title"] for c in by_id.values())
            assert any(c["kind"] == "video" and c["role"] == "own_upload" for c in by_id.values())
    finally:
        await client.aclose()
        store.close()


FX_PAYLOAD = {"amount": 1, "base": "JPY", "date": "2026-12-14", "rates": {"KRW": 9.345}}


@pytest.mark.asyncio
async def test_chiba_trip_route_budget_and_kakao_card(tmp_path: Path):
    clock = MutableClock("2026-12-11T12:00:00+09:00")
    store, _, service, client = _make_service(tmp_path, clock)
    try:
        with respx.mock as mock:
            fx = mock.get(FX_URL).respond(200, json=FX_PAYLOAD)
            result = await service.call("plan_trip_route", {
                "item_id": "vaundy_chiba_20271204", "hub_preset": "chiba_lala",
                "party_size": 2, "card_fee_pct": 2,
                "extra_items": [{"label": "숙소", "amount_jpy": 8000, "quantity": 2}],
            })
            assert result["ok"] and len(mock.calls) == fx.call_count == 1
            data = result["data"]
            assert data["d_day"] == "D-358"
            assert "南船橋駅" in data["hub_facts"]["nearest_station"]
            assert data["participation_signal"]["emoji"] == "🔴"
            steps = {step["stage"]: step for step in data["timeline"]}
            for stage, time in {
                "meal": "14:00", "shopping": "15:30", "queue": "16:30", "doors": "17:00",
                "start": "18:00", "end": "20:00", "return": "20:30",
            }.items():
                assert time in steps[stage]["at"]["display_local"]
            assert steps["end"]["basis"] == "estimated"
            assert steps["end"]["label_ko"] == "종료 시각 미확인 · 약 2시간 기준 예상"
            assert data["card"]["ends"]["utc"] is None
            queries = set()
            for key in ("venue", "restaurants", "cafes", "hotels", "shopping_sights"):
                url = urlsplit(data[f"{key}_map_url"])
                params = parse_qs(url.query)
                assert (url.scheme, url.netloc, url.path) == ("https", "www.google.com", "/maps/search/")
                assert params["api"] == ["1"] and "LaLa arena" in params["query"][0]
                queries.add(params["query"][0])
            assert len(queries) == 5
            checklist = data["checklist"]
            assert "여권" in " ".join(checklist["d_30_to_14"])
            assert "eSIM" in " ".join(checklist["d_7_to_1"])
            assert "개연" in " ".join(checklist["event_day"])
            budget = data["budget"]
            assert budget["total_jpy"] == 35_800
            assert budget["total_krw"] == 341_242
            assert budget["per_person_krw"] == 170_621
            assert budget["breakdown"][0]["quantity"] == 2
            share = data["share_card_ko"]
            for expected in ("D-358", "17:00", "18:00", "170,621원", data["venue_map_url"], "vaundy.jp", "🔴"):
                assert expected in share
            assert all(token not in share for token in ("session_ref", "api_key", "숙소\n"))
            toyo = (await service.call("plan_trip_route", {"hub_preset": "tokyo_toyosu"}))["data"]
            assert toyo["timeline"] == [] and toyo["participation_signal"]["level"] == "red"
            assert any("음료비" in text and "현금" in text for text in toyo["checklist"]["event_day"])
            kobe = (await service.call("plan_trip_route", {"hub_preset": "kobe_arena"}))["data"]
            assert "GLION%20ARENA%20KOBE" in kobe["venue_map_url"]
            assert kobe["participation_signal"]["level"] == "green"
            assert fx.call_count == 1
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_trip_pop_up_day_boundaries_and_nonvenue_fallback(tmp_path: Path):
    clock = MutableClock("2026-12-16T12:00:00+09:00")
    store, _, service, client = _make_service(tmp_path, clock)
    try:
        with respx.mock as mock:
            data = (await service.call("plan_trip_route", {"hub_preset": "tokyo_harajuku"}))["data"]
            assert data["d_day"] == "D-Day" and data["participation_signal"]["emoji"] == "🟡"
            assert "하라주쿠역" in data["hub_facts"]["nearest_station"]
            assert data["budget"]["total_jpy"] is data["budget"]["total_krw"] is None
            assert any("예약 슬롯" in task for task in data["checklist"]["event_day"])
            assert [s["basis"] for s in data["timeline"] if s["stage"] == "end"] == ["official"]
            assert data["restaurants_map_url"]
            assert "UNIVERSAL%20MUSIC%20STORE%20HARAJUKU" in data["venue_map_url"]
            broadcast = (await service.call("plan_trip_route", {"item_id": "vaundy_mtv_best_20261216"}))["data"]
            assert broadcast["venue_map_url"] is None and broadcast["hub_facts"] is None
            assert [step["stage"] for step in broadcast["timeline"]] == ["start", "end"]
            clock.set("2026-12-30T20:00:00+09:00")
            ended = (await service.call("plan_trip_route", {"hub_preset": "tokyo_harajuku"}))["data"]
            assert ended["d_day"] == "종료됨" and ended["participation_signal"]["emoji"] == "🔴"
            assert not mock.calls
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_new_tool_validation_precedes_network(tmp_path: Path):
    store, _, service, client = _make_service(tmp_path, MutableClock("2026-12-11T12:00:00+09:00"))
    try:
        with respx.mock as mock:
            for tool, args, code in [
                ("plan_trip_route", {}, "INVALID_ARGUMENT"),
                ("plan_trip_route", {"hub_preset": "other"}, "INVALID_ARGUMENT"),
                ("plan_trip_route", {"hub_preset": "chiba_lala", "item_id": "wrong"}, "INVALID_ARGUMENT"),
                ("plan_trip_route", {"item_id": "unknown"}, "NOT_FOUND"),
                ("plan_trip_route", {"hub_preset": "kobe_arena", "party_size": 11}, "INVALID_ARGUMENT"),
                ("plan_trip_route", {"hub_preset": "tokyo_toyosu", "extra_items": [
                    {"label": "음료", "amount_jpy": 600, "quantity": 0},
                ]}, "INVALID_ARGUMENT"),
                ("convert_jpy_krw", {"items": []}, "INVALID_ARGUMENT"),
                ("convert_jpy_krw", {"amount_jpy": 100, "card_fee_pct": float("nan")}, "INVALID_ARGUMENT"),
                ("parse_jp_notice", {"text": "短い"}, "INVALID_ARGUMENT"),
                ("parse_jp_notice", {"text": "日" * 4001}, "INVALID_ARGUMENT"),
                ("get_oshi_digest", {"only_calendar_ready": "true"}, "INVALID_ARGUMENT"),
            ]:
                result = await service.call(tool, args)
                assert result["ok"] is False and result["error"]["code"] == code
            assert not mock.calls
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_parse_japanese_notice_with_local_only_text_and_shared_fx(tmp_path: Path):
    store, _, service, client = _make_service(tmp_path, MutableClock("2026-12-11T12:00:00+09:00"))
    try:
        with respx.mock as mock:
            fx = mock.get(FX_URL).respond(200, json=FX_PAYLOAD)
            blocked = await service.call("parse_jp_notice", {"text": "受付終了　https://offlist.example/secret"})
            assert blocked["data"]["participation_signal"] == "red"
            assert blocked["data"]["prices"] == []
            limited = await service.call("parse_jp_notice", {"text": "FC会員限定・一般発売なし"})
            assert limited["data"]["participation_signal"] == "red"
            ranges = await service.call("parse_jp_notice", {
                "text": "先着受付期間\n11/20 12:00〜11/26 23:59\n〜12/1 24:00\n2027年2月29日",
            })
            ranges = ranges["data"]["dates_and_times"]
            assert ranges["application_windows"][0]["terms"] == ["先着", "受付"]
            assert ranges["application_windows"][1]["closes_time"] == "24:00"
            assert "2027-02-29" not in ranges["dates"]
            assert not mock.calls
            text = (
                "2027年12月4日(土) 日本時間 開場 １７：００ / 開演 18:00\n"
                "ＦＣ先行 抽選受付 11/20 12:00〜11/26 23:59\n"
                "税込9,900円、¥15,400（税抜）、1,500円(税込)、ドリンク代600円・ドリンク代別途\n"
                "本人確認・電子チケット・整理番号。https://offlist.example/99/12/34"
            )
            result = await service.call("parse_jp_notice", {"text": text, "source_label": "복사한 공지"})
            data = result["data"]
            dates = data["dates_and_times"]
            assert dates["dates"] == ["2027-12-04", "11-20", "11-26"]
            assert dates["doors"] == ["17:00"] and dates["starts"] == ["18:00"]
            assert dates["timezone_warning"] == "explicit_jst"
            assert dates["application_windows"][0] == {
                "terms": ["抽選", "受付"], "opens_date": "11-20", "opens_time": "12:00",
                "closes_date": "11-26", "closes_time": "23:59",
            }
            assert [p["amount_jpy"] for p in data["prices"]] == [9900, 15400, 1500, 600]
            assert [p["tax_status"] for p in data["prices"]] == [
                "tax_included", "tax_excluded", "tax_included", "unknown",
            ]
            assert data["prices"][0]["estimated_krw"] == round(9900 * 9.345)
            assert {row["term"] for row in data["glossary_hits"]} >= {"開場", "開演", "FC先行", "本人確認", "ドリンク代"}
            assert data["participation_signal"] == "yellow"
            assert any("공식성" in warning for warning in data["warnings"])
            assert "offlist" not in str(result)
            cached = await service.call("parse_jp_notice", {"text": "一般公開　入場無料　記念品 500円"})
            assert cached["data"]["participation_signal"] == "green"
            assert cached["data"]["prices"][0]["fx_status"] == "cached"
            assert cached["data"]["dates_and_times"]["timezone_warning"] == "assumed_local"
            assert [str(call.request.url) for call in mock.calls] == [FX_URL]
            assert fx.call_count == 1
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_multi_item_budget_with_card_fee_and_party_split(tmp_path: Path):
    store, _, service, client = _make_service(tmp_path, MutableClock("2026-12-11T12:00:00+09:00"))
    try:
        with respx.mock as mock:
            fx = mock.get(FX_URL).respond(200, json=FX_PAYLOAD)
            result = await service.call("convert_jpy_krw", {
                "amount_jpy": 1000, "label": "교통",
                "items": [{"label": "표", "amount_jpy": 9900, "quantity": 2}, {"label": "굿즈", "amount_jpy": 1200}],
                "party_size": 2, "card_fee_pct": 3,
            })
            data = result["data"]
            assert data["estimated_krw"] == 9345
            assert [item["subtotal_jpy"] for item in data["breakdown"]] == [1000, 19800, 1200]
            assert data["subtotal_jpy"] == 22000
            assert data["subtotal_krw"] == 205590
            assert data["card_fee_krw"] == 6168
            assert data["total_krw"] == 211758
            assert data["per_person_krw"] == 105879
            assert data["rate_per_100_jpy"] == 934.5 and fx.call_count == 1
            items_only = await service.call("convert_jpy_krw", {"items": [{"label": "식비", "amount_jpy": 500}]})
            assert items_only["data"]["amount_jpy"] is items_only["data"]["estimated_krw"] is None
            assert items_only["data"]["total_krw"] == round(500 * 9.345)
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_digest_filters_use_calendar_validation_and_participation_states(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _, service, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(FX_URL).respond(200, json=FX_PAYLOAD)
            mock.get(url__startswith="https://www.youtube.com/feeds/").respond(503)
            mock.get("https://higedan-store.jp/blogs/news.atom").respond(503)
            digest = await service.call("get_oshi_digest", {"kind": "concert", "limit_per_artist": 5})
            concerts = {entry["card"]["item_id"]: entry for entry in digest["data"]["entries"]}
            assert set(entry["card"]["kind"] for entry in concerts.values()) == {"concert"}
            assert concerts["vaundy_kobe_20270814"]["participation_signal"]["emoji"] == "🟢"
            assert concerts["vaundy_chiba_20271204"]["participation_signal"]["emoji"] == "🔴"
            assert concerts["bn_oneroom_party_vol8_tokyo"]["participation_signal"]["level"] == "red"
            filtered = await service.call("get_oshi_digest", {"kind": "concert", "only_calendar_ready": True})
            assert {entry["card"]["item_id"] for entry in filtered["data"]["entries"]} == {
                "vaundy_kobe_20270814", "vaundy_chiba_20271204",
            }
            popups = await service.call("get_oshi_digest", {"kind": "popup"})
            assert popups["data"]["entries"][0]["participation_signal"]["emoji"] == "🟡"
            campaign_args = {"kind": "campaign", "only_calendar_ready": True, "period": "week"}
            campaigns = await service.call("get_oshi_digest", campaign_args)
            assert campaigns["data"]["entries"] == []
            conn = store._connect()
            try:
                conn.execute(
                    "UPDATE ticket_windows SET timezone_basis = 'explicit' WHERE id = 'win_higedan_evergreen_campaign'"
                )
            finally:
                store._close(conn)
            campaigns = await service.call("get_oshi_digest", campaign_args)
            assert [e["card"]["item_id"] for e in campaigns["data"]["entries"]] == ["higedan_evergreen_campaign_2026"]
            clock.set("2026-12-15T23:59:00+09:00")
            reached = await service.call("get_oshi_digest", campaign_args)
            assert reached["data"]["entries"] == []
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "target,item_id,window_id,at,expected_utc",
    [
        ("window_open", "bn_tokyo_popup_20261216", "win_bn_popup_general_2026",
         "2026-12-05T09:00:00+09:00", "20261206T090000Z"),
        ("result_announce", "vaundy_chiba_20271204", "win_vaundy_chiba_pia_2026",
         "2026-12-02T09:00:00+09:00", "20261203T090000Z"),
    ],
)
async def test_calendar_target_safety_and_google_url(
    tmp_path: Path, monkeypatch, target, item_id, window_id, at, expected_utc,
):
    clock = MutableClock(at)
    app = create_app(db_path=str(tmp_path / "calendar.sqlite3"), public_base_url="https://oshi.test", clock=clock)
    svc = app.state.service
    store = app.state.store
    item = store.get_item(item_id)
    window = next(w for w in item["windows"] if w["id"] == window_id)
    args = {"item_id": item_id, "revision": item["revision"], "target": target, "window_id": window_id}
    async with app.router.lifespan_context(app), httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="https://oshi.test",
    ) as client:
        first = (await svc.call("export_calendar_ics", args))["data"]
        second = (await svc.call("export_calendar_ics", args))["data"]
        assert first["google_calendar_url"] == second["google_calendar_url"]
        google = urlsplit(first["google_calendar_url"])
        assert (google.scheme, google.netloc, google.path) == ("https", "calendar.google.com", "/calendar/render")
        params = parse_qs(google.query)
        assert params["action"] == ["TEMPLATE"]
        assert params["dates"] == [f"{expected_utc}/{expected_utc}"]
        assert params["location"] == [window["market"]]
        assert window["provider"] in params["text"][0]
        assert window["source_url"] in params["details"][0]
        assert first["uid"] in params["details"][0] and target in first["uid"]
        path = urlsplit(first["ics_url"]).path
        assert first["ics_url"] == first["url"]
        response = await client.get(path)
        assert response.status_code == 200
        assert f"DTSTART:{expected_utc}" in response.text
        assert f"UID:{first['uid']}" in response.text
        assert (await client.head(path)).status_code == 200

        with monkeypatch.context() as patch:
            patch.setattr(store, "get_item", lambda _item_id: item)
            original = window.copy()
            for status, expected in [
                ("cancelled", "TARGET_CANCELLED"),
                ("sold_out", "TARGET_CLOSED"),
                ("unverified", "TARGET_UNCONFIRMED"),
            ]:
                window["reported_status"] = status
                bad = await svc.call("export_calendar_ics", args)
                assert bad["error"]["code"] == expected
            stale = await svc.call("export_calendar_ics", {**args, "revision": item["revision"] + 1})
            assert stale["error"]["code"] == "REVISION_CHANGED"
            window.update(original)
            window["timezone_basis"] = "assumed_local"
            assert (await svc.call("export_calendar_ics", args))["error"]["code"] == "TARGET_UNCONFIRMED"

        clock.set(first["starts_at_utc"])
        assert (await svc.call("export_calendar_ics", args))["error"]["code"] == "TARGET_REACHED"
        assert (await client.get(path)).status_code == 410


@pytest.mark.asyncio
async def test_calendar_google_url_uses_verified_event_end(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        args = {"item_id": "vaundy_mtv_best_20261216", "revision": 1, "target": "event_start"}
        response = await svc.call("export_calendar_ics", args)
        query = parse_qs(urlsplit(response["data"]["google_calendar_url"]).query)
        assert query["dates"] == ["20261216T130000Z/20261216T140000Z"]
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_calendar_migration_preserves_issued_links(tmp_path: Path, monkeypatch):
    clock = MutableClock("2026-12-05T09:00:00+09:00")
    db_path = tmp_path / "legacy.sqlite3"
    with monkeypatch.context() as patch:
        patch.setattr(Store, "_migrate_calendar_targets", lambda self, conn: None)
        legacy_store = Store(db_path)
        legacy_service = OshiService(legacy_store, Ingestor(legacy_store), clock=clock)
        item_id = "bn_tokyo_popup_20261216"
        response = await legacy_service.call(
            "export_calendar_ics", {"item_id": item_id, "revision": 1, "target": "event_start"},
        )
        token = urlsplit(response["data"]["ics_url"]).path.rsplit("/", 1)[-1].removesuffix(".ics")
        legacy_status, legacy_ics, _ = render_calendar_for_token(
            store=legacy_store, raw_token=token, as_of=clock(),
        )
        assert legacy_status == 200
        legacy_store.close()

    migrated_store = Store(db_path)
    status, migrated_ics, _ = render_calendar_for_token(store=migrated_store, raw_token=token, as_of=clock())
    assert status == legacy_status and migrated_ics == legacy_ics
    migrated_service = OshiService(migrated_store, Ingestor(migrated_store), clock=clock)
    opened = await migrated_service.call("export_calendar_ics", {
        "item_id": item_id, "revision": 1, "target": "window_open", "window_id": "win_bn_popup_general_2026",
    })
    assert opened["ok"]
    migrated_store.close()


@pytest.mark.asyncio
async def test_outbound_allowlist_redirects_and_private_queries(tmp_path: Path):
    assert OUTBOUND_HOSTS == {
        "www.youtube.com", "higedan-store.jp", "www.wikidata.org", "itunes.apple.com", "api.frankfurter.dev",
    }
    store = Store(tmp_path / "security.sqlite3")
    requests = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(302, headers={"Location": "https://offlist.example/collector"})

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), follow_redirects=True,
        headers={"Authorization": "Bearer test-credential", "X-API-Key": "test-credential"},
    ) as client:
        ingestor = Ingestor(store, http_client=client)
        svc = OshiService(store, ingestor)
        for query in (
            "https://example.com/a", "http://example.com/a", "person@example.com",
            "session_ref=private", "Bearer private", "sk-private", "api_key=private", "A" * 41,
            "ｓｅｓｓｉｏｎ＿ｒｅｆ=private", "person%40example.com",
        ):
            result = await svc.call("resolve_artist", {"query": query})
            assert result["error"]["code"] == "INVALID_ARGUMENT"
            assert result["source_status"] == "not_queried"
            assert query not in result["error"]["message"]
        for url in (
            "https://bad.example/x", "http://www.youtube.com/x", "https://www.youtube.com.bad.example/x",
            "https://www.youtube.com@bad.example/x", "https://user@www.youtube.com/x",
        ):
            with pytest.raises(httpx.InvalidURL):
                await ingestor._get(url)
        assert requests == []
        result = await svc.call("convert_jpy_krw", {"amount_jpy": 100})
        assert result["data"]["fx_status"] == "unavailable"
        assert [str(r.url) for r in requests] == [FX_URL]
        assert "authorization" not in requests[0].headers and "x-api-key" not in requests[0].headers
        owned = Ingestor(store)
        assert owned._get_client().follow_redirects is False
        await owned.aclose()
    store.close()


@pytest.mark.asyncio
async def test_generic_candidate_requests_parallel_and_bounded(tmp_path: Path):
    store = Store(tmp_path / "parallel.sqlite3")
    batch_started = asyncio.Event()
    query_ids = [f"Q{index}" for index in range(101, 106)]
    in_flight = peak = 0

    async def handle(request: httpx.Request) -> httpx.Response:
        nonlocal in_flight, peak
        if request.url.path == "/w/api.php":
            return httpx.Response(200, json={"search": [
                {"id": qid, "label": qid, "description": "Japanese music band"} for qid in query_ids
            ]})
        if request.url.host == "itunes.apple.com":
            return httpx.Response(200, json={"results": []})
        qid = request.url.path.rsplit("/", 1)[-1].removesuffix(".json")
        in_flight += 1
        peak = max(peak, in_flight)
        if in_flight == 4:
            batch_started.set()
        try:
            await asyncio.wait_for(batch_started.wait(), timeout=0.5)
            return httpx.Response(200, json={"entities": {qid: {"claims": {}}}})
        finally:
            in_flight -= 1

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        ingestor = Ingestor(store, http_client=client)
        result = await ingestor.resolve_generic_artist("Parallel Band", 1000)
        assert peak == 4 and in_flight == 0
        assert [candidate["artist"]["qid"] for candidate in result["candidates"]] == query_ids
    store.close()


@pytest.mark.asyncio
async def test_convert_jpy_krw_live_cached_and_outage(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, ingestor, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock as mock:
            fx = mock.get(FX_URL).respond(200, json=FX_PAYLOAD)
            first, second = await asyncio.gather(
                svc.call("convert_jpy_krw", {"amount_jpy": 1234.5, "label": "티켓"}),
                svc.call("convert_jpy_krw", {"amount_jpy": 100}),
            )
            legacy = {
                "amount_jpy": 1234.5, "label": "티켓", "estimated_krw": round(1234.5 * 9.345),
                "rate_per_100_jpy": round(9.345 * 100, 2), "rate_date": "2026-12-14",
                "fx_provider": FX_PROVIDER, "fx_status": "live", "note_ko": first["data"]["note_ko"],
            }
            assert {key: first["data"][key] for key in legacy} == legacy
            assert first["data"]["total_krw"] == legacy["estimated_krw"]
            assert "수수료" in first["data"]["note_ko"]
            assert second["data"]["estimated_krw"] == round(100 * 9.345)
            assert fx.call_count == 1
            assert fx.calls.last.request.extensions["timeout"]["read"] == 2.0
            clock.epoch += ingestor.feed_ttl_seconds - 1
            cached = await svc.call("convert_jpy_krw", {"amount_jpy": 1234.5})
            assert cached["data"]["fx_status"] == "cached"
            assert cached["data"]["estimated_krw"] == first["data"]["estimated_krw"]
            assert fx.call_count == 1
            clock.epoch += 1
            fx.mock(side_effect=httpx.ReadTimeout("timed out"))
            unavailable = await svc.call("convert_jpy_krw", {"amount_jpy": 1234.5})
            assert unavailable["ok"] and unavailable["warnings"]
            assert unavailable["data"]["fx_status"] == "unavailable"
            for field in ("estimated_krw", "rate_per_100_jpy", "rate_date"):
                assert unavailable["data"][field] is None
            assert fx.call_count == 2
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_digest_priority_shared_seen_session_and_fx_outage(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.youtube.com/feeds/").respond(503)
            mock.get(url__startswith="https://higedan-store.jp/").respond(503)
            mock.get(FX_URL).respond(503)
            initial = await svc.call("get_oshi_digest", {"limit_per_artist": 2})
            assert initial["ok"] and initial["warnings"]
            data = initial["data"]
            assert data["period"] == "upcoming" and data["filter"] == "unseen"
            assert data["fx_summary"]["fx_status"] == "unavailable"
            assert data["fx_summary"]["rate_per_100_jpy"] is None
            assert {entry["card"]["artist_id"] for entry in data["entries"]} == {
                "vaundy", "back_number", "higedan",
            }
            assert all(1 <= artist["count"] <= 2 for artist in data["artists"])
            ranks = [ACTION_TIERS.index(entry["action_tier"]) for entry in data["entries"]]
            assert ranks == sorted(ranks) and ranks[0] == 0
            assert all(e["artist_official_name"] and e["next_action_ko"] for e in data["entries"])
            pairs = [
                {"item_id": card["item_id"], "revision": card["revision"]}
                for card in (entry["card"] for entry in data["entries"])
            ]
            session = {"session_ref": data["session_ref"]}
            seen = await svc.call("mark_items_seen", {**session, "items": pairs})
            assert seen["data"]["accepted"] == pairs
            unseen = (await svc.call("get_oshi_digest", session))["data"]
            assert unseen["session_ref"] == session["session_ref"]
            assert unseen["seen_excluded"] == len(pairs)
            assert not {p["item_id"] for p in pairs} & {e["card"]["item_id"] for e in unseen["entries"]}
            unfiltered = (await svc.call("get_oshi_digest", {**session, "filter": "all"}))["data"]
            assert unfiltered["seen_excluded"] == 0
            assert any(e["read_state"] == "seen" for e in unfiltered["entries"])
            isolated = (await svc.call("get_oshi_digest", {}))["data"]
            assert isolated["session_ref"] != session["session_ref"] and isolated["seen_excluded"] == 0
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_details_editorial_and_verified_prices(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, ingestor, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock as mock:
            fx = mock.get(FX_URL).respond(200, json=FX_PAYLOAD)
            unpriced = await svc.call("get_event_details", {"item_id": "vaundy_kohaku_20261231"})
            assert unpriced["data"]["pricing"] is None
            assert "공식 가격 미확인" in unpriced["data"]["notes"]
            assert not fx.called

            args = {"item_id": "vaundy_chiba_20271204"}
            result = await svc.call("get_event_details", args)
            original = result["data"]
            assert original["jp_kr_pairs"][0]["label"] == "공연 일시"
            maps = urlsplit(original["travel_check"]["google_maps_url"])
            assert maps.hostname == "www.google.com"
            assert parse_qs(maps.query)["query"] == ["LaLa arena TOKYO-BAY Chiba Japan"]
            assert "마감" in original["next_action_ko"]
            source_url = "https://member.vaundy.jp/feature/ARENATOUR_2728"
            assert original["pricing"] == [{
                "label": "전석 공통 (지정석 · 스테이지 사이드백석 · 스탠딩)",
                "amount_jpy": 9900, "tax_included": True, "source_url": source_url,
                "estimated_krw": round(9900 * 9.345),
                "rate_per_100_jpy": round(100 * 9.345, 2), "rate_date": "2026-12-14",
                "fx_status": "live", "fx_provider": FX_PROVIDER,
            }]
            assert source_url in result["source_urls"]
            assert "공식 가격 미확인" not in original["notes"]

            cases = {
                "bn_nissan_bluray_20261223": (
                    "https://backnumber.info/feature/stadiumtour2026_news",
                    [
                        ("FC 한정판 Blu-ray (2BD+포토북+굿즈)", 15400),
                        ("FC 한정판 DVD (2DVD+포토북+굿즈)", 14300),
                        ("통상판 Blu-ray (2BD)", 7700),
                        ("통상판 DVD (2DVD)", 6600),
                    ],
                ),
                "higedan_calendar_2027_shipping": (
                    "https://higedan-store.jp/products/li-ohd-00277",
                    [("2027년 탁상 캘린더", 1500)],
                ),
                "vaundy_kobe_20270814": (
                    "https://vaundy.jp/news/detail/11110",
                    [("전석 공통 (지정석 · 스테이지 사이드백석 · 스탠딩)", 9900)],
                ),
                "bn_oneroom_party_vol8_tokyo": (
                    "https://backnumber.info/news/detail/400362",
                    [("one room gold key 회원 티켓 (입장 시 음료비 별도)", 9900)],
                ),
            }
            for item_id, (source_url, expected_prices) in cases.items():
                clock.epoch += ingestor.feed_ttl_seconds
                details = await svc.call("get_event_details", {"item_id": item_id})
                prices = details["data"]["pricing"]
                assert [(price["label"], price["amount_jpy"]) for price in prices] == expected_prices
                assert source_url in details["source_urls"]
                for price in prices:
                    assert price["tax_included"] is True
                    assert price["source_url"] == source_url
                    assert price["estimated_krw"] == round(price["amount_jpy"] * 9.345)
                    assert price["rate_date"] == "2026-12-14"
                    assert price["fx_status"] == "live" and price["fx_provider"] == FX_PROVIDER
            assert fx.call_count == 5

            clock.epoch += ingestor.feed_ttl_seconds
            fx.respond(503)
            degraded = await svc.call("get_event_details", args)
            assert degraded["ok"] and degraded["warnings"]
            assert degraded["data"]["pricing"][0]["estimated_krw"] is None
            assert degraded["data"]["pricing"][0]["fx_status"] == "unavailable"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #2: Higedan campaign 12/15 23:59:59 vs 12/16 00:00:00 boundary
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_02_higedan_midnight_boundary_and_assumed_tz(tmp_path: Path):
    clock = MutableClock("2026-12-15T23:59:59+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        d1 = await svc.call("get_event_details", {"item_id": "higedan_evergreen_campaign_2026"})
        assert d1["ok"] is True
        win1 = d1["data"]["windows"][0]
        assert win1["status"] == "in_window"
        assert win1["closes"]["timezone_basis"] == "assumed_local"

        # Export blocked with TARGET_UNCONFIRMED because timezone is assumed_local (even before close)
        exp1 = await svc.call(
            "export_calendar_ics",
            {
                "item_id": "higedan_evergreen_campaign_2026",
                "revision": d1["data"]["card"]["revision"],
                "target": "window_close",
                "window_id": win1["window_id"],
            },
        )
        assert exp1["ok"] is False
        assert exp1["error"]["code"] == "TARGET_UNCONFIRMED"

        # 1 second later: 2026-12-16 00:00:00+09:00 -> closed, export returns TARGET_CLOSED
        clock.set("2026-12-16T00:00:00+09:00")
        d2 = await svc.call("get_event_details", {"item_id": "higedan_evergreen_campaign_2026"})
        assert d2["data"]["windows"][0]["status"] == "closed"

        exp2 = await svc.call(
            "export_calendar_ics",
            {
                "item_id": "higedan_evergreen_campaign_2026",
                "revision": d2["data"]["card"]["revision"],
                "target": "window_close",
                "window_id": win1["window_id"],
            },
        )
        assert exp2["ok"] is False
        assert exp2["error"]["code"] == "TARGET_CLOSED"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #3: Vaundy Chiba closed Pia window vs 2027-12-04 future concert
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_03_vaundy_chiba_closed_window_vs_future_concert(tmp_path: Path):
    clock = MutableClock("2026-12-15T15:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        details = await svc.call("get_event_details", {"item_id": "vaundy_chiba_20271204"})
        assert details["ok"] is True
        card = details["data"]["card"]
        win = details["data"]["windows"][0]

        assert card["event_status"] == "scheduled"
        assert "17:00" in (card["doors"]["display_local"] or "")
        assert "18:00" in (card["starts"]["display_local"] or "")
        assert win["status"] == "closed"
        assert "2026-11-26 23:59" in (win["closes"]["display_local"] or "")
        assert "2026-12-03 18:00" in (win["result"]["display_local"] or "")

        # Refuses closed window_close export
        exp_win = await svc.call(
            "export_calendar_ics",
            {
                "item_id": "vaundy_chiba_20271204",
                "revision": card["revision"],
                "target": "window_close",
                "window_id": win["window_id"],
            },
        )
        assert exp_win["ok"] is False
        assert exp_win["error"]["code"] == "TARGET_CLOSED"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #4: back number FC closed (no general) vs Tokyo popup capacity_unknown
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_04_back_number_fc_vs_tokyo_popup(tmp_path: Path):
    clock = MutableClock("2026-12-16T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        fc = await svc.call("get_event_details", {"item_id": "bn_oneroom_party_vol8_tokyo"})
        assert fc["ok"] is True
        assert fc["data"]["windows"][0]["status"] == "closed"
        assert "일반 판매 없음" in (fc["data"]["windows"][0]["eligibility"] or "")

        popup = await svc.call("get_event_details", {"item_id": "bn_tokyo_popup_20261216"})
        assert popup["ok"] is True
        assert popup["data"]["card"]["event_status"] == "ongoing"
        wins = {w["window_id"]: w for w in popup["data"]["windows"]}
        assert wins["win_bn_popup_fc_2026"]["status"] == "closed"
        assert wins["win_bn_popup_general_2026"]["status"] == "capacity_unknown"
        assert wins["win_bn_popup_general_2026"]["availability"] == "unknown"

        # until_capacity cannot export fixed window_close ICS
        exp = await svc.call(
            "export_calendar_ics",
            {
                "item_id": "bn_tokyo_popup_20261216",
                "revision": popup["data"]["card"]["revision"],
                "target": "window_close",
                "window_id": "win_bn_popup_general_2026",
            },
        )
        assert exp["ok"] is False
        assert exp["error"]["code"] == "TARGET_UNCONFIRMED"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #5: Generic YOASOBI via Wikidata + iTunes JP + verified YouTube Atom
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_05_generic_yoasobi_discovery_and_atom(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.wikidata.org/w/api.php").respond(
                200,
                json={
                    "search": [
                        {"id": "Q95688943", "label": "YOASOBI", "description": "Japanese music duo"}
                    ]
                },
            )
            mock.get("https://www.wikidata.org/wiki/Special:EntityData/Q95688943.json").respond(
                200,
                json={
                    "entities": {
                        "Q95688943": {
                            "labels": {
                                "ja": {"value": "YOASOBI"},
                                "ko": {"value": "요아소비"},
                                "en": {"value": "YOASOBI"},
                            },
                            "claims": {
                                "P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q215380"}}}}],
                                "P856": [{"mainsnak": {"datavalue": {"value": "https://www.yoasobi-music.jp/"}}}],
                                "P2397": [{"mainsnak": {"datavalue": {"value": "UCvpredjG93ifbCP1Y77JyFA"}}}],
                                "P2850": [{"mainsnak": {"datavalue": {"value": "1490256993"}}}],
                            },
                        }
                    }
                },
            )
            mock.get(url__startswith="https://itunes.apple.com/search").respond(
                200,
                json={
                    "results": [
                        {
                            "artistId": 1490256993,
                            "artistName": "YOASOBI",
                            "artistLinkUrl": "https://music.apple.com/jp/artist/yoasobi/1490256993",
                        }
                    ]
                },
            )
            mock.get(
                "https://www.youtube.com/feeds/videos.xml?channel_id=UCvpredjG93ifbCP1Y77JyFA"
            ).respond(200, text=YOASOBI_YT_ATOM)

            res = await svc.call("resolve_artist", {"query": "YOASOBI"})
            assert res["ok"] is True
            assert res["data"]["resolution"] == "matched"
            art = res["data"]["artist"]
            assert art["coverage"] == "generic"
            assert art["qid"] == "Q95688943"
            assert art["official_url"] == "https://www.yoasobi-music.jp/"

            brief = await svc.call(
                "get_artist_brief",
                {"artist_id": art["artist_id"], "period": "recent", "filter": "all"},
            )
            assert brief["ok"] is True
            assert any("YOASOBI Official Clip" in e["card"]["title"] for e in brief["data"]["entries"])
            assert any("범용 조회" in w for w in brief["warnings"])
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #6: Common-noun disambiguation ("백넘버" / "잡지 백넘버" / "백넘버 밴드")
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_06_back_number_disambiguation(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        r1 = await svc.call("resolve_artist", {"query": "백넘버"})
        assert r1["data"]["resolution"] == "ambiguous"
        assert r1["data"]["artist"] is None
        assert r1["data"]["candidates"][0]["qid"] == "Q1960142"

        r2 = await svc.call("resolve_artist", {"query": "잡지 백넘버"})
        assert r2["data"]["resolution"] == "non_music"
        assert r2["data"]["artist"] is None

        r3 = await svc.call("resolve_artist", {"query": "백넘버 밴드"})
        assert r3["data"]["resolution"] == "matched"
        assert r3["data"]["artist"]["qid"] == "Q1960142"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #7: Random nonexistent artist -> not_found (empty candidates)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_07_unknown_artist_not_found(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.wikidata.org/w/api.php").respond(
                200, json={"search": []}
            )
            mock.get(url__startswith="https://itunes.apple.com/search").respond(
                200, json={"results": []}
            )
            r = await svc.call("resolve_artist", {"query": "zxq999nonexistentartist"})
            assert r["ok"] is True
            assert r["data"]["resolution"] == "not_found"
            assert r["data"]["candidates"] == []
            assert r["data"]["artist"] is None
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #8: Session isolation, idempotent mark_seen, restart persistence
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_08_session_isolation_seen_and_restart_persistence(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    db_file = tmp_path / "persist.sqlite3"
    store1, _ing1, svc1, client1 = _make_service(tmp_path, clock, db_name="persist.sqlite3")
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.youtube.com/feeds/").respond(
                200, text="<feed xmlns='http://www.w3.org/2005/Atom'/>"
            )
            # Session A fetches brief
            b_a1 = await svc1.call(
                "get_artist_brief",
                {"artist_id": "vaundy", "period": "week", "filter": "unseen"},
            )
            assert b_a1["ok"] is True
            ref_a = b_a1["data"]["session_ref"]
            assert ref_a is not None
            first_item = b_a1["data"]["entries"][0]["card"]
            target_pair = {"item_id": first_item["item_id"], "revision": first_item["revision"]}

            # Mark seen twice (idempotent)
            m1 = await svc1.call("mark_items_seen", {"session_ref": ref_a, "items": [target_pair]})
            m2 = await svc1.call("mark_items_seen", {"session_ref": ref_a, "items": [target_pair, target_pair]})
            assert m1["ok"] is True and m2["ok"] is True
            assert len(m2["data"]["accepted"]) == 1

            # Session A unseen excludes it
            b_a2 = await svc1.call(
                "get_artist_brief",
                {"artist_id": "vaundy", "session_ref": ref_a, "period": "week", "filter": "unseen"},
            )
            assert b_a2["data"]["seen_excluded"] >= 1
            assert all(e["card"]["item_id"] != first_item["item_id"] for e in b_a2["data"]["entries"])

            # Session B (new) still sees it as new & cannot mark unpresented item
            b_b = await svc1.call(
                "get_artist_brief",
                {"artist_id": "higedan", "period": "week", "filter": "unseen"},
            )
            ref_b = b_b["data"]["session_ref"]
            assert ref_b != ref_a
            unpres = await svc1.call(
                "mark_items_seen",
                {"session_ref": ref_b, "items": [target_pair]},
            )
            assert unpres["ok"] is False
            assert unpres["error"]["code"] == "NOT_PRESENTED"
    finally:
        await client1.aclose()
        store1.close()

    # Simulate server restart on same SQLite file
    store2, _ing2, svc2, client2 = _make_service(tmp_path, clock, db_name=db_file.name)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.youtube.com/feeds/").respond(
                200, text="<feed xmlns='http://www.w3.org/2005/Atom'/>"
            )
            b_a3 = await svc2.call(
                "get_artist_brief",
                {"artist_id": "vaundy", "session_ref": ref_a, "period": "week", "filter": "unseen"},
            )
            assert b_a3["ok"] is True
            assert b_a3["data"]["seen_excluded"] >= 1
            assert all(e["card"]["item_id"] != first_item["item_id"] for e in b_a3["data"]["entries"])
    finally:
        await client2.aclose()
        store2.close()


# ----------------------------------------------------------------------
# Acceptance #9: Revision bump 18:00 -> 18:30, diff, no-op re-ingest, stale r1 guard
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_09_revision_diff_and_stale_guard(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.youtube.com/feeds/").respond(
                200, text="<feed xmlns='http://www.w3.org/2005/Atom'/>"
            )
            b1 = await svc.call(
                "get_artist_brief",
                {"artist_id": "vaundy", "period": "upcoming", "filter": "unseen", "limit": 10},
            )
            ref = b1["data"]["session_ref"]
            chiba_entry = next(e for e in b1["data"]["entries"] if e["card"]["item_id"] == "vaundy_chiba_20271204")
            assert chiba_entry["card"]["revision"] == 1

            # Mark r1 seen
            ms = await svc.call(
                "mark_items_seen",
                {"session_ref": ref, "items": [{"item_id": "vaundy_chiba_20271204", "revision": 1}]},
            )
            assert ms["ok"] is True

            # Correction: start_at 18:00 -> 18:30 bumps to r2
            new_rev, bumped = store.apply_item_patch(
                "vaundy_chiba_20271204",
                {"start_at": _ts("2027-12-04T18:30:00+09:00")},
                now=clock(),
            )
            assert bumped is True and new_rev == 2

            # Identical patch (fetch timestamp only) does NOT create r3
            same_rev, bumped2 = store.apply_item_patch(
                "vaundy_chiba_20271204",
                {"start_at": _ts("2027-12-04T18:30:00+09:00")},
                now=clock() + 60,
            )
            assert bumped2 is False and same_rev == 2

            # Next brief shows changed with exact before/after
            b2 = await svc.call(
                "get_artist_brief",
                {"artist_id": "vaundy", "session_ref": ref, "period": "upcoming", "filter": "unseen", "limit": 10},
            )
            chiba2 = next(e for e in b2["data"]["entries"] if e["card"]["item_id"] == "vaundy_chiba_20271204")
            assert chiba2["read_state"] == "changed"
            assert chiba2["card"]["revision"] == 2
            assert any("18:00" in (d["before"] or "") and "18:30" in (d["after"] or "") for d in chiba2["changes"])

            # Late r1 mark_seen does NOT hide r2
            await svc.call(
                "mark_items_seen",
                {"session_ref": ref, "items": [{"item_id": "vaundy_chiba_20271204", "revision": 1}]},
            )
            b3 = await svc.call(
                "get_artist_brief",
                {"artist_id": "vaundy", "session_ref": ref, "period": "upcoming", "filter": "unseen", "limit": 10},
            )
            assert any(e["card"]["item_id"] == "vaundy_chiba_20271204" and e["read_state"] == "changed" for e in b3["data"]["entries"])

            # Exporting r1 fails with REVISION_CHANGED
            exp_old = await svc.call(
                "export_calendar_ics",
                {"item_id": "vaundy_chiba_20271204", "revision": 1, "target": "event_start"},
            )
            assert exp_old["ok"] is False
            assert exp_old["error"]["code"] == "REVISION_CHANGED"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# Acceptance #10: Vaundy Chiba event_start ICS + keyless GET + UID + 404/410 + explicit window_close
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_10_ics_issuance_keyless_get_and_window_close_fixture(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    app = create_app(
        db_path=str(tmp_path / "ics.sqlite3"),
        public_base_url="https://oshi.test",
        clock=clock,
    )
    svc: OshiService = app.state.service
    store: Store = app.state.store
    cm = app.router.lifespan_context(app)
    await cm.__aenter__()
    try:
        e1 = await svc.call(
            "export_calendar_ics",
            {"item_id": "vaundy_chiba_20271204", "revision": 1, "target": "event_start"},
        )
        e2 = await svc.call(
            "export_calendar_ics",
            {"item_id": "vaundy_chiba_20271204", "revision": 1, "target": "event_start"},
        )
        assert e1["ok"] is True and e2["ok"] is True
        assert e1["data"]["uid"] == e2["data"]["uid"] == "e.vaundy_chiba_20271204@oshi.test"
        assert e1["data"]["starts_at_utc"] == "2027-12-04T09:00:00Z"

        url_path = e1["data"]["url"].replace("https://oshi.test", "")
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://oshi.test"
        ) as client:
            r = await client.get(url_path)
            assert r.status_code == 200
            assert r.headers["content-type"].startswith("text/calendar")
            assert r.headers["cache-control"] == "private, no-store"
            raw_bytes = r.content
            assert b"\r\n" in raw_bytes
            assert b"DTSTART:20271204T090000Z" in raw_bytes
            assert b"UID:e.vaundy_chiba_20271204@oshi.test" in raw_bytes
            assert url_path.encode() not in raw_bytes  # issued URL never inside ICS body

            # Unknown token -> 404
            r404 = await client.get("/calendar/unknown_token_xyz.ics")
            assert r404.status_code == 404

            # After 7-day link TTL expiry -> 410
            clock.set("2026-12-23T00:00:00+09:00")
            r410 = await client.get(url_path)
            assert r410.status_code == 410

        # Explicit-TZ future window_close fixture test
        clock.set("2026-12-15T12:00:00+09:00")
        conn = store._connect()
        try:
            conn.execute(
                """
                INSERT INTO ticket_windows (
                    id, provider, market, kind, eligibility,
                    open_at, open_precision, close_display_at, close_exclusive_at, close_precision,
                    end_rule, tzid, timezone_basis, source_id, updated_at
                ) VALUES (
                    'win_fixture_explicit', 'Official Ticket', 'JP', 'general', '누구나',
                    ?, 'minute', ?, ?, 'minute',
                    'fixed', 'Asia/Tokyo', 'explicit', 'src_vaundy_chiba_news', ?
                )
                """,
                (
                    _ts("2026-12-10T12:00:00+09:00"),
                    _ts("2026-12-20T23:59:00+09:00"),
                    _ts("2026-12-21T00:00:00+09:00"),
                    clock(),
                ),
            )
            conn.execute(
                "INSERT INTO window_items (window_id, item_id) VALUES ('win_fixture_explicit', 'vaundy_chiba_20271204')"
            )
        finally:
            store._close(conn)

        ew = await svc.call(
            "export_calendar_ics",
            {
                "item_id": "vaundy_chiba_20271204",
                "revision": 1,
                "target": "window_close",
                "window_id": "win_fixture_explicit",
            },
        )
        assert ew["ok"] is True
        assert ew["data"]["uid"] == "w.win_fixture_explicit@oshi.test"
        # 2026-12-20 23:59 JST == 2026-12-20 14:59 UTC (NOT next-day midnight!)
        assert ew["data"]["starts_at_utc"] == "2026-12-20T14:59:00Z"

        # During the final minute (23:59:30 JST) -> TARGET_REACHED
        clock.set("2026-12-20T23:59:30+09:00")
        ew_reached = await svc.call(
            "export_calendar_ics",
            {
                "item_id": "vaundy_chiba_20271204",
                "revision": 1,
                "target": "window_close",
                "window_id": "win_fixture_explicit",
            },
        )
        assert ew_reached["ok"] is False
        assert ew_reached["error"]["code"] == "TARGET_REACHED"
    finally:
        await cm.__aexit__(None, None, None)


# ----------------------------------------------------------------------
# Acceptance #11: cancelled / date-only / conflict / revision invalidates old ICS (410)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_11_calendar_rejection_and_410_on_cancel(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    app = create_app(
        db_path=str(tmp_path / "cancel.sqlite3"),
        public_base_url="https://oshi.test",
        clock=clock,
    )
    svc: OshiService = app.state.service
    store: Store = app.state.store
    cm = app.router.lifespan_context(app)
    await cm.__aenter__()
    try:
        # Date-only item -> TARGET_UNCONFIRMED
        date_only = await svc.call(
            "export_calendar_ics",
            {"item_id": "bn_nissan_bluray_20261223", "revision": 1, "target": "event_start"},
        )
        assert date_only["ok"] is False
        assert date_only["error"]["code"] == "TARGET_UNCONFIRMED"

        # Issue valid ICS for Vaundy Kobe, then cancel it -> GET must return 410
        issued = await svc.call(
            "export_calendar_ics",
            {"item_id": "vaundy_kobe_20270814", "revision": 1, "target": "event_start"},
        )
        assert issued["ok"] is True
        url_path = issued["data"]["url"].replace("https://oshi.test", "")

        rev2, _ = store.apply_item_patch(
            "vaundy_kobe_20270814", {"fact_status": "cancelled"}, now=clock() + 10
        )
        assert rev2 == 2

        # New export on r2 -> TARGET_CANCELLED
        exp_cancelled = await svc.call(
            "export_calendar_ics",
            {"item_id": "vaundy_kobe_20270814", "revision": 2, "target": "event_start"},
        )
        assert exp_cancelled["ok"] is False
        assert exp_cancelled["error"]["code"] == "TARGET_CANCELLED"

        # Conflict item -> TARGET_UNCONFIRMED
        rev3, _ = store.apply_item_patch(
            "vaundy_kobe_20270814", {"fact_status": "conflict"}, now=clock() + 20
        )
        exp_conflict = await svc.call(
            "export_calendar_ics",
            {"item_id": "vaundy_kobe_20270814", "revision": rev3, "target": "event_start"},
        )
        assert exp_conflict["ok"] is False
        assert exp_conflict["error"]["code"] == "TARGET_UNCONFIRMED"

        # Old issued URL now returns 410 Gone
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://oshi.test"
        ) as client:
            r410 = await client.get(url_path)
            assert r410.status_code == 410
    finally:
        await cm.__aexit__(None, None, None)


# ----------------------------------------------------------------------
# Acceptance #12: External 429/timeout, skipped KOPIS, and generic SOURCE_UNAVAILABLE
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_12_external_failures_degrade_gracefully(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock, kopis_api_key="dummy-kopis-key")
    try:
        with respx.mock(assert_all_called=False) as mock:
            mock.get(url__startswith="https://www.youtube.com/feeds/").respond(429)
            mock.get("https://higedan-store.jp/blogs/news.atom").mock(
                side_effect=httpx.ReadTimeout("timeout")
            )
            kopis = mock.get(url__startswith="https://kopis.or.kr/openApi/restful/pblprfr").respond(
                200,
                text="<dbs><db><returncode>02</returncode><errmsg>SERVICE KEY IS NOT REGISTERED ERROR</errmsg></db></dbs>",
            )
            # Deep artist still returns curated seed with warnings
            brief = await svc.call(
                "get_artist_brief",
                {"artist_id": "higedan", "period": "week", "filter": "all"},
            )
            assert brief["ok"] is True
            assert brief["source_status"] == "mixed"
            assert len(brief["data"]["entries"]) >= 1
            assert any("429" in w or "지연" in w for w in brief["warnings"])
            assert not kopis.called

            # Generic discovery when BOTH Wikidata and iTunes fail -> SOURCE_UNAVAILABLE (not not_found!)
            mock.get(url__startswith="https://www.wikidata.org/w/api.php").respond(503)
            mock.get(url__startswith="https://itunes.apple.com/search").respond(503)
            r_fail = await svc.call("resolve_artist", {"query": "Aimer"})
            assert r_fail["ok"] is False
            assert r_fail["error"]["code"] == "SOURCE_UNAVAILABLE"
            assert r_fail["error"]["retryable"] is True
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# v0.1.4: reconcile_notices (X notices + Official DB radio/TV/YouTube/concert merger)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_13_reconcile_notices_merges_x_and_official_db_with_correction_hold(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        with respx.mock(assert_all_called=False) as mock:
            # No external HTTP calls should be triggered by reconcile_notices
            res = await svc.call("reconcile_notices", {
                "artist_id": "vaundy",
                "notices": [
                    {
                        "ref": "T1",
                        "source_label": "X 공식 정정 트윗",
                        "text": "【訂正】2027/12/04 LaLa arena TOKYO-BAY 開場 17:00 / 開演 18:30 (日本時間)",
                        "origin": "official_jp",
                    },
                    {
                        "ref": "T2",
                        "source_label": "X 긴급 라디오 공지",
                        "text": "2026/12/20 21:00 J-WAVE 긴급 라디오 게스트 출연 공지",
                        "origin": "official_jp",
                    },
                ],
            })
            assert res["ok"] is True
            assert len(mock.calls) == 0
            data = res["data"]
            assert data["artist_name"] == "Vaundy"
            assert data["attached_count"] == 2
            assert data["official_merged_count"] >= 3  # MTV + Kohaku + Chiba + Kobe
            verdicts = {v["ref"]: v for v in data["verdicts"]}
            assert verdicts["T1"]["verdict"] == "corrected_newer_than_db"
            assert verdicts["T1"]["calendar_hold"] is True
            assert verdicts["T1"]["manual_copy_text"] and "18:30" in verdicts["T1"]["manual_copy_text"]
            assert verdicts["T2"]["verdict"] == "merged_new"
            assert "통합 스케줄 총정리" in data["share_card_ko"]
            assert any(row["kind"] == "broadcast" for row in data["unified_schedule"])
            assert any(row["source_tier"] == "attached_notice" for row in data["unified_schedule"])
    finally:
        await client.aclose()
        store.close()


@pytest.mark.asyncio
async def test_14_reconcile_notices_detects_time_conflict_and_stay_window(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        res = await svc.call("reconcile_notices", {
            "stay_from": "2026-12-16",
            "stay_until": "2026-12-18",
            "notices": [
                {"ref": "A", "source_label": "공지 A", "text": "2026/12/17 開演 18:00 도쿄 쇼케이스"},
                {"ref": "B", "source_label": "공지 B", "text": "2026/12/17 開演 19:00 시부야 토크 이벤트"},
                {"ref": "C", "source_label": "공지 C", "text": "2026/12/25 開演 18:00 오사카 특집"},
            ],
        })
        assert res["ok"] is True
        data = res["data"]
        assert len(data["schedule_conflicts"]) == 1
        assert data["schedule_conflicts"][0]["date"] == "2026-12-17"
        assert len(data["out_of_stay"]) == 1
        assert data["out_of_stay"][0]["date"] == "2026-12-25"
    finally:
        await client.aclose()
        store.close()


# ----------------------------------------------------------------------
# v0.1.4: plan_ticket_day (generic any-venue + deep hub + policy buffers + no last-train guess)
# ----------------------------------------------------------------------
@pytest.mark.asyncio
async def test_15_plan_ticket_day_generic_and_deep_and_security(tmp_path: Path):
    clock = MutableClock("2026-12-15T12:00:00+09:00")
    store, _ing, svc, client = _make_service(tmp_path, clock)
    try:
        # 1. Generic Tokyo Dome standing + numbered entry + drink fee + id_check
        dome = await svc.call("plan_ticket_day", {
            "venue_name": "東京ドーム",
            "city": "Tokyo",
            "event_title": "J-POP 스페셜 도쿄돔",
            "event_date": "2027-06-12",
            "doors_time": "16:30",
            "start_time": "18:00",
            "seat_kind": "standing",
            "entry_order": "numbered",
            "drink_fee_required": True,
            "drink_fee_jpy": 600,
            "e_ticket": True,
            "id_check": True,
            "party_size": 2,
        })
        assert dome["ok"] is True
        d = dome["data"]
        assert d["venue_coverage"] == "generic"
        assert d["map_verification"] == "search_only_unverified"
        assert d["recommended_arrival_local"] == "15:30"  # 60m before doors 16:30
        assert any("코인로커" in tip for tip in d["checklist"]["event_day"])
        assert any("음료비" in tip and "1,200" in tip for tip in d["checklist"]["event_day"])
        assert "추정하지 않습니다" in d["last_train_policy_ko"]
        assert "당일 원정 작전표" in d["share_card_ko"]

        # 2. Deep Chiba LaLa arena assigned seat (2 people -> 45m buffer before doors 17:00)
        chiba = await svc.call("plan_ticket_day", {
            "venue_name": "LaLa arena TOKYO-BAY",
            "event_date": "2027-12-04",
            "doors_time": "17:00",
            "start_time": "18:00",
            "seat_kind": "assigned",
            "party_size": 2,
            "item_id": "vaundy_chiba_20271204",
        })
        assert chiba["ok"] is True
        c = chiba["data"]
        assert c["venue_coverage"] == "deep"
        assert c["hub_preset"] == "chiba_lala"
        assert c["hub_facts"] is not None
        assert c["recommended_arrival_local"] == "16:15"

        # 3. Rejects URL/email injection in venue_name
        bad = await svc.call("plan_ticket_day", {
            "venue_name": "https://evil.example.com/venue",
            "event_date": "2027-06-12",
        })
        assert bad["ok"] is False
        assert bad["error"]["code"] == "INVALID_ARGUMENT"
    finally:
        await client.aclose()
        store.close()
