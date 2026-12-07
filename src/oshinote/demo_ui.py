"""Lightweight interactive demo & inspector UI for local/browser verification of Oshi Note."""

from __future__ import annotations

DEMO_HTML = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>오시노트 (Oshi Note) · 실시간 시연 콘솔</title>
<style>
  :root {
    --bg: #0b0d14;
    --panel: #141826;
    --panel2: #1b2135;
    --border: #2a3352;
    --text: #eef2ff;
    --muted: #9aa6c8;
    --accent: #7c8cff;
    --green: #34d399;
    --amber: #fbbf24;
    --red: #f87171;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Malgun Gothic", sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.5;
  }
  header {
    padding: 20px 24px; border-bottom: 1px solid var(--border);
    background: linear-gradient(135deg, #14192c, #0f1322);
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
  }
  header h1 { margin: 0; font-size: 20px; }
  header p { margin: 4px 0 0; color: var(--muted); font-size: 13px; }
  .pill {
    display: inline-block; padding: 3px 10px; border-radius: 999px; font-size: 12px;
    border: 1px solid var(--border); background: var(--panel2); color: var(--muted);
  }
  .pill.ok { border-color: #1f6f54; color: var(--green); background: #0d2b22; }
  .pill.warn { border-color: #7c5c17; color: var(--amber); background: #2b210b; }
  .pill.err { border-color: #7f2929; color: var(--red); background: #2d1212; }
  main { max-width: 1120px; margin: 0 auto; padding: 20px 24px 60px; display: grid; gap: 18px; }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px; padding: 18px;
  }
  .row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  input, select {
    background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    border-radius: 10px; padding: 10px 12px; font-size: 14px;
  }
  input { flex: 1; min-width: 220px; }
  button {
    background: var(--accent); color: #090c16; font-weight: 700; border: 0;
    border-radius: 10px; padding: 10px 14px; font-size: 13px; cursor: pointer;
  }
  button.secondary { background: var(--panel2); color: var(--text); border: 1px solid var(--border); font-weight: 600; }
  button.small { padding: 6px 10px; font-size: 12px; }
  button:hover { opacity: 0.9; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }
  .chip {
    background: var(--panel2); color: var(--text); border: 1px solid var(--border);
    border-radius: 999px; padding: 5px 12px; font-size: 12px; cursor: pointer;
  }
  .chip:hover { border-color: var(--accent); }
  .entry {
    background: var(--panel2); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px; margin-top: 10px; display: grid; gap: 8px;
  }
  .entry-title { font-weight: 700; font-size: 15px; }
  .meta { font-size: 12px; color: var(--muted); display: flex; flex-wrap: wrap; gap: 10px; }
  a { color: #9db0ff; text-decoration: none; }
  a:hover { text-decoration: underline; }
  .win {
    background: #121728; border: 1px solid var(--border); border-radius: 10px;
    padding: 10px 12px; font-size: 13px; display: grid; gap: 4px;
  }
  pre {
    background: #090b12; border: 1px solid var(--border); border-radius: 10px;
    padding: 12px; font-size: 12px; overflow-x: auto; max-height: 280px; color: #c7d2fe;
  }
  .muted { color: var(--muted); font-size: 13px; }
  .warn-box {
    background: #241b0a; border: 1px solid #6b4e16; color: var(--amber);
    border-radius: 10px; padding: 10px 12px; font-size: 13px; margin-top: 10px;
  }
  .ok-box {
    background: #0d2b22; border: 1px solid #1f6f54; color: var(--green);
    border-radius: 10px; padding: 10px 12px; font-size: 13px; margin-top: 10px;
  }
  .err-box {
    background: #2d1212; border: 1px solid #7f2929; color: var(--red);
    border-radius: 10px; padding: 10px 12px; font-size: 13px; margin-top: 10px;
  }
</style>
</head>
<body>
<header>
  <div>
    <h1>🎵 오시노트 (Oshi Note) · 실물 테스트 콘솔</h1>
    <p>한국어 별명 정규화 · 일본 공식 공지/실시간 YouTube/스토어 피드 · 읽음/변경 추적 · RFC 5545 .ics 캘린더</p>
  </div>
  <div class="row">
    <span id="health-pill" class="pill">상태 확인 중...</span>
    <span class="pill">MCP: <code>POST /mcp</code></span>
    <span id="session-pill" class="pill">세션: 미발급</span>
  </div>
</header>

<main>
  <section class="card">
    <div class="row">
      <input id="query-input" placeholder="아티스트 이름·별명 입력 (예: 수염단, 바운디, 백넘버, 백넘버 밴드, YOASOBI)" value="수염단" />
      <select id="period-select">
        <option value="upcoming">다가오는 일정 (upcoming · 1년)</option>
        <option value="week">이번 주 (week · 7일)</option>
        <option value="recent" selected>최근 30일 (recent · 실시간 피드 포함)</option>
      </select>
      <select id="filter-select">
        <option value="unseen" selected>안 본 소식만 (unseen)</option>
        <option value="all">전체 보기 (all)</option>
      </select>
      <button onclick="runResolveAndBrief()">검색 + 브리핑</button>
      <button class="secondary" onclick="resetSession()">새 세션 시작</button>
    </div>
    <div class="chips">
      <span class="muted" style="align-self:center;">빠른 시연:</span>
      <button class="chip" onclick="quickSearch('수염단', 'recent')">히게단 (수염단 · 실시간 스토어/캠페인)</button>
      <button class="chip" onclick="quickSearch('바운디', 'upcoming')">바운디 (치바 닫힌 추첨 vs 2027 공연 ICS)</button>
      <button class="chip" onclick="quickSearch('백넘버', 'upcoming')">백넘버 단독 (동명이인 확인)</button>
      <button class="chip" onclick="quickSearch('잡지 백넘버', 'upcoming')">잡지 백넘버 (비음악 차단)</button>
      <button class="chip" onclick="quickSearch('백넘버 밴드', 'upcoming')">백넘버 밴드 (도쿄 팝업 & FC 추첨)</button>
      <button class="chip" onclick="quickSearch('YOASOBI', 'recent')">YOASOBI (범용 Wikidata+YouTube)</button>
    </div>
    <div id="resolve-area" style="margin-top:12px;"></div>
  </section>

  <section class="card">
    <div class="row" style="justify-content:space-between;">
      <h2 style="margin:0; font-size:16px;">📋 공식 브리핑 결과</h2>
      <div class="row">
        <button class="secondary small" onclick="refreshBrief()">같은 세션으로 다시 조회 (읽음 제외 확인)</button>
      </div>
    </div>
    <div id="brief-area" class="muted" style="margin-top:10px;">위에서 아티스트를 검색하거나 빠른 시연 버튼을 눌러보세요.</div>
  </section>

  <section class="card">
    <h2 style="margin:0 0 8px; font-size:16px;">🔎 회차 상세 &amp; .ics 캘린더 발급 결과</h2>
    <div id="detail-area" class="muted">브리핑 카드에서 [상세 보기] 또는 [ICS 발급]을 눌러보세요.</div>
  </section>

  <section class="card">
    <h2 style="margin:0 0 8px; font-size:16px;">🧪 마지막 MCP 도구 원시 JSON 응답</h2>
    <pre id="raw-json">{}</pre>
  </section>
</main>

<script>
let currentArtistId = null;
let currentSessionRef = null;

async function callTool(name, args) {
  const res = await fetch(`/demo/call/${name}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(args),
  });
  const data = await res.json();
  document.getElementById("raw-json").textContent = JSON.stringify(data, null, 2);
  return data;
}

function updateSessionBadge() {
  const el = document.getElementById("session-pill");
  el.textContent = currentSessionRef ? `세션: ${currentSessionRef.slice(0, 8)}… (유지 중)` : "세션: 미발급";
  el.className = currentSessionRef ? "pill ok" : "pill";
}

function resetSession() {
  currentSessionRef = null;
  updateSessionBadge();
  document.getElementById("detail-area").innerHTML = '<div class="ok-box">새 세션을 시작했습니다. 이전 읽음 기록과 완전히 격리됩니다.</div>';
}

function quickSearch(query, period) {
  document.getElementById("query-input").value = query;
  document.getElementById("period-select").value = period;
  runResolveAndBrief();
}

async function runResolveAndBrief() {
  const query = document.getElementById("query-input").value.trim();
  if (!query) return;
  const resolveEl = document.getElementById("resolve-area");
  resolveEl.innerHTML = '<span class="muted">resolve_artist 호출 중...</span>';
  const r = await callTool("resolve_artist", { query });
  if (!r.ok) {
    resolveEl.innerHTML = `<div class="err-box">[${r.error.code}] ${r.error.message}</div>`;
    return;
  }
  const d = r.data;
  if (d.resolution === "matched") {
    currentArtistId = d.artist.artist_id;
    resolveEl.innerHTML = `<div class="ok-box">
      <strong>매칭 완료:</strong> ${d.artist.official_name}
      (${d.artist.label_ko || "-"} · ID: <code>${d.artist.artist_id}</code> · QID: <code>${d.artist.qid || "-"}</code> · 범위: <b>${d.artist.coverage}</b>)
      ${d.artist.official_url ? ` · <a href="${d.artist.official_url}" target="_blank">공식 사이트 ↗</a>` : ""}
    </div>`;
    await refreshBrief();
  } else if (d.resolution === "ambiguous") {
    currentArtistId = null;
    const btns = d.candidates.map(c =>
      `<button class="small" onclick="selectCandidate('${c.artist_id}', '${c.official_name.replace(/'/g, "")}')">${c.official_name} (${c.label_ko || c.artist_id}) 선택</button>`
    ).join(" ");
    resolveEl.innerHTML = `<div class="warn-box"><strong>확인 필요 (ambiguous):</strong> ${d.question}<div class="row" style="margin-top:8px;">${btns}</div></div>`;
    document.getElementById("brief-area").innerHTML = '<span class="muted">후보를 선택하면 브리핑을 조회합니다.</span>';
  } else {
    currentArtistId = null;
    resolveEl.innerHTML = `<div class="warn-box"><strong>${d.resolution}:</strong> ${d.question || "일치하는 아티스트를 찾지 못했습니다."}</div>`;
    document.getElementById("brief-area").innerHTML = '<span class="muted">조회 대상이 없습니다.</span>';
  }
}

async function selectCandidate(artistId, name) {
  currentArtistId = artistId;
  await callTool("resolve_artist", { query: name, selected_artist_id: artistId });
  document.getElementById("resolve-area").innerHTML = `<div class="ok-box"><strong>후보 확정:</strong> ${name} (<code>${artistId}</code>)</div>`;
  await refreshBrief();
}

async function refreshBrief() {
  if (!currentArtistId) return;
  const briefEl = document.getElementById("brief-area");
  briefEl.innerHTML = '<span class="muted">공식 피드·검수 데이터 조회 중...</span>';
  const args = {
    artist_id: currentArtistId,
    period: document.getElementById("period-select").value,
    filter: document.getElementById("filter-select").value,
    limit: 10,
  };
  if (currentSessionRef) args.session_ref = currentSessionRef;
  const r = await callTool("get_artist_brief", args);
  if (!r.ok) {
    briefEl.innerHTML = `<div class="err-box">[${r.error.code}] ${r.error.message}</div>`;
    return;
  }
  const d = r.data;
  if (d.session_ref) {
    currentSessionRef = d.session_ref;
    updateSessionBadge();
  }
  const warnHtml = (r.warnings || []).map(w => `<div class="warn-box">⚠️ ${w}</div>`).join("");
  const summary = `<div class="meta" style="margin-bottom:8px;">
    <span>아티스트: <b>${d.artist.official_name}</b></span>
    <span>소스 상태: <b>${r.source_status}</b></span>
    <span>조회 시각: <code>${d.as_of}</code></span>
    <span>읽음 제외: <b>${d.seen_excluded}건</b></span>
  </div>`;

  if (!d.entries.length) {
    briefEl.innerHTML = summary + warnHtml + '<div class="ok-box">해당 기간에 표시할 새 항목이 없습니다. (기간을 upcoming/recent로 바꾸거나 필터를 all로 전환해 보세요.)</div>';
    return;
  }

  const cards = d.entries.map(e => {
    const c = e.card;
    const badgeClass = e.read_state === "new" ? "ok" : (e.read_state === "changed" ? "warn" : "");
    const winsHtml = (e.windows || []).map(w => `
      <div class="win">
        <div><b>${w.provider}</b> (${w.window_type}) · 상태: <span class="pill ${w.status === 'in_window' ? 'ok' : (w.status === 'closed' ? 'err' : 'warn')}">${w.status}</span></div>
        <div class="meta">
          <span>마감: ${w.closes.display_local || "미확인"} (${w.closes.timezone_basis})</span>
          <span>당첨: ${w.result.display_local || "미확인"}</span>
        </div>
        <div class="row" style="margin-top:4px;">
          <button class="secondary small" onclick="exportIcs('${c.item_id}', ${c.revision}, 'window_close', '${w.window_id}')">마감 .ics 발급 시도</button>
        </div>
      </div>`).join("");

    return `<div class="entry">
      <div class="row" style="justify-content:space-between;">
        <div class="entry-title">${c.title}</div>
        <div class="row">
          <span class="pill ${badgeClass}">${e.read_state} · r${c.revision}</span>
          <span class="pill">${c.kind} · ${c.role}</span>
          <span class="pill">${c.source_status}</span>
        </div>
      </div>
      <div class="meta">
        <span>공지/게시: ${c.published.display_kst || "-"}</span>
        <span>입장: ${c.doors.display_local || "-"}</span>
        <span>시작/개연: ${c.starts.display_local || "-"}</span>
        <span>장소: ${c.venue || "-"}</span>
        <span>행사 상태: <b>${c.event_status}</b></span>
      </div>
      ${winsHtml}
      <div class="row">
        <button class="secondary small" onclick="showDetails('${c.item_id}')">상세 보기</button>
        <button class="small" onclick="markSeen('${c.item_id}', ${c.revision})">봤어요 (읽음 처리)</button>
        <button class="secondary small" onclick="exportIcs('${c.item_id}', ${c.revision}, 'event_start', null)">회차 시작 .ics 발급</button>
        <a href="${c.source_urls[0]}" target="_blank" style="font-size:12px;">공식 원문 ↗</a>
      </div>
    </div>`;
  }).join("");

  briefEl.innerHTML = summary + warnHtml + cards;
}

async function showDetails(itemId) {
  const args = { item_id: itemId };
  if (currentSessionRef) args.session_ref = currentSessionRef;
  const r = await callTool("get_event_details", args);
  const el = document.getElementById("detail-area");
  if (!r.ok) {
    el.innerHTML = `<div class="err-box">[${r.error.code}] ${r.error.message}</div>`;
    return;
  }
  const c = r.data.card;
  const notes = (r.data.notes || []).map(n => `<li>${n}</li>`).join("");
  el.innerHTML = `<div class="entry">
    <div class="entry-title">${c.title} (r${c.revision})</div>
    <div class="meta">
      <span>입장: ${c.doors.display_local || "미확인"}</span>
      <span>개연: ${c.starts.display_local || "미확인"} / KST: ${c.starts.display_kst || "미확인"}</span>
      <span>장소: ${c.venue || "미확인"}</span>
      <span>최종 검수일: ${c.verified_on || "-"}</span>
    </div>
    <ul>${notes}</ul>
    <div class="meta">공식 출처: ${c.source_urls.map(u => `<a href="${u}" target="_blank">${u}</a>`).join(" · ")}</div>
  </div>`;
}

async function markSeen(itemId, revision) {
  if (!currentSessionRef) return;
  const r = await callTool("mark_items_seen", {
    session_ref: currentSessionRef,
    items: [{ item_id: itemId, revision }],
  });
  const el = document.getElementById("detail-area");
  if (r.ok) {
    el.innerHTML = `<div class="ok-box">읽음 처리 완료: <code>${itemId}</code> (r${revision}). 이제 [같은 세션으로 다시 조회]를 누르면 안 본 소식 목록에서 제외됩니다!</div>`;
  } else {
    el.innerHTML = `<div class="err-box">[${r.error.code}] ${r.error.message}</div>`;
  }
}

async function exportIcs(itemId, revision, target, windowId) {
  const args = { item_id: itemId, revision, target };
  if (windowId) args.window_id = windowId;
  const r = await callTool("export_calendar_ics", args);
  const el = document.getElementById("detail-area");
  if (!r.ok) {
    el.innerHTML = `<div class="err-box"><strong>캘린더 발급 차단 [${r.error.code}]:</strong> ${r.error.message}</div>`;
    return;
  }
  const u = new URL(r.data.url);
  const localDownload = `${window.location.origin}${u.pathname}`;
  el.innerHTML = `<div class="ok-box">
    <strong>✅ .ics 캘린더 발급 완료!</strong><br/>
    UID: <code>${r.data.uid}</code> · UTC 시작: <code>${r.data.starts_at_utc}</code><br/>
    <a href="${localDownload}" download="oshi-event.ics" style="display:inline-block;margin-top:6px;font-weight:700;">📥 oshi-event.ics 파일 바로 다운로드</a>
  </div>`;
}

fetch("/readyz").then(r => r.json()).then(d => {
  const p = document.getElementById("health-pill");
  p.textContent = `서버 정상 · 아티스트 ${d.artists}팀 · 항목 ${d.items}건`;
  p.className = "pill ok";
}).catch(() => {
  const p = document.getElementById("health-pill");
  p.textContent = "서버 점검 필요";
  p.className = "pill err";
});
</script>
</body>
</html>
"""
