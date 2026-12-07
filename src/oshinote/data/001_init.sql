PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS artists (
    id TEXT PRIMARY KEY,
    official_name TEXT NOT NULL,
    label_ko TEXT,
    market TEXT NOT NULL DEFAULT 'jp',
    coverage TEXT NOT NULL CHECK (coverage IN ('deep', 'generic')),
    qid TEXT UNIQUE,
    mbid TEXT,
    itunes_id TEXT,
    channel_id TEXT,
    youtube_handle TEXT,
    official_url TEXT,
    source_urls_json TEXT NOT NULL DEFAULT '[]',
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS aliases (
    norm TEXT NOT NULL,
    artist_id TEXT NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    ambiguous INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (norm, artist_id)
);

CREATE INDEX IF NOT EXISTS idx_aliases_norm ON aliases(norm);

CREATE TABLE IF NOT EXISTS sources (
    id TEXT PRIMARY KEY,
    artist_id TEXT REFERENCES artists(id) ON DELETE CASCADE,
    canonical_url TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    publisher TEXT NOT NULL,
    access_policy TEXT NOT NULL DEFAULT 'public',
    etag TEXT,
    last_modified TEXT,
    attempted_at INTEGER,
    last_success_at INTEGER,
    last_error TEXT,
    ttl_seconds INTEGER NOT NULL DEFAULT 900
);

CREATE INDEX IF NOT EXISTS idx_sources_artist ON sources(artist_id);

CREATE TABLE IF NOT EXISTS items (
    id TEXT PRIMARY KEY,
    artist_id TEXT NOT NULL REFERENCES artists(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('concert', 'broadcast', 'video', 'campaign', 'popup', 'store_notice', 'release', 'notice')),
    origin_key TEXT NOT NULL,
    title TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'official',
    summary_ko TEXT,
    published_at INTEGER,
    published_date_local TEXT,
    published_tzid TEXT,
    published_precision TEXT NOT NULL DEFAULT 'unknown',
    published_tz_basis TEXT NOT NULL DEFAULT 'unknown',
    date_local TEXT,
    doors_at INTEGER,
    doors_tzid TEXT,
    doors_precision TEXT NOT NULL DEFAULT 'unknown',
    doors_tz_basis TEXT NOT NULL DEFAULT 'unknown',
    start_at INTEGER,
    end_at INTEGER,
    venue TEXT,
    country TEXT,
    tzid TEXT,
    timezone_basis TEXT NOT NULL DEFAULT 'unknown',
    precision TEXT NOT NULL DEFAULT 'unknown',
    fact_status TEXT NOT NULL DEFAULT 'confirmed' CHECK (fact_status IN ('confirmed', 'unverified', 'conflict', 'cancelled')),
    source_mode TEXT NOT NULL DEFAULT 'seed',
    verified_on TEXT,
    verified_at INTEGER,
    notes_json TEXT NOT NULL DEFAULT '[]',
    revision INTEGER NOT NULL DEFAULT 1,
    payload_hash TEXT NOT NULL,
    updated_at INTEGER NOT NULL,
    UNIQUE (artist_id, kind, origin_key)
);

CREATE INDEX IF NOT EXISTS idx_items_artist ON items(artist_id);

CREATE TABLE IF NOT EXISTS ticket_windows (
    id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    market TEXT,
    kind TEXT NOT NULL CHECK (kind IN ('fc_lottery', 'general', 'resale', 'campaign', 'other')),
    eligibility TEXT,
    open_at INTEGER,
    open_date_local TEXT,
    open_precision TEXT NOT NULL DEFAULT 'unknown',
    close_display_at INTEGER,
    close_exclusive_at INTEGER,
    close_date_local TEXT,
    close_precision TEXT NOT NULL DEFAULT 'unknown',
    result_at INTEGER,
    result_date_local TEXT,
    result_precision TEXT NOT NULL DEFAULT 'unknown',
    end_rule TEXT NOT NULL DEFAULT 'unknown' CHECK (end_rule IN ('fixed', 'until_capacity', 'unknown')),
    tzid TEXT,
    timezone_basis TEXT NOT NULL DEFAULT 'unknown',
    reported_status TEXT CHECK (reported_status IS NULL OR reported_status IN ('not_started', 'in_window', 'closed', 'sold_out', 'capacity_unknown', 'unverified', 'cancelled')),
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE RESTRICT,
    updated_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS window_items (
    window_id TEXT NOT NULL REFERENCES ticket_windows(id) ON DELETE CASCADE,
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    PRIMARY KEY (window_id, item_id)
);

CREATE INDEX IF NOT EXISTS idx_window_items_item ON window_items(item_id);

CREATE TABLE IF NOT EXISTS item_sources (
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    source_id TEXT NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    field_group TEXT NOT NULL DEFAULT 'primary',
    PRIMARY KEY (item_id, source_id, field_group)
);

CREATE TABLE IF NOT EXISTS item_versions (
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    facts_json TEXT NOT NULL,
    changed_at INTEGER NOT NULL,
    PRIMARY KEY (item_id, revision)
);

CREATE TABLE IF NOT EXISTS app_sessions (
    scope_hash TEXT PRIMARY KEY,
    binding_hash TEXT,
    created_at INTEGER NOT NULL,
    last_used_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS presented_items (
    scope_hash TEXT NOT NULL REFERENCES app_sessions(scope_hash) ON DELETE CASCADE,
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    revision INTEGER NOT NULL,
    presented_at INTEGER NOT NULL,
    PRIMARY KEY (scope_hash, item_id, revision)
);

CREATE TABLE IF NOT EXISTS seen_items (
    scope_hash TEXT NOT NULL REFERENCES app_sessions(scope_hash) ON DELETE CASCADE,
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    seen_revision INTEGER NOT NULL,
    seen_at INTEGER NOT NULL,
    PRIMARY KEY (scope_hash, item_id)
);

CREATE TABLE IF NOT EXISTS calendar_sequences (
    uid TEXT PRIMARY KEY,
    content_hash TEXT NOT NULL,
    sequence INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS calendar_links (
    token_hash TEXT PRIMARY KEY,
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    window_id TEXT REFERENCES ticket_windows(id) ON DELETE CASCADE,
    target TEXT NOT NULL CHECK (target IN ('event_start', 'window_close')),
    revision INTEGER NOT NULL,
    uid TEXT NOT NULL,
    starts_at_utc INTEGER NOT NULL,
    issued_at INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_calendar_links_item ON calendar_links(item_id);
