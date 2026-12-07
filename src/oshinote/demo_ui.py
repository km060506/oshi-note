"""Editorial-grade interactive demo & inspector web UI for Oshi Note (오시노트)."""

from __future__ import annotations

DEMO_HTML = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>오시노트 (Oshi Note) · J-POP 공식 일정·마감 에이전트</title>
<link rel="preconnect" href="https://cdn.jsdelivr.net" />
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.min.css" />
<style>
  :root {
    --bg: #070911;
    --surface: rgba(18, 22, 37, 0.86);
    --surface-solid: #121625;
    --surface-elev: rgba(27, 33, 56, 0.92);
    --border: rgba(255, 255, 255, 0.09);
    --border-strong: rgba(255, 255, 255, 0.16);
    --text: #f3f5ff;
    --text-soft: #b9c2e0;
    --muted: #8490b5;
    --accent: #7b70ff;
    --accent-pink: #f472b6;
    --accent-grad: linear-gradient(135deg, #7b70ff 0%, #c084fc 55%, #f472b6 100%);
    --emerald: #34d399;
    --amber: #fbbf24;
    --rose: #fb7185;
    --sky: #38bdf8;
    --radius-lg: 18px;
    --radius-md: 12px;
    --shadow: 0 20px 50px rgba(0, 0, 0, 0.45);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; min-height: 100%; }
  body {
    font-family: "Pretendard", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
    background:
      radial-gradient(900px 420px at 12% -8%, rgba(123, 112, 255, 0.22), transparent 60%),
      radial-gradient(760px 380px at 88% -6%, rgba(244, 114, 182, 0.16), transparent 62%),
      var(--bg);
    color: var(--text);
    line-height: 1.55;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }

  /* Top Navigation */
  .topbar {
    position: sticky; top: 0; z-index: 30;
    backdrop-filter: blur(18px);
    background: rgba(7, 9, 17, 0.78);
    border-bottom: 1px solid var(--border);
  }
  .topbar-inner {
    max-width: 1280px; margin: 0 auto; padding: 14px 24px;
    display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .brand-mark {
    width: 38px; height: 38px; border-radius: 11px;
    background: var(--accent-grad);
    display: grid; place-items: center; font-weight: 800; font-size: 17px; color: #090b15;
    box-shadow: 0 8px 22px rgba(123, 112, 255, 0.35);
  }
  .brand-title { font-size: 17px; font-weight: 800; letter-spacing: -0.02em; display: flex; align-items: center; gap: 8px; }
  .brand-sub { font-size: 12px; color: var(--muted); }
  .top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

  .badge {
    display: inline-flex; align-items: center; gap: 6px;
    padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 600;
    border: 1px solid var(--border); background: rgba(255,255,255,0.04); color: var(--text-soft);
  }
  .badge.live { border-color: rgba(52, 211, 153, 0.35); background: rgba(16, 185, 129, 0.12); color: var(--emerald); }
  .badge.warn { border-color: rgba(251, 191, 36, 0.35); background: rgba(245, 158, 11, 0.12); color: var(--amber); }
  .badge.closed { border-color: rgba(251, 113, 133, 0.35); background: rgba(244, 63, 94, 0.12); color: var(--rose); }
  .badge.accent { border-color: rgba(123, 112, 255, 0.45); background: rgba(123, 112, 255, 0.16); color: #c4bfff; }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--emerald); box-shadow: 0 0 10px var(--emerald); }

  /* Container */
  .container { max-width: 1280px; margin: 0 auto; padding: 26px 24px 72px; }

  /* Hero Search Panel */
  .hero {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--radius-lg); padding: 24px; box-shadow: var(--shadow);
    margin-bottom: 22px;
  }
  .hero-head {
    display: flex; align-items: flex-end; justify-content: space-between; gap: 16px;
    flex-wrap: wrap; margin-bottom: 16px;
  }
  .hero-head h1 { margin: 0; font-size: 23px; font-weight: 800; letter-spacing: -0.025em; }
  .hero-head h1 span { background: var(--accent-grad); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
  .hero-head p { margin: 4px 0 0; font-size: 13.5px; color: var(--muted); }

  .search-bar {
    display: flex; gap: 10px; flex-wrap: wrap; align-items: center;
  }
  .search-input-wrap {
    position: relative; flex: 1; min-width: 240px;
  }
  .search-input-wrap input {
    width: 100%; padding: 13px 16px 13px 42px;
    border-radius: 13px; border: 1px solid var(--border-strong);
    background: rgba(9, 11, 20, 0.88); color: var(--text); font-size: 15px; font-weight: 500;
    outline: none; transition: border-color 0.18s, box-shadow 0.18s;
  }
  .search-input-wrap input:focus {
    border-color: var(--accent); box-shadow: 0 0 0 3px rgba(123, 112, 255, 0.22);
  }
  .search-icon {
    position: absolute; left: 14px; top: 50%; transform: translateY(-50%);
    color: var(--muted); font-size: 16px; pointer-events: none;
  }

  .segmented {
    display: inline-flex; padding: 4px; border-radius: 12px;
    background: rgba(9, 11, 20, 0.85); border: 1px solid var(--border);
  }
  .segmented button {
    border: 0; background: transparent; color: var(--muted); font-size: 12.5px; font-weight: 600;
    padding: 8px 12px; border-radius: 9px; cursor: pointer; transition: all 0.15s;
  }
  .segmented button.active {
    background: rgba(123, 112, 255, 0.24); color: var(--text);
    box-shadow: inset 0 0 0 1px rgba(123, 112, 255, 0.4);
  }

  .btn {
    border: 0; border-radius: 12px; padding: 11px 18px; font-size: 13.5px; font-weight: 700;
    cursor: pointer; transition: transform 0.12s, opacity 0.15s, border-color 0.15s;
    display: inline-flex; align-items: center; gap: 6px; text-decoration: none;
  }
  .btn:active { transform: translateY(1px); }
  .btn-primary { background: var(--accent-grad); color: #090b15; box-shadow: 0 8px 20px rgba(123, 112, 255, 0.28); }
  .btn-ghost { background: rgba(255,255,255,0.05); color: var(--text); border: 1px solid var(--border); font-weight: 600; }
  .btn-ghost:hover { border-color: var(--border-strong); background: rgba(255,255,255,0.09); }
  .btn-sm { padding: 7px 12px; font-size: 12px; border-radius: 9px; }

  /* Featured Artist Roster */
  .roster-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
    gap: 10px; margin-top: 16px;
  }
  .artist-tile {
    text-align: left; padding: 12px 14px; border-radius: 13px; cursor: pointer;
    border: 1px solid var(--border); background: rgba(255, 255, 255, 0.03);
    color: var(--text); transition: all 0.16s; display: flex; flex-direction: column; gap: 3px;
  }
  .artist-tile:hover { border-color: rgba(123, 112, 255, 0.55); background: rgba(123, 112, 255, 0.09); transform: translateY(-1px); }
  .artist-tile .t-top { display: flex; align-items: center; justify-content: space-between; font-size: 14px; font-weight: 700; }
  .artist-tile .t-sub { font-size: 12px; color: var(--muted); }
  .quick-edge { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; align-items: center; }
  .edge-pill {
    padding: 5px 11px; border-radius: 999px; font-size: 12px; font-weight: 600;
    border: 1px solid var(--border); background: rgba(255,255,255,0.03); color: var(--text-soft);
    cursor: pointer; transition: all 0.15s;
  }
  .edge-pill:hover { border-color: var(--accent-pink); color: #fff; }

  /* Workspace 2-Column */
  .workspace {
    display: grid; grid-template-columns: minmax(0, 1.55fr) minmax(320px, 0.95fr);
    gap: 20px; align-items: start;
  }
  @media (max-width: 960px) {
    .workspace { grid-template-columns: 1fr; }
  }

  .panel {
    background: var(--surface); border: 1px solid var(--border);
    border-radius: var(--radius-lg); padding: 20px; box-shadow: var(--shadow);
  }
  .sticky-panel { position: sticky; top: 82px; }
  .panel-header {
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    flex-wrap: wrap; padding-bottom: 14px; border-bottom: 1px solid var(--border); margin-bottom: 14px;
  }
  .panel-header h2 { margin: 0; font-size: 16px; font-weight: 800; }

  /* Alerts */
  .banner {
    border-radius: 12px; padding: 12px 14px; font-size: 13px; margin-bottom: 12px;
    border: 1px solid var(--border);
  }
  .banner.ok { background: rgba(16, 185, 129, 0.11); border-color: rgba(52, 211, 153, 0.35); color: #a7f3d0; }
  .banner.warn { background: rgba(245, 158, 11, 0.11); border-color: rgba(251, 191, 36, 0.35); color: #fde68a; }
  .banner.err { background: rgba(244, 63, 94, 0.12); border-color: rgba(251, 113, 133, 0.4); color: #fecdd3; }

  /* Event Ticket Cards */
  .event-card {
    position: relative; overflow: hidden;
    background: var(--surface-elev); border: 1px solid var(--border);
    border-radius: 15px; padding: 16px 16px 14px 20px; margin-bottom: 12px;
    transition: border-color 0.15s;
  }
  .event-card:hover { border-color: var(--border-strong); }
  .event-card::before {
    content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
    background: var(--strip, var(--accent));
  }
  .kind-concert { --strip: #a855f7; }
  .kind-campaign { --strip: #f472b6; }
  .kind-popup { --strip: #38bdf8; }
  .kind-broadcast { --strip: #fbbf24; }
  .kind-video { --strip: #fb7185; }
  .kind-store_notice { --strip: #818cf8; }
  .kind-release { --strip: #34d399; }

  .card-top { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; }
  .card-title { font-size: 15px; font-weight: 700; line-height: 1.4; color: #fff; }
  .card-badges { display: flex; flex-wrap: wrap; gap: 5px; flex-shrink: 0; }

  .time-grid {
    display: grid; grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
    gap: 8px; margin: 12px 0; padding: 10px 12px;
    border-radius: 11px; background: rgba(7, 9, 17, 0.55); border: 1px solid rgba(255,255,255,0.05);
  }
  .time-cell label { display: block; font-size: 11px; color: var(--muted); margin-bottom: 2px; }
  .time-cell div { font-size: 12.5px; font-weight: 600; color: var(--text); }

  .window-box {
    margin: 10px 0; padding: 11px 13px; border-radius: 11px;
    background: rgba(10, 13, 24, 0.72); border: 1px dashed rgba(255,255,255,0.14);
    display: grid; gap: 6px;
  }
  .window-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-size: 13px; }
  .window-meta { font-size: 12px; color: var(--text-soft); display: flex; flex-wrap: wrap; gap: 12px; }

  .card-actions {
    display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin-top: 10px;
    padding-top: 10px; border-top: 1px solid rgba(255,255,255,0.06);
  }
  .card-actions a.ext { margin-left: auto; font-size: 12px; font-weight: 600; color: #a5b4fc; text-decoration: none; }
  .card-actions a.ext:hover { text-decoration: underline; }

  /* ICS Pass Card */
  .ics-pass {
    border-radius: 15px; padding: 16px;
    background: linear-gradient(145deg, rgba(16, 185, 129, 0.16), rgba(123, 112, 255, 0.14));
    border: 1px solid rgba(52, 211, 153, 0.4);
    margin-bottom: 14px;
  }
  .ics-pass h3 { margin: 0 0 6px; font-size: 15px; color: #ecfdf5; }
  .ics-kv { font-size: 12.5px; color: var(--text-soft); display: grid; gap: 4px; margin: 10px 0 12px; }
  .ics-kv code { color: #a7f3d0; font-size: 12px; }

  /* Detail Panel */
  .detail-notes { margin: 10px 0; padding-left: 18px; font-size: 13px; color: var(--text-soft); }
  .detail-notes li { margin-bottom: 5px; }
  .empty-state {
    text-align: center; padding: 34px 16px; color: var(--muted); font-size: 13.5px;
    border: 1px dashed var(--border); border-radius: 14px;
  }

  /* Collapsible MCP Inspector */
  .inspector-drawer {
    margin-top: 22px; display: none;
  }
  .inspector-drawer.open { display: block; }
  pre.codebox {
    margin: 0; background: #05070e; border: 1px solid var(--border);
    border-radius: 12px; padding: 14px; font-size: 12px; overflow-x: auto;
    max-height: 360px; color: #c7d2fe; line-height: 1.5;
  }
  a { color: #a5b4fc; }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <div class="brand-mark">ON</div>
      <div>
        <div class="brand-title">오시노트 <span class="badge accent">Oshi Note · MCP v1</span></div>
        <div class="brand-sub">언어 장벽을 넘는 J-POP 공식 공지·마감·캘린더 에이전트</div>
      </div>
    </div>
    <div class="top-actions">
      <span id="health-badge" class="badge"><span class="dot"></span>연결 확인 중...</span>
      <span id="session-badge" class="badge">세션: 새 대화</span>
      <button class="btn btn-ghost btn-sm" onclick="resetSession()">↺ 새 세션</button>
      <button class="btn btn-ghost btn-sm" onclick="toggleInspector()">🧪 MCP JSON</button>
    </div>
  </div>
</header>

<div class="container">
  <section class="hero">
    <div class="hero-head">
      <div>
        <h1><span>“신청은 이미 끝났는데, 공연은 왜 내년에 있지?”</span></h1>
        <p>한국어 별명으로 물으면 일본 공식 원문·실시간 피드에서 입장·개연·추첨 마감을 정확히 분리하고, 읽음 이후 변경과 .ics 캘린더까지 돌려줍니다.</p>
      </div>
    </div>

    <div class="search-bar">
      <div class="search-input-wrap">
        <span class="search-icon">🔍</span>
        <input id="query-input" value="바운디" placeholder="아티스트 이름 또는 별명 입력 (예: 수염단, 바운디, 백넘버 밴드, YOASOBI)" onkeydown="if(event.key==='Enter') runResolveAndBrief()" />
      </div>
      <div class="segmented" id="period-group">
        <button data-val="upcoming" class="active" onclick="setPeriod('upcoming')">다가오는 일정</button>
        <button data-val="week" onclick="setPeriod('week')">이번 주</button>
        <button data-val="recent" onclick="setPeriod('recent')">최근 30일</button>
      </div>
      <div class="segmented" id="filter-group">
        <button data-val="unseen" class="active" onclick="setFilter('unseen')">안 본 소식</button>
        <button data-val="all" onclick="setFilter('all')">전체</button>
      </div>
      <button class="btn btn-primary" onclick="runResolveAndBrief()">브리핑 조회</button>
    </div>

    <div class="roster-grid">
      <button class="artist-tile" onclick="quickRun('수염단', 'recent')">
        <div class="t-top"><span>Official髭男dism</span><span class="badge accent">심층</span></div>
        <div class="t-sub">별명 ‘수염단’ · 12/15 23:59 캠페인 · 실시간 스토어 &amp; 파트너 MV</div>
      </button>
      <button class="artist-tile" onclick="quickRun('바운디', 'upcoming')">
        <div class="t-top"><span>Vaundy</span><span class="badge accent">심층</span></div>
        <div class="t-sub">닫힌 11/26 Pia 추첨 차단 vs 2027-12-04 치바 공연 .ics</div>
      </button>
      <button class="artist-tile" onclick="quickRun('백넘버 밴드', 'upcoming')">
        <div class="t-top"><span>back number</span><span class="badge accent">심층</span></div>
        <div class="t-sub">12/16 도쿄 팝업(정원마감) · 12/04 종료 FC 추첨 · 생방송</div>
      </button>
    </div>

    <div class="quick-edge">
      <span style="font-size:12px; color:var(--muted); margin-right:4px;">엣지 케이스 즉시 검증:</span>
      <button class="edge-pill" onclick="quickRun('YOASOBI', 'recent')">🌐 YOASOBI (범용 Wikidata+YouTube)</button>
      <button class="edge-pill" onclick="quickRun('백넘버', 'upcoming')">❓ ‘백넘버’ 단독 (동명이인 되묻기)</button>
      <button class="edge-pill" onclick="quickRun('잡지 백넘버', 'upcoming')">🚫 ‘잡지 백넘버’ (비음악 차단)</button>
      <button class="edge-pill" onclick="quickRun('존재하지않는가수zxq999', 'recent')">🔎 없는 아티스트 (not_found)</button>
    </div>

    <div id="resolve-banner" style="margin-top:14px;"></div>
  </section>

  <div class="workspace">
    <!-- Left: Briefing Timeline -->
    <section class="panel">
      <div class="panel-header">
        <h2 id="brief-heading">📋 공식 브리핑 타임라인</h2>
        <div style="display:flex; gap:8px; align-items:center; flex-wrap:wrap;">
          <span id="brief-meta" style="font-size:12px; color:var(--muted);"></span>
          <button class="btn btn-ghost btn-sm" onclick="refreshBrief()">↻ 같은 세션 재조회</button>
        </div>
      </div>
      <div id="brief-warnings"></div>
      <div id="brief-list">
        <div class="empty-state">위에서 아티스트 카드나 [브리핑 조회]를 눌러 실시간 공식 소식과 마감 판정을 확인해 보세요.</div>
      </div>
    </section>

    <!-- Right: Detail & ICS Pass -->
    <aside class="panel sticky-panel">
      <div class="panel-header">
        <h2>🎫 회차 대조 &amp; .ics 캘린더</h2>
      </div>
      <div id="ics-slot"></div>
      <div id="detail-slot">
        <div class="empty-state">왼쪽 브리핑 카드에서 <b>[상세 대조]</b> 또는 <b>[캘린더 .ics 발급]</b>을 누르면 현지·한국 시각 비교와 원문 근거가 여기에 표시됩니다.</div>
      </div>
    </aside>
  </div>

  <!-- Collapsible Developer MCP JSON Inspector -->
  <section id="inspector-drawer" class="panel inspector-drawer">
    <div class="panel-header">
      <h2 id="inspector-title">🧪 마지막 MCP 도구 응답 JSON</h2>
      <button class="btn btn-ghost btn-sm" onclick="toggleInspector()">닫기</button>
    </div>
    <pre id="raw-json" class="codebox">{}</pre>
  </section>
</div>

<script>
let state = {
  artistId: null,
  sessionRef: null,
  period: "upcoming",
  filter: "unseen",
};

const KIND_LABELS = {
  concert: "공연",
  broadcast: "방송",
  video: "공식 영상",
  campaign: "캠페인",
  popup: "팝업",
  store_notice: "스토어",
  release: "발매",
  notice: "공지",
};

const STATUS_KO = {
  in_window: ["접수 중", "live"],
  not_started: ["접수 예정", "accent"],
  closed: ["마감됨", "closed"],
  sold_out: ["매진", "closed"],
  capacity_unknown: ["정원 마감형(잔여 미확인)", "warn"],
  unverified: ["미확인", "warn"],
  cancelled: ["취소됨", "closed"],
  scheduled: ["예정", "accent"],
  ongoing: ["진행 중", "live"],
  ended: ["종료", "closed"],
  unknown: ["시각 미확인", ""],
};

function statusBadge(code) {
  const [label, cls] = STATUS_KO[code] || [code, ""];
  return `<span class="badge ${cls}">${label}</span>`;
}

function setPeriod(val) {
  state.period = val;
  document.querySelectorAll("#period-group button").forEach(b => b.classList.toggle("active", b.dataset.val === val));
  if (state.artistId) refreshBrief();
}

function setFilter(val) {
  state.filter = val;
  document.querySelectorAll("#filter-group button").forEach(b => b.classList.toggle("active", b.dataset.val === val));
  if (state.artistId) refreshBrief();
}

function toggleInspector() {
  document.getElementById("inspector-drawer").classList.toggle("open");
}

function updateSessionBadge() {
  const el = document.getElementById("session-badge");
  if (state.sessionRef) {
    el.textContent = `세션 유지 중 · ${state.sessionRef.slice(0, 6)}…`;
    el.className = "badge live";
  } else {
    el.textContent = "세션: 새 대화";
    el.className = "badge";
  }
}

function resetSession() {
  state.sessionRef = null;
  updateSessionBadge();
  document.getElementById("ics-slot").innerHTML =
    '<div class="banner ok">새 세션을 시작했습니다. 이전 세션의 읽음 기록과 완전히 격리됩니다.</div>';
  if (state.artistId) refreshBrief();
}

async function callTool(name, args) {
  const res = await fetch(`/demo/call/${name}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(args),
  });
  const data = await res.json();
  document.getElementById("inspector-title").textContent = `🧪 MCP 도구 응답 · ${name}`;
  document.getElementById("raw-json").textContent = JSON.stringify({ tool: name, arguments: args, response: data }, null, 2);
  return data;
}

function quickRun(query, period) {
  document.getElementById("query-input").value = query;
  state.period = period;
  document.querySelectorAll("#period-group button").forEach(b => b.classList.toggle("active", b.dataset.val === period));
  runResolveAndBrief();
}

async function runResolveAndBrief() {
  const query = document.getElementById("query-input").value.trim();
  if (!query) return;
  const banner = document.getElementById("resolve-banner");
  banner.innerHTML = '<div class="banner">아티스트 신원 확인 중 (resolve_artist)...</div>';
  document.getElementById("ics-slot").innerHTML = "";

  const r = await callTool("resolve_artist", { query });
  if (!r.ok) {
    banner.innerHTML = `<div class="banner err"><strong>[${r.error.code}]</strong> ${r.error.message}</div>`;
    return;
  }
  const d = r.data;
  if (d.resolution === "matched") {
    state.artistId = d.artist.artist_id;
    const covLabel = d.artist.coverage === "deep" ? "심층 검수 3팀" : "범용 공식 조회";
    banner.innerHTML = `<div class="banner ok" style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;">
      <div>
        <strong>${d.artist.official_name}</strong>
        ${d.artist.label_ko ? `(${d.artist.label_ko})` : ""}
        · <span class="badge accent">${covLabel}</span>
        · Wikidata <code>${d.artist.qid || "-"}</code>
      </div>
      ${d.artist.official_url ? `<a href="${d.artist.official_url}" target="_blank" style="font-weight:700;">공식 사이트 ↗</a>` : ""}
    </div>`;
    await refreshBrief();
  } else if (d.resolution === "ambiguous") {
    state.artistId = null;
    const btns = d.candidates.map(c =>
      `<button class="btn btn-primary btn-sm" onclick="selectCandidate('${c.artist_id}', '${c.official_name.replace(/'/g, "")}')">${c.official_name} (${c.label_ko || c.artist_id}) 선택</button>`
    ).join(" ");
    banner.innerHTML = `<div class="banner warn">
      <div><strong>확인이 필요합니다 (ambiguous):</strong> ${d.question}</div>
      <div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;">${btns}</div>
    </div>`;
    document.getElementById("brief-list").innerHTML = '<div class="empty-state">위에서 정확한 아티스트 후보를 선택해 주세요.</div>';
  } else {
    state.artistId = null;
    banner.innerHTML = `<div class="banner warn"><strong>[${d.resolution}]</strong> ${d.question || "일치하는 음악 아티스트를 찾지 못했습니다."}</div>`;
    document.getElementById("brief-list").innerHTML = '<div class="empty-state">조회할 아티스트가 확정되지 않았습니다. 허위 일정이나 추측 링크를 생성하지 않습니다.</div>';
  }
}

async function selectCandidate(artistId, name) {
  state.artistId = artistId;
  await callTool("resolve_artist", { query: name, selected_artist_id: artistId });
  document.getElementById("resolve-banner").innerHTML = `<div class="banner ok"><strong>후보 확정:</strong> ${name} (<code>${artistId}</code>)</div>`;
  await refreshBrief();
}

async function refreshBrief() {
  if (!state.artistId) return;
  const listEl = document.getElementById("brief-list");
  listEl.innerHTML = '<div class="empty-state">공식 검수 데이터와 실시간 Atom 피드를 병합하는 중...</div>';

  const args = {
    artist_id: state.artistId,
    period: state.period,
    filter: state.filter,
    limit: 10,
  };
  if (state.sessionRef) args.session_ref = state.sessionRef;
  const r = await callTool("get_artist_brief", args);
  if (!r.ok) {
    listEl.innerHTML = `<div class="banner err"><strong>[${r.error.code}]</strong> ${r.error.message}</div>`;
    return;
  }
  const d = r.data;
  if (d.session_ref) {
    state.sessionRef = d.session_ref;
    updateSessionBadge();
  }

  document.getElementById("brief-heading").textContent = `📋 ${d.artist.official_name} 공식 브리핑`;
  document.getElementById("brief-meta").innerHTML =
    `소스 <b>${r.source_status}</b> · 읽음 제외 <b>${d.seen_excluded}건</b>`;
  document.getElementById("brief-warnings").innerHTML = (r.warnings || [])
    .map(w => `<div class="banner warn">⚠️ ${w}</div>`).join("");

  if (!d.entries.length) {
    listEl.innerHTML = '<div class="empty-state">선택한 기간·필터에 해당하는 항목이 없습니다.<br/>[다가오는 일정] / [최근 30일] 또는 [전체] 필터로 전환해 보세요.</div>';
    return;
  }

  listEl.innerHTML = d.entries.map(e => {
    const c = e.card;
    const kindLabel = KIND_LABELS[c.kind] || c.kind;
    const readBadge = e.read_state === "new"
      ? `<span class="badge live">NEW · r${c.revision}</span>`
      : e.read_state === "changed"
      ? `<span class="badge warn">변경됨 · r${c.revision}</span>`
      : `<span class="badge">읽음 · r${c.revision}</span>`;

    const diffsHtml = (e.changes || []).length
      ? `<div class="banner warn" style="margin:8px 0 0;"><b>변경 내역:</b> ${e.changes.map(ch => `${ch.field}: ${ch.before || "-"} → ${ch.after || "-"}`).join(" / ")}</div>`
      : "";

    const winsHtml = (e.windows || []).map(w => `
      <div class="window-box">
        <div class="window-top">
          <div><strong>${w.provider}</strong> <span style="color:var(--muted);font-size:12px;">(${w.window_type})</span></div>
          ${statusBadge(w.status)}
        </div>
        <div class="window-meta">
          <span>마감: <b>${w.closes.display_local || "미확인"}</b> ${w.closes.timezone_basis === "assumed_local" ? "(현지 추정)" : ""}</span>
          ${w.result.display_local ? `<span>당첨 발표: <b>${w.result.display_local}</b></span>` : ""}
        </div>
        ${w.eligibility ? `<div style="font-size:12px;color:var(--muted);">${w.eligibility}</div>` : ""}
        <div>
          <button class="btn btn-ghost btn-sm" onclick="exportIcs('${c.item_id}', ${c.revision}, 'window_close', '${w.window_id}')">📅 마감 .ics 발급</button>
        </div>
      </div>`).join("");

    return `<article class="event-card kind-${c.kind}">
      <div class="card-top">
        <div class="card-title">${c.title}</div>
        <div class="card-badges">
          ${readBadge}
          <span class="badge">${kindLabel}</span>
          ${statusBadge(c.event_status)}
        </div>
      </div>
      ${diffsHtml}
      <div class="time-grid">
        <div class="time-cell"><label>공지 / 게시 (KST)</label><div>${c.published.display_kst || "원문 미기재"}</div></div>
        <div class="time-cell"><label>입장 (開場)</label><div>${c.doors.display_local || "-"}</div></div>
        <div class="time-cell"><label>시작 / 개연 (開演)</label><div>${c.starts.display_local || "-"}</div></div>
        <div class="time-cell"><label>장소 / 채널</label><div>${c.venue || c.role}</div></div>
      </div>
      ${winsHtml}
      <div class="card-actions">
        <button class="btn btn-ghost btn-sm" onclick="showDetails('${c.item_id}')">🔎 상세 대조</button>
        <button class="btn btn-ghost btn-sm" onclick="markSeen('${c.item_id}', ${c.revision})">✓ 봤어요</button>
        <button class="btn btn-primary btn-sm" onclick="exportIcs('${c.item_id}', ${c.revision}, 'event_start', null)">📅 회차 .ics 발급</button>
        <a class="ext" href="${c.source_urls[0]}" target="_blank">공식 원문 ↗</a>
      </div>
    </article>`;
  }).join("");
}

async function showDetails(itemId) {
  const args = { item_id: itemId };
  if (state.sessionRef) args.session_ref = state.sessionRef;
  const r = await callTool("get_event_details", args);
  const slot = document.getElementById("detail-slot");
  if (!r.ok) {
    slot.innerHTML = `<div class="banner err">[${r.error.code}] ${r.error.message}</div>`;
    return;
  }
  const c = r.data.card;
  const notes = (r.data.notes || []).map(n => `<li>${n}</li>`).join("");
  const links = (c.source_urls || []).map(u => `<div><a href="${u}" target="_blank">${u} ↗</a></div>`).join("");
  slot.innerHTML = `
    <div style="display:grid;gap:10px;">
      <div>
        <div style="font-size:15px;font-weight:800;margin-bottom:6px;">${c.title}</div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <span class="badge accent">판본 r${c.revision}</span>
          ${statusBadge(c.event_status)}
          <span class="badge">검수일 ${c.verified_on || "-"}</span>
        </div>
      </div>
      <div class="time-grid" style="grid-template-columns:1fr 1fr;">
        <div class="time-cell"><label>현지 시각 (${c.starts.tzid || "-"})</label><div>${c.starts.display_local || "미확인"}</div></div>
        <div class="time-cell"><label>한국 시각 (KST)</label><div>${c.starts.display_kst || "미확인"}</div></div>
        <div class="time-cell"><label>입장 (開場)</label><div>${c.doors.display_local || "미확인"}</div></div>
        <div class="time-cell"><label>시간대 근거</label><div>${c.starts.timezone_basis}</div></div>
      </div>
      ${notes ? `<ul class="detail-notes">${notes}</ul>` : ""}
      <div style="font-size:12px;color:var(--muted);display:grid;gap:4px;">
        <div style="font-weight:700;color:var(--text-soft);">공식 근거 링크</div>
        ${links}
      </div>
    </div>`;
}

async function markSeen(itemId, revision) {
  if (!state.sessionRef) return;
  const r = await callTool("mark_items_seen", {
    session_ref: state.sessionRef,
    items: [{ item_id: itemId, revision }],
  });
  const slot = document.getElementById("ics-slot");
  if (r.ok) {
    slot.innerHTML = `<div class="banner ok">
      <strong>✓ 읽음 기록 완료</strong> (<code>${itemId}</code> · r${revision})<br/>
      이제 <b>[같은 세션 재조회]</b>를 누르면 안 본 소식 목록에서 자동 제외됩니다.
    </div>`;
  } else {
    slot.innerHTML = `<div class="banner err">[${r.error.code}] ${r.error.message}</div>`;
  }
}

async function exportIcs(itemId, revision, target, windowId) {
  const args = { item_id: itemId, revision, target };
  if (windowId) args.window_id = windowId;
  const r = await callTool("export_calendar_ics", args);
  const slot = document.getElementById("ics-slot");
  if (!r.ok) {
    slot.innerHTML = `<div class="banner err">
      <strong>🛡️ 캘린더 발급 안전 차단 [${r.error.code}]</strong><br/>
      ${r.error.message}
    </div>`;
    return;
  }
  const u = new URL(r.data.url);
  const dlUrl = `${window.location.origin}${u.pathname}`;
  slot.innerHTML = `<div class="ics-pass">
    <h3>✅ RFC 5545 캘린더 파일 발급 완료</h3>
    <div class="ics-kv">
      <div>고정 UID: <code>${r.data.uid}</code></div>
      <div>UTC 시작: <code>${r.data.starts_at_utc}</code></div>
      <div>링크 만료: <code>${r.data.expires_at}</code></div>
    </div>
    <a class="btn btn-primary btn-sm" href="${dlUrl}" download="oshi-event.ics">📥 oshi-event.ics 다운로드</a>
  </div>`;
}

fetch("/readyz").then(r => r.json()).then(d => {
  const b = document.getElementById("health-badge");
  b.innerHTML = `<span class="dot"></span>정상 가동 · ${d.artists}팀 · ${d.items}건`;
  b.className = "badge live";
}).catch(() => {
  const b = document.getElementById("health-badge");
  b.textContent = "서버 점검 필요";
  b.className = "badge closed";
});
</script>
</body>
</html>
"""
