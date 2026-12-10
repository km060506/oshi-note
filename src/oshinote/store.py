"""SQLite persistence layer for Oshi Note (오시노트)."""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).parent / "data"
INIT_SQL_PATH = DATA_DIR / "001_init.sql"
SEED_JSON_PATH = DATA_DIR / "seed.json"

SESSION_TTL_SECONDS = 30 * 24 * 3600


def parse_iso_to_epoch(value: str | None) -> int | None:
    if not value:
        return None
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.astimezone(timezone.utc).timestamp())


def normalize_text(text: str) -> str:
    import unicodedata

    nfkc = unicodedata.normalize("NFKC", text).strip()
    collapsed = " ".join(nfkc.split())
    return collapsed.casefold()


def compute_facts_snapshot(item: dict[str, Any], windows: list[dict[str, Any]]) -> dict[str, Any]:
    """Build deterministic semantic facts snapshot used for revision hashing & diffing."""
    win_snaps = []
    for w in sorted(windows, key=lambda x: x["id"]):
        win_snaps.append(
            {
                "id": w["id"],
                "provider": w.get("provider"),
                "market": w.get("market"),
                "kind": w.get("kind"),
                "eligibility": w.get("eligibility"),
                "open_at": w.get("open_at"),
                "open_date_local": w.get("open_date_local"),
                "open_precision": w.get("open_precision"),
                "close_display_at": w.get("close_display_at"),
                "close_exclusive_at": w.get("close_exclusive_at"),
                "close_date_local": w.get("close_date_local"),
                "close_precision": w.get("close_precision"),
                "result_at": w.get("result_at"),
                "result_date_local": w.get("result_date_local"),
                "result_precision": w.get("result_precision"),
                "end_rule": w.get("end_rule"),
                "tzid": w.get("tzid"),
                "timezone_basis": w.get("timezone_basis"),
                "reported_status": w.get("reported_status"),
            }
        )
    return {
        "title": item.get("title"),
        "kind": item.get("kind"),
        "role": item.get("role"),
        "fact_status": item.get("fact_status"),
        "published_at": item.get("published_at"),
        "published_date_local": item.get("published_date_local"),
        "date_local": item.get("date_local"),
        "doors_at": item.get("doors_at"),
        "start_at": item.get("start_at"),
        "end_at": item.get("end_at"),
        "venue": item.get("venue"),
        "country": item.get("country"),
        "tzid": item.get("tzid"),
        "timezone_basis": item.get("timezone_basis"),
        "precision": item.get("precision"),
        "windows": win_snaps,
    }


def hash_facts(snapshot: dict[str, Any]) -> tuple[str, str]:
    raw = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return raw, digest


class StoreError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


class Store:
    """Thread-safe SQLite store with single-writer transactions."""

    def __init__(self, db_path: str | Path, scope_secret: str = "oshinote-dev-secret"):
        self.db_path = str(db_path)
        self.scope_secret = scope_secret.encode("utf-8")
        self._write_lock = threading.Lock()
        self._mem_conn: sqlite3.Connection | None = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._mem_conn is None:
                self._mem_conn = sqlite3.connect(":memory:", check_same_thread=False)
                self._mem_conn.row_factory = sqlite3.Row
                self._mem_conn.execute("PRAGMA foreign_keys = ON;")
                self._mem_conn.execute("PRAGMA busy_timeout = 3000;")
            return self._mem_conn
        conn = sqlite3.connect(self.db_path, timeout=5.0, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 3000;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    def _close(self, conn: sqlite3.Connection) -> None:
        if conn is not self._mem_conn:
            conn.close()

    def close(self) -> None:
        if self._mem_conn is not None:
            self._mem_conn.close()
            self._mem_conn = None

    def init_db(self) -> None:
        sql = INIT_SQL_PATH.read_text(encoding="utf-8")
        seed = json.loads(SEED_JSON_PATH.read_text(encoding="utf-8"))
        with self._write_lock:
            conn = self._connect()
            try:
                conn.executescript(sql)
                self._migrate_calendar_targets(conn)
                row = conn.execute(
                    "SELECT value FROM schema_meta WHERE key = 'seed_version'"
                ).fetchone()
                if row and row["value"] == seed["seed_version"]:
                    return
                self._apply_seed(conn, seed)
            finally:
                self._close(conn)

    def _migrate_calendar_targets(self, conn: sqlite3.Connection) -> None:
        # Serialize the schema check with the migration across server processes.
        conn.execute("BEGIN IMMEDIATE")
        try:
            table = conn.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'calendar_links'"
            ).fetchone()["sql"]
            old_targets = "('event_start', 'window_close')"
            if old_targets in table:
                new_targets = "('event_start', 'window_close', 'window_open', 'result_announce')"
                conn.execute("ALTER TABLE calendar_links RENAME TO calendar_links_old")
                conn.execute(table.replace(old_targets, new_targets))
                conn.execute("INSERT INTO calendar_links SELECT * FROM calendar_links_old")
                conn.execute("DROP TABLE calendar_links_old")
                conn.execute("CREATE INDEX idx_calendar_links_item ON calendar_links(item_id)")
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def _apply_seed(self, conn: sqlite3.Connection, seed: dict[str, Any]) -> None:
        verified_on = seed["verified_on"]
        verified_at = parse_iso_to_epoch(seed["verified_at"]) or int(
            datetime.now(timezone.utc).timestamp()
        )
        now = verified_at

        conn.execute("BEGIN IMMEDIATE;")
        try:
            for art in seed["artists"]:
                conn.execute(
                    """
                    INSERT INTO artists (
                        id, official_name, label_ko, market, coverage, qid, mbid,
                        itunes_id, channel_id, youtube_handle, official_url,
                        source_urls_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        official_name = excluded.official_name,
                        label_ko = excluded.label_ko,
                        market = excluded.market,
                        coverage = excluded.coverage,
                        qid = excluded.qid,
                        mbid = excluded.mbid,
                        itunes_id = excluded.itunes_id,
                        channel_id = excluded.channel_id,
                        youtube_handle = excluded.youtube_handle,
                        official_url = excluded.official_url,
                        source_urls_json = excluded.source_urls_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        art["id"],
                        art["official_name"],
                        art.get("label_ko"),
                        art.get("market", "jp"),
                        art["coverage"],
                        art.get("qid"),
                        art.get("mbid"),
                        art.get("itunes_id"),
                        art.get("channel_id"),
                        art.get("youtube_handle"),
                        art.get("official_url"),
                        json.dumps(art.get("source_urls", []), ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                for alias in art.get("aliases", []):
                    norm = normalize_text(alias["text"])
                    conn.execute(
                        """
                        INSERT INTO aliases (norm, artist_id, ambiguous)
                        VALUES (?, ?, ?)
                        ON CONFLICT(norm, artist_id) DO UPDATE SET
                            ambiguous = excluded.ambiguous
                        """,
                        (norm, art["id"], 1 if alias.get("ambiguous") else 0),
                    )

            for src in seed["sources"]:
                conn.execute(
                    """
                    INSERT INTO sources (
                        id, artist_id, canonical_url, kind, publisher, access_policy, ttl_seconds
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        canonical_url = excluded.canonical_url,
                        kind = excluded.kind,
                        publisher = excluded.publisher,
                        access_policy = excluded.access_policy,
                        ttl_seconds = excluded.ttl_seconds
                    """,
                    (
                        src["id"],
                        src.get("artist_id"),
                        src["canonical_url"],
                        src["kind"],
                        src["publisher"],
                        src.get("access_policy", "public"),
                        src.get("ttl_seconds", 900),
                    ),
                )

            # Group ticket_windows by item_id to compute initial facts snapshot accurately
            windows_by_item: dict[str, list[dict[str, Any]]] = {}
            parsed_windows: list[dict[str, Any]] = []
            for w in seed.get("ticket_windows", []):
                pw = {
                    "id": w["id"],
                    "item_ids": w["item_ids"],
                    "provider": w["provider"],
                    "market": w.get("market"),
                    "kind": w["kind"],
                    "eligibility": w.get("eligibility"),
                    "open_at": parse_iso_to_epoch(w.get("open_at")),
                    "open_date_local": w.get("open_date_local"),
                    "open_precision": w.get("open_precision", "unknown"),
                    "close_display_at": parse_iso_to_epoch(w.get("close_display_at")),
                    "close_exclusive_at": parse_iso_to_epoch(w.get("close_exclusive_at")),
                    "close_date_local": w.get("close_date_local"),
                    "close_precision": w.get("close_precision", "unknown"),
                    "result_at": parse_iso_to_epoch(w.get("result_at")),
                    "result_date_local": w.get("result_date_local"),
                    "result_precision": w.get("result_precision", "unknown"),
                    "end_rule": w.get("end_rule", "unknown"),
                    "tzid": w.get("tzid"),
                    "timezone_basis": w.get("timezone_basis", "unknown"),
                    "reported_status": w.get("reported_status"),
                    "source_id": w["source_id"],
                }
                parsed_windows.append(pw)
                for iid in w["item_ids"]:
                    windows_by_item.setdefault(iid, []).append(pw)

            # Insert seed items only if not already present (preserves runtime edits/revisions)
            for item in seed.get("items", []):
                existing = conn.execute(
                    "SELECT id FROM items WHERE id = ?", (item["id"],)
                ).fetchone()
                if existing:
                    continue

                item_row = {
                    "id": item["id"],
                    "artist_id": item["artist_id"],
                    "kind": item["kind"],
                    "origin_key": item["origin_key"],
                    "title": item["title"],
                    "role": item.get("role", "official"),
                    "summary_ko": item.get("summary_ko"),
                    "published_at": parse_iso_to_epoch(item.get("published_at")),
                    "published_date_local": item.get("published_date_local"),
                    "published_tzid": item.get("published_tzid"),
                    "published_precision": item.get("published_precision", "unknown"),
                    "published_tz_basis": item.get("published_tz_basis", "unknown"),
                    "date_local": item.get("date_local"),
                    "doors_at": parse_iso_to_epoch(item.get("doors_at")),
                    "doors_tzid": item.get("doors_tzid"),
                    "doors_precision": item.get("doors_precision", "unknown"),
                    "doors_tz_basis": item.get("doors_tz_basis", "unknown"),
                    "start_at": parse_iso_to_epoch(item.get("start_at")),
                    "end_at": parse_iso_to_epoch(item.get("end_at")),
                    "venue": item.get("venue"),
                    "country": item.get("country"),
                    "tzid": item.get("tzid"),
                    "timezone_basis": item.get("timezone_basis", "unknown"),
                    "precision": item.get("precision", "unknown"),
                    "fact_status": item.get("fact_status", "confirmed"),
                    "source_mode": "seed",
                    "verified_on": verified_on,
                    "verified_at": verified_at,
                    "notes_json": json.dumps(item.get("notes", []), ensure_ascii=False),
                }
                snap = compute_facts_snapshot(item_row, windows_by_item.get(item["id"], []))
                facts_json, payload_hash = hash_facts(snap)

                conn.execute(
                    """
                    INSERT INTO items (
                        id, artist_id, kind, origin_key, title, role, summary_ko,
                        published_at, published_date_local, published_tzid,
                        published_precision, published_tz_basis,
                        date_local, doors_at, doors_tzid, doors_precision, doors_tz_basis,
                        start_at, end_at, venue, country, tzid, timezone_basis,
                        precision, fact_status, source_mode, verified_on, verified_at,
                        notes_json, revision, payload_hash, updated_at
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, 1, ?, ?
                    )
                    """,
                    (
                        item_row["id"],
                        item_row["artist_id"],
                        item_row["kind"],
                        item_row["origin_key"],
                        item_row["title"],
                        item_row["role"],
                        item_row["summary_ko"],
                        item_row["published_at"],
                        item_row["published_date_local"],
                        item_row["published_tzid"],
                        item_row["published_precision"],
                        item_row["published_tz_basis"],
                        item_row["date_local"],
                        item_row["doors_at"],
                        item_row["doors_tzid"],
                        item_row["doors_precision"],
                        item_row["doors_tz_basis"],
                        item_row["start_at"],
                        item_row["end_at"],
                        item_row["venue"],
                        item_row["country"],
                        item_row["tzid"],
                        item_row["timezone_basis"],
                        item_row["precision"],
                        item_row["fact_status"],
                        item_row["source_mode"],
                        item_row["verified_on"],
                        item_row["verified_at"],
                        item_row["notes_json"],
                        payload_hash,
                        now,
                    ),
                )
                for idx, sid in enumerate(item.get("source_ids", [])):
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO item_sources (item_id, source_id, field_group)
                        VALUES (?, ?, ?)
                        """,
                        (item_row["id"], sid, "primary" if idx == 0 else f"ref_{idx}"),
                    )
                conn.execute(
                    """
                    INSERT OR IGNORE INTO item_versions (item_id, revision, facts_json, changed_at)
                    VALUES (?, 1, ?, ?)
                    """,
                    (item_row["id"], facts_json, now),
                )

            for pw in parsed_windows:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO ticket_windows (
                        id, provider, market, kind, eligibility,
                        open_at, open_date_local, open_precision,
                        close_display_at, close_exclusive_at, close_date_local, close_precision,
                        result_at, result_date_local, result_precision,
                        end_rule, tzid, timezone_basis, reported_status, source_id, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pw["id"],
                        pw["provider"],
                        pw["market"],
                        pw["kind"],
                        pw["eligibility"],
                        pw["open_at"],
                        pw["open_date_local"],
                        pw["open_precision"],
                        pw["close_display_at"],
                        pw["close_exclusive_at"],
                        pw["close_date_local"],
                        pw["close_precision"],
                        pw["result_at"],
                        pw["result_date_local"],
                        pw["result_precision"],
                        pw["end_rule"],
                        pw["tzid"],
                        pw["timezone_basis"],
                        pw["reported_status"],
                        pw["source_id"],
                        now,
                    ),
                )
                for iid in pw["item_ids"]:
                    conn.execute(
                        "INSERT OR IGNORE INTO window_items (window_id, item_id) VALUES (?, ?)",
                        (pw["id"], iid),
                    )

            conn.execute(
                """
                INSERT INTO schema_meta (key, value, updated_at)
                VALUES ('seed_version', ?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                """,
                (seed["seed_version"], now),
            )
            conn.execute("COMMIT;")
        except Exception:
            conn.execute("ROLLBACK;")
            raise

    # ------------------------------------------------------------------
    # Health / Readiness
    # ------------------------------------------------------------------
    def check_ready(self) -> dict[str, Any]:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT value FROM schema_meta WHERE key = 'seed_version'"
            ).fetchone()
            artist_count = conn.execute("SELECT COUNT(*) AS c FROM artists").fetchone()["c"]
            item_count = conn.execute("SELECT COUNT(*) AS c FROM items").fetchone()["c"]
            if not row or artist_count < 3:
                raise RuntimeError("Seed data not initialized")
            return {
                "ready": True,
                "seed_version": row["value"],
                "artists": artist_count,
                "items": item_count,
            }
        finally:
            self._close(conn)

    # ------------------------------------------------------------------
    # Artists & Aliases
    # ------------------------------------------------------------------
    def _row_to_artist(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["source_urls"] = json.loads(d.pop("source_urls_json", "[]"))
        return d

    def get_artist(self, artist_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM artists WHERE id = ?", (artist_id,)).fetchone()
            return self._row_to_artist(row) if row else None
        finally:
            self._close(conn)

    def get_artist_by_qid(self, qid: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM artists WHERE qid = ?", (qid,)).fetchone()
            return self._row_to_artist(row) if row else None
        finally:
            self._close(conn)

    def find_aliases(self, norm_query: str) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT a.*, al.ambiguous
                FROM aliases al
                JOIN artists a ON a.id = al.artist_id
                WHERE al.norm = ?
                ORDER BY a.coverage = 'deep' DESC, a.id ASC
                """,
                (norm_query,),
            ).fetchall()
            out = []
            for r in rows:
                amb = bool(r["ambiguous"])
                art = self._row_to_artist(r)
                art.pop("ambiguous", None)
                out.append({"artist": art, "ambiguous": amb})
            return out
        finally:
            self._close(conn)

    def upsert_generic_artist(
        self,
        *,
        artist_id: str,
        official_name: str,
        label_ko: str | None,
        qid: str | None,
        itunes_id: str | None,
        channel_id: str | None,
        official_url: str | None,
        source_urls: list[str],
        aliases: list[str],
        now: int,
    ) -> dict[str, Any]:
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                existing = None
                if qid:
                    existing = conn.execute(
                        "SELECT * FROM artists WHERE qid = ?", (qid,)
                    ).fetchone()
                if existing and existing["coverage"] == "deep":
                    conn.execute("COMMIT;")
                    return self._row_to_artist(existing)

                target_id = existing["id"] if existing else artist_id
                conn.execute(
                    """
                    INSERT INTO artists (
                        id, official_name, label_ko, market, coverage, qid,
                        itunes_id, channel_id, official_url, source_urls_json,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, 'jp', 'generic', ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        official_name = excluded.official_name,
                        label_ko = COALESCE(excluded.label_ko, artists.label_ko),
                        itunes_id = COALESCE(excluded.itunes_id, artists.itunes_id),
                        channel_id = COALESCE(excluded.channel_id, artists.channel_id),
                        official_url = COALESCE(excluded.official_url, artists.official_url),
                        source_urls_json = excluded.source_urls_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        target_id,
                        official_name,
                        label_ko,
                        qid,
                        itunes_id,
                        channel_id,
                        official_url,
                        json.dumps(source_urls[:4], ensure_ascii=False),
                        now,
                        now,
                    ),
                )
                for al in aliases:
                    norm = normalize_text(al)
                    if norm:
                        conn.execute(
                            "INSERT OR IGNORE INTO aliases (norm, artist_id, ambiguous) VALUES (?, ?, 0)",
                            (norm, target_id),
                        )
                if channel_id and channel_id.startswith("UC"):
                    yt_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
                    src_id = f"src_{target_id}_yt_atom"
                    conn.execute(
                        """
                        INSERT INTO sources (
                            id, artist_id, canonical_url, kind, publisher, access_policy, ttl_seconds
                        ) VALUES (?, ?, ?, 'youtube_atom', ?, 'public_feed', 900)
                        ON CONFLICT(canonical_url) DO NOTHING
                        """,
                        (src_id, target_id, yt_url, f"YouTube ({official_name})"),
                    )
                row = conn.execute("SELECT * FROM artists WHERE id = ?", (target_id,)).fetchone()
                conn.execute("COMMIT;")
                return self._row_to_artist(row)
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    # ------------------------------------------------------------------
    # Sources
    # ------------------------------------------------------------------
    def get_artist_feed_sources(self, artist_id: str) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT * FROM sources
                WHERE artist_id = ? AND access_policy = 'public_feed'
                ORDER BY id ASC
                """,
                (artist_id,),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            self._close(conn)

    def update_source_fetch(
        self,
        source_id: str,
        *,
        attempted_at: int,
        success: bool,
        etag: str | None = None,
        last_modified: str | None = None,
        error: str | None = None,
    ) -> None:
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                if success:
                    conn.execute(
                        """
                        UPDATE sources
                        SET attempted_at = ?, last_success_at = ?, last_error = NULL,
                            etag = COALESCE(?, etag), last_modified = COALESCE(?, last_modified)
                        WHERE id = ?
                        """,
                        (attempted_at, attempted_at, etag, last_modified, source_id),
                    )
                else:
                    conn.execute(
                        """
                        UPDATE sources
                        SET attempted_at = ?, last_error = ?
                        WHERE id = ?
                        """,
                        (attempted_at, error, source_id),
                    )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    def ensure_source(
        self,
        *,
        source_id: str,
        artist_id: str | None,
        canonical_url: str,
        kind: str,
        publisher: str,
        access_policy: str = "public_feed",
    ) -> str:
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute(
                    "SELECT id FROM sources WHERE canonical_url = ?", (canonical_url,)
                ).fetchone()
                if row:
                    conn.execute("COMMIT;")
                    return row["id"]
                conn.execute(
                    """
                    INSERT INTO sources (id, artist_id, canonical_url, kind, publisher, access_policy)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (source_id, artist_id, canonical_url, kind, publisher, access_policy),
                )
                conn.execute("COMMIT;")
                return source_id
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    # ------------------------------------------------------------------
    # Items, Windows & Revisioning
    # ------------------------------------------------------------------
    def _load_item_full(self, conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["notes"] = json.loads(item.pop("notes_json", "[]"))
        src_rows = conn.execute(
            """
            SELECT s.canonical_url, s.kind, s.last_error, s.last_success_at, s.attempted_at
            FROM item_sources isrc
            JOIN sources s ON s.id = isrc.source_id
            WHERE isrc.item_id = ?
            ORDER BY isrc.field_group = 'primary' DESC, s.id ASC
            """,
            (item["id"],),
        ).fetchall()
        item["source_urls"] = [r["canonical_url"] for r in src_rows]

        win_rows = conn.execute(
            """
            SELECT tw.*, s.canonical_url AS source_url
            FROM window_items wi
            JOIN ticket_windows tw ON tw.id = wi.window_id
            JOIN sources s ON s.id = tw.source_id
            WHERE wi.item_id = ?
            ORDER BY tw.id ASC
            """,
            (item["id"],),
        ).fetchall()
        item["windows"] = [dict(w) for w in win_rows]
        return item

    def get_item(self, item_id: str) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
            return self._load_item_full(conn, row) if row else None
        finally:
            self._close(conn)

    def get_artist_items(self, artist_id: str) -> list[dict[str, Any]]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM items WHERE artist_id = ? ORDER BY id ASC", (artist_id,)
            ).fetchall()
            return [self._load_item_full(conn, r) for r in rows]
        finally:
            self._close(conn)

    def get_version_facts(self, item_id: str, revision: int) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT facts_json FROM item_versions WHERE item_id = ? AND revision = ?",
                (item_id, revision),
            ).fetchone()
            return json.loads(row["facts_json"]) if row else None
        finally:
            self._close(conn)

    def upsert_ingested_item(
        self,
        *,
        item_id: str,
        artist_id: str,
        kind: str,
        origin_key: str,
        title: str,
        role: str,
        published_at: int | None,
        published_date_local: str | None,
        published_tzid: str | None,
        published_precision: str,
        published_tz_basis: str,
        source_id: str,
        source_mode: str,
        now: int,
        summary_ko: str | None = None,
        notes: list[str] | None = None,
        date_local: str | None = None,
        doors_at: int | None = None,
        start_at: int | None = None,
        end_at: int | None = None,
        venue: str | None = None,
        country: str | None = None,
        tzid: str | None = "Asia/Tokyo",
        timezone_basis: str = "explicit",
        precision: str = "unknown",
        fact_status: str = "confirmed",
    ) -> tuple[str, int, bool]:
        """Insert or update an item; bumps revision ONLY if semantic facts hash changes."""
        verified_on = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                existing = conn.execute(
                    """
                    SELECT * FROM items
                    WHERE artist_id = ? AND kind = ? AND origin_key = ?
                    """,
                    (artist_id, kind, origin_key),
                ).fetchone()

                if existing:
                    target_id = existing["id"]
                    # If curated seed item already exists with richer metadata (e.g. Pokémon partner video),
                    # attach source without clobbering curated title/role unless semantic fields change.
                    if existing["source_mode"] == "seed" and source_mode != "seed_update":
                        conn.execute(
                            "INSERT OR IGNORE INTO item_sources (item_id, source_id, field_group) VALUES (?, ?, 'feed')",
                            (target_id, source_id),
                        )
                        conn.execute(
                            "UPDATE items SET updated_at = ? WHERE id = ?",
                            (now, target_id),
                        )
                        conn.execute("COMMIT;")
                        return target_id, int(existing["revision"]), False

                    win_rows = conn.execute(
                        """
                        SELECT tw.* FROM window_items wi
                        JOIN ticket_windows tw ON tw.id = wi.window_id
                        WHERE wi.item_id = ?
                        """,
                        (target_id,),
                    ).fetchall()
                    candidate = {
                        "title": title,
                        "kind": kind,
                        "role": role,
                        "fact_status": fact_status,
                        "published_at": published_at,
                        "published_date_local": published_date_local,
                        "date_local": date_local,
                        "doors_at": doors_at,
                        "start_at": start_at,
                        "end_at": end_at,
                        "venue": venue,
                        "country": country,
                        "tzid": tzid,
                        "timezone_basis": timezone_basis,
                        "precision": precision,
                    }
                    snap = compute_facts_snapshot(candidate, [dict(w) for w in win_rows])
                    facts_json, new_hash = hash_facts(snap)
                    if new_hash == existing["payload_hash"]:
                        conn.execute(
                            "UPDATE items SET source_mode = ?, verified_on = ?, verified_at = ?, updated_at = ? WHERE id = ?",
                            (source_mode, verified_on, now, now, target_id),
                        )
                        conn.execute(
                            "INSERT OR IGNORE INTO item_sources (item_id, source_id, field_group) VALUES (?, ?, 'feed')",
                            (target_id, source_id),
                        )
                        conn.execute("COMMIT;")
                        return target_id, int(existing["revision"]), False

                    new_rev = int(existing["revision"]) + 1
                    conn.execute(
                        """
                        UPDATE items SET
                            title = ?, role = ?, summary_ko = COALESCE(?, summary_ko),
                            published_at = ?, published_date_local = ?, published_tzid = ?,
                            published_precision = ?, published_tz_basis = ?,
                            date_local = ?, doors_at = ?, start_at = ?, end_at = ?,
                            venue = ?, country = ?, tzid = ?, timezone_basis = ?,
                            precision = ?, fact_status = ?, source_mode = ?,
                            verified_on = ?, verified_at = ?,
                            notes_json = COALESCE(?, notes_json),
                            revision = ?, payload_hash = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            title,
                            role,
                            summary_ko,
                            published_at,
                            published_date_local,
                            published_tzid,
                            published_precision,
                            published_tz_basis,
                            date_local,
                            doors_at,
                            start_at,
                            end_at,
                            venue,
                            country,
                            tzid,
                            timezone_basis,
                            precision,
                            fact_status,
                            source_mode,
                            verified_on,
                            now,
                            json.dumps(notes, ensure_ascii=False) if notes is not None else None,
                            new_rev,
                            new_hash,
                            now,
                            target_id,
                        ),
                    )
                    conn.execute(
                        "INSERT INTO item_versions (item_id, revision, facts_json, changed_at) VALUES (?, ?, ?, ?)",
                        (target_id, new_rev, facts_json, now),
                    )
                    conn.execute(
                        "INSERT OR IGNORE INTO item_sources (item_id, source_id, field_group) VALUES (?, ?, 'feed')",
                        (target_id, source_id),
                    )
                    conn.execute("COMMIT;")
                    return target_id, new_rev, True

                # Brand-new item
                candidate = {
                    "title": title,
                    "kind": kind,
                    "role": role,
                    "fact_status": fact_status,
                    "published_at": published_at,
                    "published_date_local": published_date_local,
                    "date_local": date_local,
                    "doors_at": doors_at,
                    "start_at": start_at,
                    "end_at": end_at,
                    "venue": venue,
                    "country": country,
                    "tzid": tzid,
                    "timezone_basis": timezone_basis,
                    "precision": precision,
                }
                snap = compute_facts_snapshot(candidate, [])
                facts_json, new_hash = hash_facts(snap)
                conn.execute(
                    """
                    INSERT INTO items (
                        id, artist_id, kind, origin_key, title, role, summary_ko,
                        published_at, published_date_local, published_tzid,
                        published_precision, published_tz_basis,
                        date_local, doors_at, start_at, end_at, venue, country,
                        tzid, timezone_basis, precision, fact_status, source_mode,
                        verified_on, verified_at, notes_json, revision, payload_hash, updated_at
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?,
                        ?, ?, ?, 1, ?, ?
                    )
                    """,
                    (
                        item_id,
                        artist_id,
                        kind,
                        origin_key,
                        title,
                        role,
                        summary_ko,
                        published_at,
                        published_date_local,
                        published_tzid,
                        published_precision,
                        published_tz_basis,
                        date_local,
                        doors_at,
                        start_at,
                        end_at,
                        venue,
                        country,
                        tzid,
                        timezone_basis,
                        precision,
                        fact_status,
                        source_mode,
                        verified_on,
                        now,
                        json.dumps(notes or [], ensure_ascii=False),
                        new_hash,
                        now,
                    ),
                )
                conn.execute(
                    "INSERT INTO item_sources (item_id, source_id, field_group) VALUES (?, ?, 'primary')",
                    (item_id, source_id),
                )
                conn.execute(
                    "INSERT INTO item_versions (item_id, revision, facts_json, changed_at) VALUES (?, 1, ?, ?)",
                    (item_id, facts_json, now),
                )
                conn.execute("COMMIT;")
                return item_id, 1, True
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    def apply_item_patch(
        self,
        item_id: str,
        patch: dict[str, Any],
        *,
        now: int,
    ) -> tuple[int, bool]:
        """Update curated/stored item fields (e.g. correction or cancellation) with revision bump."""
        allowed = {
            "title",
            "role",
            "fact_status",
            "date_local",
            "doors_at",
            "start_at",
            "end_at",
            "venue",
            "country",
            "tzid",
            "timezone_basis",
            "precision",
            "published_at",
            "published_date_local",
        }
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
                if not row:
                    raise StoreError("NOT_FOUND", f"항목({item_id})을 찾을 수 없습니다.")
                updated = dict(row)
                for k, v in patch.items():
                    if k in allowed:
                        updated[k] = v
                win_rows = conn.execute(
                    """
                    SELECT tw.* FROM window_items wi
                    JOIN ticket_windows tw ON tw.id = wi.window_id
                    WHERE wi.item_id = ?
                    """,
                    (item_id,),
                ).fetchall()
                snap = compute_facts_snapshot(updated, [dict(w) for w in win_rows])
                facts_json, new_hash = hash_facts(snap)
                if new_hash == row["payload_hash"]:
                    conn.execute("UPDATE items SET updated_at = ? WHERE id = ?", (now, item_id))
                    conn.execute("COMMIT;")
                    return int(row["revision"]), False

                new_rev = int(row["revision"]) + 1
                conn.execute(
                    """
                    UPDATE items SET
                        title = ?, role = ?, fact_status = ?, date_local = ?,
                        doors_at = ?, start_at = ?, end_at = ?, venue = ?,
                        country = ?, tzid = ?, timezone_basis = ?, precision = ?,
                        published_at = ?, published_date_local = ?,
                        revision = ?, payload_hash = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        updated["title"],
                        updated["role"],
                        updated["fact_status"],
                        updated["date_local"],
                        updated["doors_at"],
                        updated["start_at"],
                        updated["end_at"],
                        updated["venue"],
                        updated["country"],
                        updated["tzid"],
                        updated["timezone_basis"],
                        updated["precision"],
                        updated["published_at"],
                        updated["published_date_local"],
                        new_rev,
                        new_hash,
                        now,
                        item_id,
                    ),
                )
                conn.execute(
                    "INSERT INTO item_versions (item_id, revision, facts_json, changed_at) VALUES (?, ?, ?, ?)",
                    (item_id, new_rev, facts_json, now),
                )
                conn.execute("COMMIT;")
                return new_rev, True
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    # ------------------------------------------------------------------
    # Sessions, Presented & Seen
    # ------------------------------------------------------------------
    def _hash_ref(self, session_ref: str) -> str:
        return hmac.new(self.scope_secret, session_ref.encode("utf-8"), hashlib.sha256).hexdigest()

    def create_session(self, now: int, binding_hash: str | None = None) -> tuple[str, str]:
        """Create a new persistent app session. Returns (raw_session_ref, scope_hash)."""
        raw_ref = secrets.token_urlsafe(32)
        scope_hash = self._hash_ref(raw_ref)
        expires_at = now + SESSION_TTL_SECONDS
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                conn.execute("DELETE FROM app_sessions WHERE expires_at <= ?", (now,))
                conn.execute(
                    """
                    INSERT INTO app_sessions (scope_hash, binding_hash, created_at, last_used_at, expires_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (scope_hash, binding_hash, now, now, expires_at),
                )
                conn.execute("COMMIT;")
                return raw_ref, scope_hash
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    def validate_session(
        self, session_ref: str, now: int, binding_hash: str | None = None
    ) -> str | None:
        scope_hash = self._hash_ref(session_ref)
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                row = conn.execute(
                    "SELECT * FROM app_sessions WHERE scope_hash = ?", (scope_hash,)
                ).fetchone()
                if not row or int(row["expires_at"]) <= now:
                    if row:
                        conn.execute("DELETE FROM app_sessions WHERE scope_hash = ?", (scope_hash,))
                    conn.execute("COMMIT;")
                    return None
                if row["binding_hash"] is not None and row["binding_hash"] != binding_hash:
                    conn.execute("COMMIT;")
                    return None
                conn.execute(
                    "UPDATE app_sessions SET last_used_at = ?, expires_at = ? WHERE scope_hash = ?",
                    (now, now + SESSION_TTL_SECONDS, scope_hash),
                )
                conn.execute("COMMIT;")
                return scope_hash
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    def record_presented(
        self, scope_hash: str, pairs: list[tuple[str, int]], now: int
    ) -> None:
        if not pairs:
            return
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                for item_id, rev in pairs:
                    conn.execute(
                        """
                        INSERT INTO presented_items (scope_hash, item_id, revision, presented_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(scope_hash, item_id, revision) DO UPDATE SET
                            presented_at = excluded.presented_at
                        """,
                        (scope_hash, item_id, rev, now),
                    )
                conn.execute("COMMIT;")
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    def get_seen_map(self, scope_hash: str) -> dict[str, int]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT item_id, seen_revision FROM seen_items WHERE scope_hash = ?",
                (scope_hash,),
            ).fetchall()
            return {r["item_id"]: int(r["seen_revision"]) for r in rows}
        finally:
            self._close(conn)

    def mark_items_seen(
        self,
        scope_hash: str,
        pairs: list[tuple[str, int]],
        now: int,
    ) -> list[dict[str, Any]]:
        """Atomically mark presented (item_id, revision) pairs seen for this session."""
        # Check for conflicting revisions of same item_id in one request
        dedup: dict[str, int] = {}
        for item_id, rev in pairs:
            if item_id in dedup and dedup[item_id] != rev:
                raise StoreError(
                    "INVALID_ARGUMENT",
                    "동일 항목에 서로 다른 판본을 함께 요청할 수 없습니다.",
                )
            dedup[item_id] = rev

        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                for item_id, rev in dedup.items():
                    pres = conn.execute(
                        """
                        SELECT 1 FROM presented_items
                        WHERE scope_hash = ? AND item_id = ? AND revision = ?
                        """,
                        (scope_hash, item_id, rev),
                    ).fetchone()
                    if not pres:
                        raise StoreError(
                            "NOT_PRESENTED",
                            "현재 세션에서 제시되지 않은 항목 또는 판본은 읽음 처리할 수 없습니다.",
                        )
                accepted: list[dict[str, Any]] = []
                for item_id, rev in dedup.items():
                    conn.execute(
                        """
                        INSERT INTO seen_items (scope_hash, item_id, seen_revision, seen_at)
                        VALUES (?, ?, ?, ?)
                        ON CONFLICT(scope_hash, item_id) DO UPDATE SET
                            seen_revision = MAX(seen_items.seen_revision, excluded.seen_revision),
                            seen_at = excluded.seen_at
                        """,
                        (scope_hash, item_id, rev, now),
                    )
                    accepted.append({"item_id": item_id, "revision": rev})
                conn.execute("COMMIT;")
                return accepted
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    # ------------------------------------------------------------------
    # Calendar Links & Monotonic Sequences
    # ------------------------------------------------------------------
    def issue_calendar_link(
        self,
        *,
        item_id: str,
        window_id: str | None,
        target: str,
        revision: int,
        uid: str,
        starts_at_utc: int,
        content_hash: str,
        now: int,
        expires_at: int,
    ) -> tuple[str, int]:
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                seq_row = conn.execute(
                    "SELECT content_hash, sequence FROM calendar_sequences WHERE uid = ?",
                    (uid,),
                ).fetchone()
                if not seq_row:
                    sequence = 0
                    conn.execute(
                        "INSERT INTO calendar_sequences (uid, content_hash, sequence) VALUES (?, ?, 0)",
                        (uid, content_hash),
                    )
                elif seq_row["content_hash"] == content_hash:
                    sequence = int(seq_row["sequence"])
                else:
                    sequence = int(seq_row["sequence"]) + 1
                    conn.execute(
                        "UPDATE calendar_sequences SET content_hash = ?, sequence = ? WHERE uid = ?",
                        (content_hash, sequence, uid),
                    )

                conn.execute(
                    """
                    INSERT INTO calendar_links (
                        token_hash, item_id, window_id, target, revision, uid,
                        starts_at_utc, issued_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        token_hash,
                        item_id,
                        window_id,
                        target,
                        revision,
                        uid,
                        starts_at_utc,
                        now,
                        expires_at,
                    ),
                )
                conn.execute("COMMIT;")
                return raw_token, sequence
            except Exception:
                conn.execute("ROLLBACK;")
                raise
            finally:
                self._close(conn)

    def lookup_calendar_link(self, raw_token: str) -> dict[str, Any] | None:
        token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT cl.*, cs.sequence
                FROM calendar_links cl
                LEFT JOIN calendar_sequences cs ON cs.uid = cl.uid
                WHERE cl.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
            return dict(row) if row else None
        finally:
            self._close(conn)
