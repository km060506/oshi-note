"""Live public feed ingestion & generic J-POP artist resolution."""

from __future__ import annotations

import asyncio
import hashlib
import math
import re
from datetime import date
from typing import Any
from urllib.parse import quote, unquote

import defusedxml.ElementTree as ET
import httpx

from oshinote import __version__
from oshinote.store import Store, StoreError, normalize_text, parse_iso_to_epoch

USER_AGENT = f"OshiNoteMCP/{__version__} (+https://be-myagent.ai; contact=oshinote@users.noreply.github.com)"
OUTBOUND_HOSTS = frozenset({
    "www.youtube.com", "higedan-store.jp", "www.wikidata.org",
    "itunes.apple.com", "api.frankfurter.dev",
})
FX_URL = "https://api.frankfurter.dev/v1/latest?base=JPY&symbols=KRW"
FX_PROVIDER = "Frankfurter (ECB reference rate)"
FX_WARNING = "기준 환율을 조회하지 못해 원화 예상 금액을 표시할 수 없습니다."
PRIVATE_QUERY = re.compile(r"https?://|@|sk-|bearer|api[\s_-]*key|session[\s_-]*ref", re.I)


def validate_artist_lookup_query(query: str) -> None:
    normalized = normalize_text(query)
    if len(query) > 40 or len(normalized) > 40 or PRIVATE_QUERY.search(normalize_text(unquote(normalized))):
        raise StoreError("INVALID_ARGUMENT", "외부 검색에는 40자 이내의 아티스트 이름만 입력해 주세요.")


ATOM_NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "yt": "http://www.youtube.com/xml/schemas/2015",
}

DISAMBIGUATION_QIDS = {"Q4167410", "Q11327789"}
MUSIC_OCCUPATION_OR_CLASS_HINTS = (
    "band",
    "musical",
    "singer",
    "musician",
    "rock",
    "pop",
    "duo",
    "group",
    "rapper",
    "songwriter",
    "밴드",
    "가수",
    "음악",
    "유닛",
    "듀오",
    "싱어송라이터",
    "ミュージシャン",
    "バンド",
    "歌手",
    "音楽",
)


def _slug_from_url(url: str) -> str:
    return hashlib.sha1(url.encode("utf-8")).hexdigest()[:16]


class Ingestor:
    """Handles conditional GET public feeds and generic Wikidata/iTunes resolution."""

    def __init__(
        self,
        store: Store,
        http_client: httpx.AsyncClient | None = None,
        *,
        feed_ttl_seconds: int = 900,
        per_request_timeout: float = 2.0,
        overall_budget_seconds: float = 4.0,
        youtube_api_key: str | None = None,
        kopis_api_key: str | None = None,
    ):
        self.store = store
        self._external_client = http_client
        self._owned_client: httpx.AsyncClient | None = None
        self.feed_ttl_seconds = feed_ttl_seconds
        self.per_request_timeout = per_request_timeout
        self.overall_budget_seconds = overall_budget_seconds
        self._inflight: dict[str, asyncio.Task[dict[str, Any]]] = {}
        self._sem = asyncio.Semaphore(4)
        self._fx_cache: tuple[int, float, str] | None = None
        self._fx_task: asyncio.Task[tuple[int, float, str] | None] | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._external_client is not None:
            return self._external_client
        if self._owned_client is None:
            self._owned_client = httpx.AsyncClient(
                follow_redirects=False,
                trust_env=False,
                timeout=httpx.Timeout(self.per_request_timeout, connect=self.per_request_timeout),
            )
        return self._owned_client

    async def _get(
        self, url: str, *, headers: dict[str, str] | None = None, timeout: float | None = None
    ) -> httpx.Response:
        try:
            parsed = httpx.URL(url)
            allowed = (
                parsed.scheme == "https" and parsed.host in OUTBOUND_HOSTS
                and not parsed.userinfo
                and parsed.port in (None, 443)
            )
        except (ValueError, httpx.InvalidURL):
            allowed = False
        if not allowed:
            raise httpx.InvalidURL("Outbound URL is not allowed")
        request_timeout = httpx.Timeout(self.per_request_timeout if timeout is None else timeout)
        request = httpx.Request(
            "GET", parsed, headers={"User-Agent": USER_AGENT, **(headers or {})},
            extensions={"timeout": request_timeout.as_dict()},
        )
        async with self._sem:
            return await self._get_client().send(request, auth=None, follow_redirects=False)

    async def get_jpy_krw_rate(self, as_of: int) -> tuple[float | None, str | None, str]:
        cached = self._fx_cache
        if cached is not None and 0 <= as_of - cached[0] < self.feed_ttl_seconds:
            return cached[1], cached[2], "cached"
        if self._fx_task is None or self._fx_task.done():
            self._fx_task = asyncio.create_task(self._fetch_jpy_krw_rate(as_of))
        fresh = await asyncio.shield(self._fx_task)
        if fresh is None:
            return None, None, "unavailable"
        return fresh[1], fresh[2], "live"

    async def _fetch_jpy_krw_rate(self, as_of: int) -> tuple[int, float, str] | None:
        try:
            async with asyncio.timeout(2.0):
                response = await self._get(FX_URL, timeout=2.0)
            response.raise_for_status()
            payload = response.json()
            rate = payload["rates"]["KRW"]
            rate_date = date.fromisoformat(payload["date"]).isoformat()
            if (
                payload["base"] != "JPY" or payload.get("amount", 1) != 1
                or type(rate) not in (int, float) or not math.isfinite(rate * 10**13)
                or rate <= 0
            ):
                return None
        except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError, OverflowError):
            return None
        self._fx_cache = (as_of, float(rate), rate_date)
        return self._fx_cache

    async def aclose(self) -> None:
        pending = [task for task in self._inflight.values() if not task.done()]
        if self._fx_task is not None and not self._fx_task.done():
            pending.append(self._fx_task)
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)
        if self._owned_client is not None:
            await self._owned_client.aclose()
            self._owned_client = None

    # ------------------------------------------------------------------
    # Public feed refresh (YouTube Atom + Store Atom)
    # ------------------------------------------------------------------
    async def refresh_artist_sources(
        self, artist: dict[str, Any], as_of: int
    ) -> dict[str, Any]:
        """Refresh public feeds for one artist within overall budget.

        Returns {"statuses": set[str], "warnings": list[str], "queried_urls": list[str]}.
        """
        sources = self.store.get_artist_feed_sources(artist["id"])
        statuses: set[str] = set()
        warnings: list[str] = []
        queried_urls: list[str] = []

        tasks: list[tuple[dict[str, Any], asyncio.Task[dict[str, Any]]]] = []
        for src in sources:
            queried_urls.append(src["canonical_url"])
            ttl = int(src.get("ttl_seconds") or self.feed_ttl_seconds)
            last_ok = src.get("last_success_at")
            if last_ok is not None and (as_of - int(last_ok)) < ttl:
                statuses.add("cached")
                continue

            task = self._inflight.get(src["id"])
            if task is None or task.done():
                task = asyncio.create_task(self._fetch_single_source(artist, src, as_of))
                self._inflight[src["id"]] = task
            tasks.append((src, task))

        if tasks:
            done, _pending = await asyncio.wait(
                [t for _, t in tasks], timeout=self.overall_budget_seconds
            )
            for src, t in tasks:
                if t in done and not t.cancelled():
                    try:
                        res = t.result()
                        statuses.add(res["status"])
                        if res.get("warning"):
                            warnings.append(res["warning"])
                    except Exception as exc:
                        statuses.add("stale" if src.get("last_success_at") else "unavailable")
                        warnings.append(f"{src['publisher']} 조회 실패({type(exc).__name__})")
                else:
                    statuses.add("stale" if src.get("last_success_at") else "unavailable")
                    warnings.append(f"{src['publisher']} 응답 시간 초과로 기존 확인 정보를 유지합니다.")
                if self._inflight.get(src["id"]) is t and t.done():
                    self._inflight.pop(src["id"], None)

        return {"statuses": statuses, "warnings": warnings, "queried_urls": queried_urls}

    async def _fetch_single_source(
        self, artist: dict[str, Any], src: dict[str, Any], as_of: int
    ) -> dict[str, Any]:
        headers: dict[str, str] = {}
        if src.get("etag"):
            headers["If-None-Match"] = src["etag"]
        if src.get("last_modified"):
            headers["If-Modified-Since"] = src["last_modified"]

        try:
            resp = await self._get(src["canonical_url"], headers=headers)
        except (httpx.HTTPError, httpx.InvalidURL) as exc:
            self.store.update_source_fetch(
                src["id"], attempted_at=as_of, success=False, error=type(exc).__name__
            )
            return {
                "status": "stale" if src.get("last_success_at") else "unavailable",
                "warning": f"{src['publisher']} 접속 지연/오류로 기존 확인 정보를 표시합니다.",
            }

        if resp.status_code == 304:
            self.store.update_source_fetch(
                src["id"],
                attempted_at=as_of,
                success=True,
                etag=resp.headers.get("ETag"),
                last_modified=resp.headers.get("Last-Modified"),
            )
            return {"status": "cached"}

        if resp.status_code != 200:
            err_msg = f"HTTP {resp.status_code}"
            self.store.update_source_fetch(
                src["id"], attempted_at=as_of, success=False, error=err_msg
            )
            return {
                "status": "stale" if src.get("last_success_at") else "unavailable",
                "warning": f"{src['publisher']} 조회 실패({err_msg})로 기존 확인 정보를 표시합니다.",
            }

        try:
            if src["kind"] == "youtube_atom":
                count, err = self._ingest_youtube_atom(artist, src, resp.text, as_of)
            elif src["kind"] == "store_atom":
                count, err = self._ingest_store_atom(artist, src, resp.text, as_of)
            else:
                count, err = 0, None
        except Exception as exc:
            self.store.update_source_fetch(
                src["id"], attempted_at=as_of, success=False, error=f"parse:{type(exc).__name__}"
            )
            return {
                "status": "stale" if src.get("last_success_at") else "unavailable",
                "warning": f"{src['publisher']} 피드 파싱 오류로 기존 확인 정보를 표시합니다.",
            }

        if err:
            self.store.update_source_fetch(
                src["id"], attempted_at=as_of, success=False, error=err
            )
            return {
                "status": "stale" if src.get("last_success_at") else "unavailable",
                "warning": err,
            }

        self.store.update_source_fetch(
            src["id"],
            attempted_at=as_of,
            success=True,
            etag=resp.headers.get("ETag"),
            last_modified=resp.headers.get("Last-Modified"),
        )
        return {"status": "live", "count": count}

    def _ingest_youtube_atom(
        self, artist: dict[str, Any], src: dict[str, Any], xml_text: str, as_of: int
    ) -> tuple[int, str | None]:
        root = ET.fromstring(xml_text)
        expected_cid = artist.get("channel_id")
        feed_cid_el = root.find("yt:channelId", ATOM_NS)
        if expected_cid and feed_cid_el is not None and feed_cid_el.text:
            actual_feed_cid = feed_cid_el.text.strip()
            expected_stripped = expected_cid.removeprefix("UC")
            if actual_feed_cid not in (expected_cid, expected_stripped):
                return 0, f"{src['publisher']} 채널 ID 불일치로 영상 반영을 건너뛰었습니다."

        ingested = 0
        for entry in root.findall("atom:entry", ATOM_NS)[:10]:
            vid_el = entry.find("yt:videoId", ATOM_NS)
            cid_el = entry.find("yt:channelId", ATOM_NS)
            title_el = entry.find("atom:title", ATOM_NS)
            pub_el = entry.find("atom:published", ATOM_NS)
            if vid_el is None or not vid_el.text or title_el is None or not title_el.text:
                continue
            vid = vid_el.text.strip()
            if expected_cid and cid_el is not None and cid_el.text and cid_el.text.strip() != expected_cid:
                continue
            watch_url = f"https://www.youtube.com/watch?v={vid}"
            pub_epoch = parse_iso_to_epoch(pub_el.text.strip()) if (pub_el is not None and pub_el.text) else None
            video_src_id = self.store.ensure_source(
                source_id=f"src_yt_{vid}",
                artist_id=artist["id"],
                canonical_url=watch_url,
                kind="youtube_video",
                publisher=src["publisher"],
                access_policy="curated_link",
            )
            self.store.upsert_ingested_item(
                item_id=f"{artist['id']}_yt_{vid}",
                artist_id=artist["id"],
                kind="video",
                origin_key=f"yt:{vid}",
                title=title_el.text.strip()[:180],
                role="own_upload",
                published_at=pub_epoch,
                published_date_local=None,
                published_tzid="Asia/Tokyo",
                published_precision="second" if pub_epoch else "unknown",
                published_tz_basis="explicit" if pub_epoch else "unknown",
                source_id=video_src_id,
                source_mode="live",
                now=as_of,
                tzid="Asia/Tokyo",
                timezone_basis="explicit",
                precision="unknown",
                fact_status="confirmed",
                notes=["공식 YouTube 채널 Atom 피드에서 확인된 자체 업로드 영상입니다. 게시 시각은 공연 개연 시각이 아닙니다."],
            )
            ingested += 1
        return ingested, None

    def _ingest_store_atom(
        self, artist: dict[str, Any], src: dict[str, Any], xml_text: str, as_of: int
    ) -> tuple[int, str | None]:
        root = ET.fromstring(xml_text)
        ingested = 0
        for entry in root.findall("atom:entry", ATOM_NS)[:8]:
            title_el = entry.find("atom:title", ATOM_NS)
            pub_el = entry.find("atom:published", ATOM_NS)
            if pub_el is None:
                pub_el = entry.find("atom:updated", ATOM_NS)
            id_el = entry.find("atom:id", ATOM_NS)
            link_url = None
            for link in entry.findall("atom:link", ATOM_NS):
                href = link.attrib.get("href", "")
                if href.startswith("https://"):
                    link_url = href
                    if link.attrib.get("rel", "alternate") == "alternate":
                        break
            if title_el is None or not title_el.text or not link_url:
                continue
            origin_raw = (id_el.text.strip() if id_el is not None and id_el.text else link_url)
            origin_key = f"store:{_slug_from_url(origin_raw)}"
            pub_epoch = parse_iso_to_epoch(pub_el.text.strip()) if (pub_el is not None and pub_el.text) else None
            entry_src_id = self.store.ensure_source(
                source_id=f"src_store_{_slug_from_url(link_url)}",
                artist_id=artist["id"],
                canonical_url=link_url,
                kind="store_notice_link",
                publisher=src["publisher"],
                access_policy="curated_link",
            )
            self.store.upsert_ingested_item(
                item_id=f"{artist['id']}_store_{_slug_from_url(origin_raw)}",
                artist_id=artist["id"],
                kind="store_notice",
                origin_key=origin_key,
                title=title_el.text.strip()[:180],
                role="official_store",
                published_at=pub_epoch,
                published_date_local=None,
                published_tzid="Asia/Tokyo",
                published_precision="second" if pub_epoch else "unknown",
                published_tz_basis="explicit" if pub_epoch else "unknown",
                source_id=entry_src_id,
                source_mode="live",
                now=as_of,
                tzid="Asia/Tokyo",
                timezone_basis="explicit",
                precision="unknown",
                fact_status="confirmed",
                notes=["공식 스토어 Atom 피드 공지입니다. 실시간 재고·해외 배송 조건은 원문에서 확인하세요."],
            )
            ingested += 1
        return ingested, None

    # ------------------------------------------------------------------
    # Generic J-POP Artist Resolution (Wikidata + iTunes JP)
    # ------------------------------------------------------------------
    async def resolve_generic_artist(
        self, query: str, as_of: int
    ) -> dict[str, Any]:
        """Search Wikidata & iTunes JP for an unregistered J-POP artist.

        Returns {"candidates": list[dict], "source_status": str, "warnings": list[str], "source_urls": list[str]}
        Raises StoreError("SOURCE_UNAVAILABLE", ...) when all external discovery sources fail.
        """
        validate_artist_lookup_query(query)
        warnings: list[str] = []
        source_urls: list[str] = []

        wd_ok = False
        wd_results: list[dict[str, Any]] = []
        itunes_ok = False
        itunes_results: list[dict[str, Any]] = []

        async def search_wikidata() -> None:
            nonlocal wd_ok, wd_results
            # 1. Wikidata wbsearchentities (ko -> ja/en fallback)
            for lang in ("ko", "ja", "en"):
                wd_search_url = (
                    "https://www.wikidata.org/w/api.php"
                    f"?action=wbsearchentities&search={quote(query, safe='')}&language={lang}&uselang=en&format=json&limit=5"
                )
                try:
                    r = await self._get(wd_search_url)
                    if r.status_code == 200:
                        wd_ok = True
                        data = r.json()
                        hits = data.get("search", [])
                        if hits:
                            wd_results = hits
                            break
                    else:
                        warnings.append(f"Wikidata 검색 응답 오류(HTTP {r.status_code})")
                except (httpx.HTTPError, ValueError, AttributeError):
                    warnings.append("Wikidata 검색 연결 지연/실패")
                    break
            await asyncio.gather(*(fetch_entity(hit) for hit in wd_results[:5]))

        async def search_itunes() -> None:
            nonlocal itunes_ok, itunes_results
            # 2. Apple iTunes Search JP
            it_url = (
                "https://itunes.apple.com/search"
                f"?term={quote(query, safe='')}&country=JP&entity=musicArtist&media=music&limit=5"
            )
            try:
                ir = await self._get(it_url)
                if ir.status_code == 200:
                    itunes_ok = True
                    idata = ir.json()
                    itunes_results = idata.get("results", [])
                else:
                    warnings.append(f"iTunes JP 검색 응답 오류(HTTP {ir.status_code})")
            except (httpx.HTTPError, ValueError, AttributeError):
                warnings.append("iTunes JP 검색 연결 지연/실패")

        entities: list[tuple[dict[str, Any], str, str, dict[str, Any]]] = []

        async def fetch_entity(hit: dict[str, Any]) -> None:
            qid = hit.get("id")
            if not isinstance(qid, str) or not re.fullmatch(r"Q[0-9]+", qid) or qid in DISAMBIGUATION_QIDS:
                return
            desc = (hit.get("description") or "").casefold()
            if "disambiguation" in desc or "동음이의" in desc:
                return

            entity_url = f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"
            ent = None
            try:
                er = await self._get(entity_url)
                if er.status_code == 200:
                    ent = er.json().get("entities", {}).get(qid)
            except (httpx.HTTPError, ValueError, AttributeError):
                warnings.append(f"Wikidata 상세({qid}) 조회 실패")
                return

            if ent:
                entities.append((hit, qid, desc, ent))

        try:
            async with asyncio.timeout(2.8):
                await asyncio.gather(search_wikidata(), search_itunes())
        except TimeoutError:
            warnings.append("외부 아티스트 검색의 응답 시간이 초과되었습니다.")

        if (not wd_ok or (wd_results and not entities)) and not itunes_ok:
            raise StoreError(
                "SOURCE_UNAVAILABLE",
                "외부 아티스트 식별 소스(Wikidata·iTunes JP)에 모두 연결하지 못했습니다.",
                retryable=True,
            )

        itunes_by_norm: dict[str, dict[str, Any]] = {}
        for rec in itunes_results:
            name = rec.get("artistName")
            if name:
                itunes_by_norm.setdefault(normalize_text(name), rec)

        candidates: list[dict[str, Any]] = []
        order = {hit["id"]: index for index, hit in enumerate(wd_results[:5]) if "id" in hit}
        for hit, qid, desc, ent in sorted(entities, key=lambda row: order[row[1]]):
            claims = ent.get("claims", {})
            # Skip Wikimedia disambiguation items (P31 -> Q4167410)
            p31_ids = {
                c.get("mainsnak", {}).get("datavalue", {}).get("value", {}).get("id")
                for c in claims.get("P31", [])
            }
            if p31_ids & DISAMBIGUATION_QIDS:
                continue

            channel_id = _first_string_claim(claims, "P2397")
            official_url = _first_https_claim(claims, "P856")
            itunes_id = _first_string_claim(claims, "P2850")
            mbid = _first_string_claim(claims, "P434")

            labels = ent.get("labels", {})
            official_name = (
                (labels.get("ja") or {}).get("value")
                or (labels.get("en") or {}).get("value")
                or hit.get("label")
                or qid
            )
            label_ko = (labels.get("ko") or {}).get("value")

            is_music_entity = bool(
                itunes_id
                or mbid
                or any(h in desc for h in MUSIC_OCCUPATION_OR_CLASS_HINTS)
                or normalize_text(official_name) in itunes_by_norm
            )
            if not is_music_entity:
                continue

            # Cross-check iTunes JP
            matched_it = None
            if itunes_id:
                for rec in itunes_results:
                    if str(rec.get("artistId")) == str(itunes_id):
                        matched_it = rec
                        break
            if matched_it is None:
                matched_it = itunes_by_norm.get(normalize_text(official_name)) or itunes_by_norm.get(
                    normalize_text(query)
                )
            if matched_it and not itunes_id and matched_it.get("artistId"):
                itunes_id = str(matched_it["artistId"])

            wd_page = f"https://www.wikidata.org/wiki/{qid}"
            c_urls = [wd_page]
            if official_url:
                c_urls.insert(0, official_url)
            if matched_it and isinstance(matched_it.get("artistLinkUrl"), str) and matched_it["artistLinkUrl"].startswith("https://"):
                c_urls.append(matched_it["artistLinkUrl"])
            if channel_id and channel_id.startswith("UC"):
                c_urls.append(f"https://www.youtube.com/channel/{channel_id}")

            # Persist generic artist record so subsequent get_artist_brief works cleanly
            art_id = f"wd-{qid}"
            aliases_to_store = [official_name, query]
            if label_ko:
                aliases_to_store.append(label_ko)
            stored = self.store.upsert_generic_artist(
                artist_id=art_id,
                official_name=official_name,
                label_ko=label_ko,
                qid=qid,
                itunes_id=itunes_id,
                channel_id=channel_id if (channel_id and re.match(r"^UC[A-Za-z0-9_-]{10,}$", channel_id)) else None,
                official_url=official_url,
                source_urls=c_urls[:4],
                aliases=aliases_to_store,
                now=as_of,
            )
            candidates.append(
                {
                    "artist": stored,
                    "strong_match": bool(
                        matched_it is not None
                        and (
                            normalize_text(official_name) == normalize_text(query)
                            or (label_ko and normalize_text(label_ko) == normalize_text(query))
                            or str(matched_it.get("artistId")) == str(itunes_id)
                        )
                    ),
                }
            )
            source_urls.extend(c_urls)

        status = "live" if (wd_ok and itunes_ok) else "mixed"
        dedup_urls = list(dict.fromkeys(source_urls))[:24]
        return {
            "candidates": candidates,
            "source_status": status,
            "warnings": warnings[:12],
            "source_urls": dedup_urls,
        }


def _first_string_claim(claims: dict[str, Any], prop: str) -> str | None:
    for c in claims.get(prop, []):
        val = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(val, str) and val.strip():
            return val.strip()
    return None


def _first_https_claim(claims: dict[str, Any], prop: str) -> str | None:
    for c in claims.get(prop, []):
        val = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if isinstance(val, str) and val.strip().startswith("https://"):
            return val.strip()
    return None
