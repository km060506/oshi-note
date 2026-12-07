"""All 12 acceptance journey tests for Oshi Note (오시노트)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest
import respx

from oshinote.app import create_app
from oshinote.ingest import Ingestor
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
# Acceptance #12: External 429/timeout + KOPIS 200 XML error + generic SOURCE_UNAVAILABLE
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
            mock.get(url__startswith="https://kopis.or.kr/openApi/restful/pblprfr").respond(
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
            assert any("KOPIS" in w for w in brief["warnings"])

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
