"""Luxury editorial web UI for Oshi Note (Gentle Monster x A24 split hero -> Aesop ivory archive)."""

from __future__ import annotations

DEMO_HTML = """<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>STAND BY YOU · 스탠바이유 — J-POP Editorial Schedule Archive</title>
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;1,400&family=Noto+Serif+KR:wght@400;500;600&display=swap" />
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.min.css" />
<style>
  :root {
    --obsidian: #0b0b0a;
    --ivory: #f5f2eb;
    --linen: #ece7dc;
    --paper: #faf8f3;
    --ink: #1e1e1c;
    --ink-soft: #4a4740;
    --stone: #7b766c;
    --hairline: #d8d2c5;
    --hairline-dark: rgba(255, 255, 255, 0.16);
    --forest: #21533a;
    --rust: #9a3f30;
    --ochre: #8b6320;
    --slate: #2b3a4f;
    --serif: "Cormorant Garamond", "Noto Serif KR", Georgia, serif;
    --sans: "Pretendard", -apple-system, BlinkMacSystemFont, "Apple SD Gothic Neo", "Malgun Gothic", sans-serif;
    --ease-lux: cubic-bezier(0.16, 1, 0.3, 1);
  }

  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; min-height: 100%; }
  body {
    font-family: var(--sans);
    background: var(--obsidian);
    color: var(--ink);
    line-height: 1.6;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }
  body.mode-archive { background: var(--ivory); }

  /* =========================================================
     VIEW 1: GENTLE MONSTER x A24 3-COLUMN SPLIT HERO (100vh)
     ========================================================= */
  .landing-view {
    position: relative;
    width: 100vw;
    height: 100vh;
    overflow: hidden;
    background: var(--obsidian);
    color: #f3f1eb;
    display: flex;
    flex-direction: column;
  }
  body.mode-archive .landing-view { display: none; }

  .landing-nav {
    position: fixed;
    top: 0; left: 0; right: 0;
    z-index: 20;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 22px 34px;
    background: linear-gradient(180deg, rgba(11,11,10,0.72) 0%, rgba(11,11,10,0) 100%);
    pointer-events: none;
  }
  .landing-nav > * { pointer-events: auto; }
  .wordmark {
    font-size: 12px;
    font-weight: 600;
    letter-spacing: 0.28em;
    text-transform: uppercase;
    color: #f5f2eb;
    text-decoration: none;
    cursor: pointer;
  }
  .landing-issue {
    font-size: 11px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    color: rgba(245, 242, 235, 0.66);
  }
  .landing-links {
    display: flex;
    align-items: center;
    gap: 22px;
  }
  .ghost-link {
    background: none;
    border: 0;
    padding: 0;
    color: rgba(245, 242, 235, 0.85);
    font-family: var(--sans);
    font-size: 12px;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    cursor: pointer;
    position: relative;
    transition: opacity 0.2s;
  }
  .ghost-link::after {
    content: "";
    position: absolute;
    left: 0; right: 0; bottom: -4px;
    height: 1px;
    background: currentColor;
    transform: scaleX(0);
    transform-origin: left;
    transition: transform 0.35s var(--ease-lux);
  }
  .ghost-link:hover::after { transform: scaleX(1); }

  .split-stage {
    display: flex;
    width: 100%;
    height: 100%;
  }
  .split-col {
    position: relative;
    flex: 1;
    height: 100%;
    overflow: hidden;
    cursor: pointer;
    border: 0;
    padding: 0;
    background: #111;
    color: inherit;
    text-align: left;
    border-right: 1px solid var(--hairline-dark);
    transition: flex 0.72s var(--ease-lux), opacity 0.55s var(--ease-lux);
    outline: none;
  }
  .split-col:last-child { border-right: 0; }

  .split-bg {
    position: absolute;
    inset: 0;
    background-size: cover;
    background-position: center;
    filter: grayscale(86%) brightness(0.50) contrast(1.06);
    transform: scale(1.0);
    transition: filter 0.72s var(--ease-lux), transform 0.9s var(--ease-lux);
  }
  .split-veil {
    position: absolute;
    inset: 0;
    background: linear-gradient(
      180deg,
      rgba(11, 11, 10, 0.30) 0%,
      rgba(11, 11, 10, 0.08) 46%,
      rgba(11, 11, 10, 0.82) 100%
    );
    transition: opacity 0.55s var(--ease-lux);
  }

  /* Hover / Focus dramatic vivid focus transition */
  .split-stage:hover .split-col,
  .split-stage:focus-within .split-col {
    flex: 0.76;
  }
  .split-stage:hover .split-col .split-bg,
  .split-stage:focus-within .split-col .split-bg {
    filter: grayscale(94%) brightness(0.32) contrast(1.04);
  }

  .split-stage .split-col:hover,
  .split-stage .split-col:focus-visible {
    flex: 1.88;
  }
  .split-stage .split-col:hover .split-bg,
  .split-stage .split-col:focus-visible .split-bg {
    filter: grayscale(0%) brightness(0.96) contrast(1.08) saturate(1.12);
    transform: scale(1.045);
  }
  .split-stage .split-col:hover .split-veil,
  .split-stage .split-col:focus-visible .split-veil {
    background: linear-gradient(
      180deg,
      rgba(11, 11, 10, 0.22) 0%,
      rgba(11, 11, 10, 0.0) 50%,
      rgba(11, 11, 10, 0.72) 100%
    );
  }

  .split-caption {
    position: absolute;
    left: 34px;
    right: 34px;
    bottom: 42px;
    z-index: 4;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .split-num {
    font-size: 11px;
    letter-spacing: 0.24em;
    color: rgba(245, 242, 235, 0.65);
  }
  .split-name {
    font-family: var(--serif);
    font-size: clamp(32px, 3.4vw, 54px);
    font-weight: 400;
    line-height: 1.04;
    letter-spacing: 0.02em;
    color: #fbf9f4;
  }
  .split-sub {
    font-size: 12.5px;
    color: rgba(245, 242, 235, 0.74);
    letter-spacing: 0.06em;
  }
  .split-reveal {
    margin-top: 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding-top: 14px;
    border-top: 1px solid rgba(255, 255, 255, 0.26);
    opacity: 0;
    transform: translateY(10px);
    transition: opacity 0.45s var(--ease-lux), transform 0.55s var(--ease-lux);
  }
  .split-col:hover .split-reveal,
  .split-col:focus-visible .split-reveal {
    opacity: 1;
    transform: translateY(0);
  }
  .split-tag {
    font-size: 10.5px;
    letter-spacing: 0.16em;
    color: rgba(245, 242, 235, 0.8);
    text-transform: uppercase;
  }
  .split-enter {
    font-size: 11px;
    letter-spacing: 0.2em;
    text-transform: uppercase;
    white-space: nowrap;
    color: #fff;
  }

  @media (max-width: 860px) {
    .landing-view { height: auto; min-height: 100vh; }
    .landing-nav { position: sticky; background: var(--obsidian); padding: 16px 20px; }
    .landing-issue { display: none; }
    .split-stage { flex-direction: column; height: auto; }
    .split-col { min-height: 36vh; border-right: 0; border-bottom: 1px solid var(--hairline-dark); }
    .split-reveal { opacity: 1; transform: none; }
  }
  @media (prefers-reduced-motion: reduce) {
    .split-col, .split-bg, .split-reveal { transition: none !important; }
  }

  /* =========================================================
     VIEW 2: AESOP WARM IVORY EDITORIAL ARCHIVE & CATALOG
     ========================================================= */
  .archive-view {
    display: none;
    min-height: 100vh;
    background: var(--ivory);
    color: var(--ink);
  }
  body.mode-archive .archive-view { display: block; }

  .archive-nav {
    position: sticky;
    top: 0;
    z-index: 30;
    background: rgba(245, 242, 235, 0.92);
    backdrop-filter: blur(12px);
    border-bottom: 1px solid var(--hairline);
  }
  .archive-nav-inner {
    max-width: 1320px;
    margin: 0 auto;
    padding: 0 32px;
    height: 64px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
  }
  .nav-group { display: flex; align-items: center; gap: 22px; flex-wrap: wrap; }
  .nav-btn {
    background: none;
    border: 0;
    padding: 6px 0;
    font-family: var(--sans);
    font-size: 12.5px;
    font-weight: 500;
    color: var(--stone);
    letter-spacing: 0.04em;
    cursor: pointer;
    position: relative;
    transition: color 0.18s;
  }
  .nav-btn:hover, .nav-btn.active { color: var(--ink); }
  .nav-btn.active::after {
    content: "";
    position: absolute;
    left: 0; right: 0; bottom: -2px;
    height: 1px;
    background: var(--ink);
  }
  .nav-brand {
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.24em;
    text-transform: uppercase;
    color: var(--ink);
    background: none;
    border: 0;
    cursor: pointer;
  }

  .archive-container {
    max-width: 1320px;
    margin: 0 auto;
    padding: 48px 32px 96px;
  }

  /* Editorial Masthead */
  .masthead {
    display: grid;
    grid-template-columns: minmax(0, 1.25fr) minmax(260px, 0.75fr);
    gap: 48px;
    align-items: end;
    padding-bottom: 42px;
    border-bottom: 1px solid var(--ink);
  }
  @media (max-width: 900px) {
    .masthead { grid-template-columns: 1fr; gap: 24px; }
    .archive-nav-inner { padding: 0 18px; }
    .archive-container { padding: 28px 18px 72px; }
  }
  .eyebrow {
    font-size: 11px;
    letter-spacing: 0.22em;
    text-transform: uppercase;
    color: var(--stone);
    margin-bottom: 12px;
  }
  .masthead h1 {
    font-family: var(--serif);
    font-size: clamp(38px, 4.5vw, 62px);
    font-weight: 400;
    line-height: 1.05;
    margin: 0 0 12px;
    letter-spacing: -0.01em;
    color: var(--ink);
  }
  .masthead-sub {
    font-size: 14px;
    color: var(--ink-soft);
    max-width: 600px;
    margin: 0 0 24px;
  }
  .masthead-meta {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 18px;
    font-size: 12px;
    color: var(--stone);
  }
  .masthead-meta a { color: var(--ink); text-decoration: underline; text-underline-offset: 4px; }

  .masthead-visual {
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .masthead-photo {
    width: 100%;
    aspect-ratio: 16 / 10;
    background-size: cover;
    background-position: center;
    border: 1px solid var(--hairline);
  }
  .photo-caption {
    font-size: 11px;
    color: var(--stone);
    letter-spacing: 0.03em;
  }

  /* Filter Toolbar (Aesop understated line) */
  .toolbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 16px;
    padding: 18px 0;
    border-bottom: 1px solid var(--hairline);
    margin-bottom: 36px;
  }
  .filter-links {
    display: flex;
    align-items: center;
    gap: 18px;
    flex-wrap: wrap;
  }
  .f-link {
    background: none;
    border: 0;
    padding: 4px 0;
    font-size: 13px;
    color: var(--stone);
    cursor: pointer;
    border-bottom: 1px solid transparent;
    transition: all 0.15s;
  }
  .f-link.active, .f-link:hover { color: var(--ink); }
  .f-link.active { border-bottom-color: var(--ink); font-weight: 600; }
  .divider-dot { color: var(--hairline); }

  .editorial-btn {
    background: transparent;
    color: var(--ink);
    border: 1px solid var(--ink);
    padding: 9px 16px;
    font-family: var(--sans);
    font-size: 12px;
    font-weight: 500;
    letter-spacing: 0.06em;
    cursor: pointer;
    transition: background 0.18s, color 0.18s;
    text-decoration: none;
    display: inline-flex;
    align-items: center;
    gap: 6px;
  }
  .editorial-btn:hover { background: var(--ink); color: var(--ivory); }
  .editorial-btn.subtle { border-color: var(--hairline); color: var(--ink-soft); }
  .editorial-btn.subtle:hover { border-color: var(--ink); background: transparent; color: var(--ink); }
  .editorial-btn.filled { background: var(--ink); color: var(--ivory); }
  .editorial-btn.filled:hover { background: #34332f; }

  /* Notice / Warning Strip */
  .notice-strip {
    padding: 14px 18px;
    margin-bottom: 24px;
    border-left: 2px solid var(--ochre);
    background: var(--linen);
    font-size: 13px;
    color: var(--ink-soft);
  }
  .notice-strip.ok { border-left-color: var(--forest); }
  .notice-strip.err { border-left-color: var(--rust); color: var(--rust); }

  /* 5-Tier Action Sections */
  .tier-section { margin-bottom: 52px; }
  .tier-head {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 12px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--ink);
    margin-bottom: 0;
  }
  .tier-head h2 {
    margin: 0;
    font-family: var(--serif);
    font-size: 24px;
    font-weight: 500;
    letter-spacing: -0.01em;
  }
  .tier-head span {
    font-size: 11.5px;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--stone);
  }

  /* Aesop Catalog Row (Schedule / Concert / Popup / Broadcast) with Curated Poster Thumb */
  .catalog-row {
    display: grid;
    grid-template-columns: 230px minmax(0, 1fr) 225px;
    gap: 28px;
    padding: 28px 0;
    border-bottom: 1px solid var(--hairline);
    align-items: start;
  }
  @media (max-width: 960px) {
    .catalog-row { grid-template-columns: 1fr; gap: 16px; }
  }
  .row-left { display: flex; flex-direction: column; gap: 10px; }
  .row-date { font-size: 12.5px; font-weight: 600; color: var(--ink); }
  .row-artist-tag {
    font-size: 10.5px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--stone);
  }

  /* Editorial Visual Thumbnail Frames */
  .thumb-frame {
    position: relative;
    display: block;
    width: 100%;
    aspect-ratio: 4 / 3;
    overflow: hidden;
    border: 1px solid var(--hairline);
    background: #171715;
    cursor: pointer;
    padding: 0;
    text-align: left;
  }
  .thumb-frame.wide {
    aspect-ratio: 16 / 9;
    margin-bottom: 14px;
  }
  .thumb-frame img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    filter: grayscale(28%) contrast(1.04) brightness(0.88);
    transform: scale(1.0);
    transition: filter 0.55s var(--ease-lux), transform 0.75s var(--ease-lux);
  }
  .thumb-frame:hover img {
    filter: grayscale(0%) contrast(1.06) brightness(1.0);
    transform: scale(1.05);
  }
  .thumb-veil {
    position: absolute;
    inset: 0;
    background: linear-gradient(180deg, rgba(14,14,12,0.34) 0%, rgba(14,14,12,0.04) 48%, rgba(14,14,12,0.74) 100%);
    pointer-events: none;
  }
  .thumb-kicker {
    position: absolute;
    top: 10px;
    left: 12px;
    font-size: 9.5px;
    font-weight: 600;
    letter-spacing: 0.18em;
    text-transform: uppercase;
    color: rgba(245, 242, 235, 0.92);
    background: rgba(11, 11, 10, 0.52);
    padding: 3px 7px;
    backdrop-filter: blur(4px);
  }
  .thumb-stamp {
    position: absolute;
    left: 12px;
    bottom: 10px;
    right: 44px;
    font-family: var(--serif);
    font-size: 19px;
    font-weight: 500;
    letter-spacing: 0.04em;
    color: #fbf9f4;
    line-height: 1.1;
  }
  .thumb-play {
    position: absolute;
    right: 12px;
    bottom: 10px;
    width: 30px;
    height: 30px;
    border: 1px solid rgba(255, 255, 255, 0.72);
    background: rgba(11, 11, 10, 0.52);
    color: #fff;
    display: grid;
    place-items: center;
    font-size: 11px;
    transition: background 0.2s, transform 0.2s;
  }
  .thumb-frame:hover .thumb-play {
    background: #fff;
    color: #0b0b0a;
    transform: scale(1.06);
  }
  .sheet-media-box {
    width: 100%;
    aspect-ratio: 16 / 9;
    border: 1px solid var(--hairline);
    background: #141413;
    overflow: hidden;
  }
  .sheet-media-box iframe,
  .sheet-media-box img {
    width: 100%;
    height: 100%;
    border: 0;
    object-fit: cover;
    display: block;
  }

  .status-tag {
    display: inline-block;
    width: fit-content;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    padding: 2px 8px;
    border: 1px solid var(--hairline);
    color: var(--ink-soft);
  }
  .status-tag.live { border-color: var(--forest); color: var(--forest); }
  .status-tag.closed { border-color: var(--rust); color: var(--rust); }
  .status-tag.warn { border-color: var(--ochre); color: var(--ochre); }
  .status-tag.scheduled { border-color: var(--slate); color: var(--slate); }

  .row-title {
    font-family: var(--serif);
    font-size: 21px;
    font-weight: 500;
    line-height: 1.32;
    margin: 0 0 10px;
    color: var(--ink);
  }
  .fact-strip {
    display: flex;
    flex-wrap: wrap;
    gap: 18px;
    font-size: 12.5px;
    color: var(--ink-soft);
    margin-bottom: 10px;
  }
  .fact-strip span b { color: var(--ink); font-weight: 600; margin-left: 4px; }

  .ticket-inline {
    margin-top: 12px;
    padding: 12px 14px;
    background: var(--paper);
    border: 1px solid var(--hairline);
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    font-size: 12.5px;
  }

  .row-actions {
    display: flex;
    flex-direction: column;
    gap: 8px;
    align-items: stretch;
  }
  .row-actions .editorial-btn { justify-content: space-between; }

  /* Aesop Boutique Product / Video Grid (2-column spacious) */
  .media-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    border-bottom: 1px solid var(--hairline);
  }
  @media (max-width: 820px) { .media-grid { grid-template-columns: 1fr; } }
  .media-card {
    padding: 28px 26px 26px 0;
    border-bottom: 1px solid var(--hairline);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 14px;
  }
  .media-card:nth-child(even) {
    padding-left: 28px;
    padding-right: 0;
    border-left: 1px solid var(--hairline);
  }
  @media (max-width: 820px) {
    .media-card, .media-card:nth-child(even) { padding: 22px 0; border-left: 0; }
  }
  .media-card h3 {
    margin: 6px 0 4px;
    font-family: var(--serif);
    font-size: 19px;
    font-weight: 500;
    line-height: 1.38;
  }
  .media-meta { font-size: 12px; color: var(--stone); display: flex; gap: 10px; flex-wrap: wrap; }
  .media-links { display: flex; gap: 14px; align-items: center; flex-wrap: wrap; font-size: 12px; }
  .text-action {
    background: none; border: 0; padding: 0; cursor: pointer;
    font-size: 12px; font-weight: 600; color: var(--ink);
    text-decoration: underline; text-underline-offset: 4px;
  }
  .text-action.muted { color: var(--stone); font-weight: 500; }

  /* =========================================================
     RIGHT SLIDE-OVER SHEET (Feature 3 JP-KR Diff + Feature 4 Travel + ICS)
     ========================================================= */
  .sheet-backdrop {
    position: fixed; inset: 0; z-index: 50;
    background: rgba(18, 17, 15, 0.46);
    display: none;
    justify-content: flex-end;
  }
  .sheet-backdrop.open { display: flex; }
  .sheet {
    width: min(560px, 100vw);
    height: 100vh;
    overflow-y: auto;
    background: var(--ivory);
    color: var(--ink);
    border-left: 1px solid var(--ink);
    padding: 32px 30px 60px;
    display: flex;
    flex-direction: column;
    gap: 24px;
  }
  .sheet-top {
    display: flex; align-items: center; justify-content: space-between;
    padding-bottom: 14px; border-bottom: 1px solid var(--ink);
  }
  .sheet h3 { font-family: var(--serif); font-size: 26px; font-weight: 500; margin: 0; line-height: 1.25; }
  .sheet-sec-title {
    font-size: 11px; letter-spacing: 0.2em; text-transform: uppercase;
    color: var(--stone); margin-bottom: 10px; padding-bottom: 6px;
    border-bottom: 1px solid var(--hairline);
  }
  .pair-table { display: grid; gap: 12px; }
  .pair-item {
    background: var(--paper); border: 1px solid var(--hairline);
    padding: 12px 14px; display: grid; gap: 6px; font-size: 13px;
  }
  .pair-label { font-size: 11px; letter-spacing: 0.1em; color: var(--stone); text-transform: uppercase; }
  .pair-ja { font-size: 12.5px; color: var(--ink-soft); border-left: 2px solid var(--hairline); padding-left: 10px; }
  .pair-ko { font-size: 13.5px; font-weight: 600; color: var(--ink); }

  .travel-card {
    background: var(--linen); border: 1px solid var(--hairline);
    padding: 16px; display: grid; gap: 8px; font-size: 13px;
  }
  .travel-row { display: flex; justify-content: space-between; gap: 12px; border-bottom: 1px solid rgba(0,0,0,0.06); padding-bottom: 6px; }
  .travel-row:last-child { border-bottom: 0; padding-bottom: 0; }
  .travel-row span:first-child { color: var(--stone); white-space: nowrap; }
  .travel-row span:last-child { color: var(--ink); font-weight: 500; text-align: right; }

  .ics-ticket {
    background: var(--paper); border: 1px solid var(--forest);
    padding: 18px; display: grid; gap: 10px;
  }
  .ics-ticket.blocked { border-color: var(--rust); }

  /* =========================================================
     FEATURE 5: MINIMAL CMD+K COMMAND MODAL + JSON INSPECTOR
     ========================================================= */
  .modal-backdrop {
    position: fixed; inset: 0; z-index: 60;
    background: rgba(11, 11, 10, 0.56);
    backdrop-filter: blur(6px);
    display: none;
    align-items: flex-start;
    justify-content: center;
    padding-top: 12vh;
  }
  .modal-backdrop.open { display: flex; }
  .cmd-modal {
    width: min(620px, 92vw);
    background: var(--ivory);
    color: var(--ink);
    border: 1px solid var(--ink);
    padding: 24px;
    box-shadow: 0 30px 70px rgba(0, 0, 0, 0.35);
  }
  .cmd-input-row {
    display: flex; gap: 10px; border-bottom: 1px solid var(--ink); padding-bottom: 12px;
  }
  .cmd-input-row input {
    flex: 1; border: 0; background: transparent; font-family: var(--sans);
    font-size: 16px; color: var(--ink); outline: none;
  }
  .cmd-presets {
    display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px;
  }
  .cmd-result { margin-top: 16px; }

  pre.json-box {
    margin: 0; background: #141413; color: #e5e1d8;
    padding: 16px; font-size: 11.5px; overflow: auto; max-height: 60vh; line-height: 1.5;
  }
  .empty-editorial {
    padding: 56px 20px; text-align: center;
    color: var(--stone); font-size: 14px;
    border-bottom: 1px solid var(--hairline);
  }
</style>
</head>
<body>

<!-- ==================== VIEW 1: 3-COLUMN SPLIT HERO ==================== -->
<section class="landing-view" id="landing-view">
  <header class="landing-nav">
    <span class="wordmark" onclick="goLanding()">STAND BY YOU</span>
    <span class="landing-issue">TOKYO — SEOUL · J-POP OFFICIAL SCHEDULE ARCHIVE</span>
    <div class="landing-links">
      <button class="ghost-link" onclick="openDigest()">3팀 통합 브리핑</button>
      <button class="ghost-link" onclick="openCmdModal()">검색 ⌘K</button>
    </div>
  </header>

  <div class="split-stage" id="split-stage">
    <!-- Populated from /demo/meta -->
  </div>
</section>

<!-- ==================== VIEW 2: AESOP IVORY ARCHIVE ==================== -->
<div class="archive-view" id="archive-view">
  <header class="archive-nav">
    <div class="archive-nav-inner">
      <div class="nav-group">
        <button class="nav-brand" onclick="goLanding()">← STAND BY YOU</button>
        <span class="divider-dot">|</span>
        <button class="nav-btn" data-nav="vaundy" onclick="enterArtist('vaundy')">01 Vaundy</button>
        <button class="nav-btn" data-nav="back_number" onclick="enterArtist('back_number')">02 back number</button>
        <button class="nav-btn" data-nav="higedan" onclick="enterArtist('higedan')">03 Official髭男dism</button>
        <button class="nav-btn" data-nav="digest" onclick="openDigest()">ISSUE · 3팀 통합</button>
      </div>
      <div class="nav-group">
        <span id="session-indicator" style="font-size:11.5px; color:var(--stone);">새 세션</span>
        <button class="nav-btn" onclick="openCmdModal()">⌘K 검색</button>
        <button class="nav-btn" onclick="resetSession()">새 세션</button>
        <button class="nav-btn" onclick="openJsonModal()">MCP JSON</button>
      </div>
    </div>
  </header>

  <main class="archive-container">
    <section class="masthead" id="masthead"></section>

    <div class="toolbar">
      <div class="filter-links">
        <button class="f-link active" data-period="upcoming" onclick="setPeriod('upcoming')">다가오는 일정 (1년)</button>
        <button class="f-link" data-period="week" onclick="setPeriod('week')">이번 주 (7일)</button>
        <button class="f-link" data-period="recent" onclick="setPeriod('recent')">최근 30일 · 실시간 피드</button>
        <span class="divider-dot">|</span>
        <button class="f-link active" data-filter="unseen" onclick="setFilter('unseen')">안 본 소식만</button>
        <button class="f-link" data-filter="all" onclick="setFilter('all')">전체 아카이브</button>
      </div>
      <div class="filter-links" id="toolbar-right">
        <span id="seen-counter" style="font-size:12px; color:var(--stone);"></span>
        <button class="editorial-btn subtle" onclick="reloadCurrentView()">↻ 같은 세션 재조회</button>
      </div>
    </div>

    <div id="archive-notices"></div>
    <div id="archive-content"></div>
  </main>
</div>

<!-- ==================== SLIDE-OVER DETAIL & ICS SHEET ==================== -->
<div class="sheet-backdrop" id="sheet-backdrop" onclick="if(event.target===this) closeSheet()">
  <aside class="sheet">
    <div class="sheet-top">
      <span style="font-size:11px; letter-spacing:0.2em; text-transform:uppercase; color:var(--stone);">FACT VERIFICATION &amp; CALENDAR PASS</span>
      <button class="nav-btn" onclick="closeSheet()">닫기 ✕</button>
    </div>
    <div id="sheet-ics-area"></div>
    <div id="sheet-body"></div>
  </aside>
</div>

<!-- ==================== CMD+K MINIMAL SEARCH MODAL ==================== -->
<div class="modal-backdrop" id="cmd-modal" onclick="if(event.target===this) closeCmdModal()">
  <div class="cmd-modal">
    <div class="cmd-input-row">
      <input id="cmd-input" placeholder="아티스트 이름·별명 검색 (예: 수염단, YOASOBI, 백넘버, 잡지 백넘버)" onkeydown="if(event.key==='Enter') runCmdSearch()" />
      <button class="editorial-btn filled" onclick="runCmdSearch()">조회</button>
      <button class="nav-btn" onclick="closeCmdModal()">✕</button>
    </div>
    <div class="cmd-presets">
      <button class="editorial-btn subtle" onclick="presetSearch('수염단')">수염단 (별명 정규화)</button>
      <button class="editorial-btn subtle" onclick="presetSearch('YOASOBI')">YOASOBI (범용 Wikidata+YouTube)</button>
      <button class="editorial-btn subtle" onclick="presetSearch('백넘버')">백넘버 (동명이인 되묻기)</button>
      <button class="editorial-btn subtle" onclick="presetSearch('잡지 백넘버')">잡지 백넘버 (비음악 차단)</button>
      <button class="editorial-btn subtle" onclick="presetSearch('존재하지않는가수zxq999')">없는 이름 (not_found)</button>
    </div>
    <div class="cmd-result" id="cmd-result"></div>
  </div>
</div>

<!-- ==================== DEVELOPER MCP JSON MODAL ==================== -->
<div class="modal-backdrop" id="json-modal" onclick="if(event.target===this) closeJsonModal()">
  <div class="cmd-modal" style="width:min(780px, 94vw);">
    <div class="sheet-top" style="margin-bottom:14px;">
      <span id="json-modal-title" style="font-size:12px; letter-spacing:0.16em; text-transform:uppercase;">MCP PROTOCOL INSPECTOR</span>
      <button class="nav-btn" onclick="closeJsonModal()">닫기 ✕</button>
    </div>
    <pre id="raw-json" class="json-box">{}</pre>
  </div>
</div>

<script>
const appState = {
  roster: [],
  view: "landing", // 'landing' | 'artist' | 'digest'
  artistId: null,
  artistObj: null,
  sessionRef: null,
  period: "upcoming",
  filter: "unseen",
  currentEntries: [],
  enrichmentMap: {},
  tierMap: {},
};

const TIER_META = [
  { key: "urgent", roman: "I", title: "지금 확인 · 마감 임박 및 변경", en: "IMMEDIATE ACTION & CHANGES" },
  { key: "active", roman: "II", title: "진행 중 · 팝업 및 접수 창", en: "ONGOING & OPEN WINDOWS" },
  { key: "upcoming", roman: "III", title: "예정 공연 · 방송 · 발매", en: "UPCOMING SHOWS & BROADCASTS" },
  { key: "media", roman: "IV", title: "스토어 · 공식 영상 · 새 소식", en: "JOURNAL, STORE & OFFICIAL VIDEO", grid: true },
  { key: "closed", roman: "V", title: "종료 · 마감 아카이브 (헛걸음 차단)", en: "CLOSED ARCHIVE" },
];

const STATUS_LABEL = {
  in_window: ["접수 중", "live"],
  not_started: ["접수 예정", "scheduled"],
  closed: ["마감됨", "closed"],
  sold_out: ["매진", "closed"],
  capacity_unknown: ["정원 마감형 · 잔여 미확인", "warn"],
  unverified: ["미확인", "warn"],
  cancelled: ["취소됨", "closed"],
  scheduled: ["예정", "scheduled"],
  ongoing: ["진행 중", "live"],
  ended: ["종료", "closed"],
  unknown: ["공식 기록", ""],
};

function statusTag(code) {
  const [label, cls] = STATUS_LABEL[code] || [code, ""];
  return `<span class="status-tag ${cls}">${label}</span>`;
}

function updateSessionIndicator() {
  const el = document.getElementById("session-indicator");
  el.textContent = appState.sessionRef ? `세션 유지 (${appState.sessionRef.slice(0, 6)}…)` : "새 세션";
}

function setActiveNav(key) {
  document.querySelectorAll(".archive-nav .nav-btn[data-nav]").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.nav === key);
  });
}

function goLanding() {
  appState.view = "landing";
  document.body.classList.remove("mode-archive");
  window.scrollTo({ top: 0 });
}

function showArchiveMode() {
  document.body.classList.add("mode-archive");
  window.scrollTo({ top: 0 });
}

async function apiCall(toolName, args) {
  const res = await fetch(`/demo/call/${toolName}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(args),
  });
  const data = await res.json();
  document.getElementById("json-modal-title").textContent = `MCP TOOL · ${toolName}`;
  document.getElementById("raw-json").textContent = JSON.stringify({ tool: toolName, arguments: args, response: data }, null, 2);
  return data;
}

async function initLanding() {
  const r = await fetch("/demo/meta");
  const d = await r.json();
  appState.roster = d.roster || [];
  const stage = document.getElementById("split-stage");
  stage.innerHTML = appState.roster.map(a => `
    <button class="split-col" onclick="enterArtist('${a.artist_id}')" aria-label="${a.display_en} 아카이브로 이동">
      <div class="split-bg" style="background-image:url('${a.image_url}')"></div>
      <div class="split-veil"></div>
      <div class="split-caption">
        <span class="split-num">${a.index}</span>
        <div class="split-name">${a.display_en}</div>
        <div class="split-sub">${a.display_jp} · ${a.display_ko}</div>
        <div class="split-reveal">
          <span class="split-tag">${a.tagline}</span>
          <span class="split-enter">ENTER →</span>
        </div>
      </div>
    </button>
  `).join("");
}

async function enterArtist(artistId, customArtistObj = null) {
  appState.view = "artist";
  appState.artistId = artistId;
  appState.artistObj = customArtistObj;
  showArchiveMode();
  setActiveNav(artistId);
  await loadArtistBrief();
}

async function openDigest() {
  appState.view = "digest";
  appState.artistId = null;
  showArchiveMode();
  setActiveNav("digest");
  await loadDigest();
}

function setPeriod(p) {
  appState.period = p;
  document.querySelectorAll(".f-link[data-period]").forEach(el => el.classList.toggle("active", el.dataset.period === p));
  reloadCurrentView();
}

function setFilter(f) {
  appState.filter = f;
  document.querySelectorAll(".f-link[data-filter]").forEach(el => el.classList.toggle("active", el.dataset.filter === f));
  reloadCurrentView();
}

function reloadCurrentView() {
  if (appState.view === "digest") return loadDigest();
  if (appState.view === "artist" && appState.artistId) return loadArtistBrief();
}

function resetSession() {
  appState.sessionRef = null;
  updateSessionIndicator();
  document.getElementById("archive-notices").innerHTML =
    '<div class="notice-strip ok">새 앱 세션을 시작했습니다. 이전 세션의 읽음 기록과 완전히 분리됩니다.</div>';
  reloadCurrentView();
}

function renderMastheadForArtist(artist, sourceStatus) {
  const prof = appState.roster.find(r => r.artist_id === artist.artist_id);
  const idx = prof ? `ARCHIVE ${prof.index} · DEEP COVERAGE` : "GENERIC DISCOVERY · WIKIDATA + YOUTUBE";
  const imgHtml = prof
    ? `<div class="masthead-visual">
         <div class="masthead-photo" style="background-image:url('${prof.image_url}')"></div>
         <div class="photo-caption">${prof.artwork_credit}</div>
       </div>`
    : `<div class="masthead-visual">
         <div class="masthead-photo" style="background:var(--linen);display:grid;place-items:center;font-family:var(--serif);font-size:28px;color:var(--stone);">${artist.official_name}</div>
         <div class="photo-caption">Wikidata ${artist.qid || "-"} 교차 검증 · 공식 채널 범위 조회</div>
       </div>`;

  document.getElementById("masthead").innerHTML = `
    <div>
      <div class="eyebrow">${idx}</div>
      <h1>${artist.official_name}</h1>
      <p class="masthead-sub">
        ${artist.label_ko ? `${artist.label_ko} · ` : ""}공식 공지·입장·개연·추첨 마감과 실시간 피드를 원문 근거와 함께 정리합니다.
      </p>
      <div class="masthead-meta">
        <span>Wikidata <b>${artist.qid || "-"}</b></span>
        <span>소스 상태 <b>${sourceStatus}</b></span>
        ${artist.official_url ? `<a href="${artist.official_url}" target="_blank">공식 사이트 원문 ↗</a>` : ""}
      </div>
    </div>
    ${imgHtml}
  `;
}

function renderMastheadForDigest(digest) {
  const counts = (digest.artists || []).map(a => `${a.official_name} (${a.count})`).join(" · ");
  document.getElementById("masthead").innerHTML = `
    <div>
      <div class="eyebrow">STAND BY YOU · COMBINED DIGEST</div>
      <h1>3팀 통합 브리핑</h1>
      <p class="masthead-sub">
        Vaundy · back number · Official髭男dism의 마감 임박, 진행 중 팝업·캠페인, 예정 공연과 최신 공식 영상을 한 호의 매거진처럼 모아봅니다.
      </p>
      <div class="masthead-meta">
        <span>${counts}</span>
      </div>
    </div>
    <div style="display:flex; flex-direction:column; align-items:flex-end; gap:10px;">
      <button class="editorial-btn filled" onclick="markAllVisibleSeen()">표시된 소식 일괄 읽음 처리</button>
      <span class="photo-caption">읽음 처리 후 재조회하면 안 본 새 소식과 변경 diff만 남습니다.</span>
    </div>
  `;
}

async function loadArtistBrief() {
  const content = document.getElementById("archive-content");
  content.innerHTML = '<div class="empty-editorial">공식 검수 기록과 실시간 피드를 조회하는 중...</div>';

  const args = {
    artist_id: appState.artistId,
    period: appState.period,
    filter: appState.filter,
    limit: 10,
  };
  if (appState.sessionRef) args.session_ref = appState.sessionRef;

  const r = await apiCall("get_artist_brief", args);
  if (!r.ok) {
    document.getElementById("archive-notices").innerHTML =
      `<div class="notice-strip err">[${r.error.code}] ${r.error.message}</div>`;
    content.innerHTML = "";
    return;
  }
  const d = r.data;
  if (d.session_ref) {
    appState.sessionRef = d.session_ref;
    updateSessionIndicator();
  }
  appState.artistObj = d.artist;
  appState.currentEntries = d.entries || [];
  appState.enrichmentMap = (r._editorial && r._editorial.items) || {};
  appState.tierMap = (r._editorial && r._editorial.tiers) || {};

  renderMastheadForArtist(d.artist, r.source_status);
  document.getElementById("seen-counter").textContent = `읽음 제외 ${d.seen_excluded}건`;
  document.getElementById("archive-notices").innerHTML = (r.warnings || [])
    .map(w => `<div class="notice-strip">${w}</div>`).join("");

  renderTieredEntries(appState.currentEntries, false);
}

async function loadDigest() {
  const content = document.getElementById("archive-content");
  content.innerHTML = '<div class="empty-editorial">3팀 통합 매거진 브리핑을 구성하는 중...</div>';

  const body = { period: appState.period, filter: appState.filter };
  if (appState.sessionRef) body.session_ref = appState.sessionRef;
  const res = await fetch("/demo/digest", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const d = await res.json();
  document.getElementById("json-modal-title").textContent = "COMBINED DIGEST · /demo/digest";
  document.getElementById("raw-json").textContent = JSON.stringify(d, null, 2);

  if (d.session_ref) {
    appState.sessionRef = d.session_ref;
    updateSessionIndicator();
  }
  appState.currentEntries = d.entries || [];
  appState.enrichmentMap = {};
  appState.tierMap = {};
  for (const e of appState.currentEntries) {
    appState.enrichmentMap[e.card.item_id] = e.editorial;
    appState.tierMap[e.card.item_id] = e.action_tier;
  }

  renderMastheadForDigest(d);
  document.getElementById("seen-counter").textContent = `통합 읽음 제외 ${d.seen_excluded}건`;
  document.getElementById("archive-notices").innerHTML = (d.warnings || [])
    .map(w => `<div class="notice-strip">${w}</div>`).join("");

  renderTieredEntries(appState.currentEntries, true);
}

function renderTieredEntries(entries, showArtistTag) {
  const content = document.getElementById("archive-content");
  if (!entries.length) {
    content.innerHTML = `<div class="empty-editorial">
      선택한 기간(${appState.period})·필터(${appState.filter})에 표시할 새 항목이 없습니다.<br/>
      상단에서 <b>다가오는 일정</b>, <b>최근 30일</b> 또는 <b>전체 아카이브</b>로 전환해 보세요.
    </div>`;
    return;
  }

  const buckets = { urgent: [], active: [], upcoming: [], media: [], closed: [] };
  for (const e of entries) {
    const tier = appState.tierMap[e.card.item_id] || "media";
    (buckets[tier] || buckets.media).push(e);
  }

  content.innerHTML = TIER_META.filter(t => buckets[t.key].length > 0).map(tier => {
    const list = buckets[tier.key];
    const bodyHtml = tier.grid
      ? `<div class="media-grid">${list.map(e => renderMediaCard(e, showArtistTag)).join("")}</div>`
      : list.map(e => renderCatalogRow(e, showArtistTag)).join("");
    return `
      <section class="tier-section">
        <div class="tier-head">
          <h2>${tier.roman}. ${tier.title}</h2>
          <span>${tier.en} · ${list.length}</span>
        </div>
        ${bodyHtml}
      </section>`;
  }).join("");
}

function renderThumb(itemId, isWide) {
  const enrich = appState.enrichmentMap[itemId] || {};
  const v = enrich.visual || {
    type: "photo_poster",
    thumb_url: "/static/editorial/vinyl.jpg",
    fallback_url: "/static/editorial/vinyl.jpg",
    kicker: "ARCHIVE",
    stamp: "",
  };
  const playHtml = v.type === "youtube" ? '<span class="thumb-play" aria-hidden="true">▶</span>' : "";
  return `
    <button class="thumb-frame ${isWide ? "wide" : ""}" onclick="openDetailSheet('${itemId}')" aria-label="상세 보기">
      <img src="${v.thumb_url}" alt="${v.kicker}" loading="lazy" onerror="this.onerror=null;this.src='${v.fallback_url || "/static/editorial/vinyl.jpg"}';" />
      <div class="thumb-veil"></div>
      <span class="thumb-kicker">${v.kicker}</span>
      <span class="thumb-stamp">${v.stamp || ""}</span>
      ${playHtml}
    </button>`;
}

function renderCatalogRow(e, showArtistTag) {
  const c = e.card;
  const dateDisplay = c.starts.display_local || c.published.display_kst || c.verified_on || "날짜 확인";
  const readBadge = e.read_state === "changed"
    ? `<span class="status-tag warn">변경됨 · r${c.revision}</span>`
    : e.read_state === "new"
    ? `<span class="status-tag live">NEW · r${c.revision}</span>`
    : `<span class="status-tag">읽음 · r${c.revision}</span>`;

  const diffsHtml = (e.changes || []).length
    ? `<div class="notice-strip" style="margin:10px 0;">변경 내역: ${e.changes.map(ch => `${ch.field} (${ch.before || "-"} → ${ch.after || "-"})`).join(" / ")}</div>`
    : "";

  const winsHtml = (e.windows || []).map(w => `
    <div class="ticket-inline">
      <div>
        <div style="font-weight:600; color:var(--ink);">${w.provider} · ${statusTag(w.status)}</div>
        <div style="color:var(--stone); margin-top:4px;">
          마감: ${w.closes.display_local || "미확인"} ${w.closes.timezone_basis === "assumed_local" ? "(현지 추정)" : ""}
          ${w.result.display_local ? ` · 당첨 발표: ${w.result.display_local}` : ""}
        </div>
      </div>
      <button class="editorial-btn subtle" onclick="openIcsAction('${c.item_id}', ${c.revision}, 'window_close', '${w.window_id}')">마감 .ics 발급 →</button>
    </div>`).join("");

  return `
    <article class="catalog-row">
      <div class="row-left">
        ${renderThumb(c.item_id, false)}
        ${showArtistTag ? `<span class="row-artist-tag">${e.artist_official_name || c.artist_id}</span>` : ""}
        <div class="row-date">${dateDisplay}</div>
        <div style="display:flex; gap:6px; flex-wrap:wrap;">
          ${statusTag(c.event_status)}
          ${readBadge}
        </div>
      </div>

      <div>
        <h3 class="row-title">${c.title}</h3>
        ${diffsHtml}
        <div class="fact-strip">
          <span>입장(開場)<b>${c.doors.display_local || "미기재"}</b></span>
          <span>개연(開演)<b>${c.starts.display_local || "미기재"}</b></span>
          <span>장소<b>${c.venue || c.role}</b></span>
        </div>
        ${winsHtml}
      </div>

      <div class="row-actions">
        <button class="editorial-btn" onclick="openDetailSheet('${c.item_id}')"><span>원문 대조 · 체크카드</span><span>→</span></button>
        <button class="editorial-btn subtle" onclick="openIcsAction('${c.item_id}', ${c.revision}, 'event_start', null)"><span>회차 시작 .ics</span><span>↓</span></button>
        <div style="display:flex; justify-content:space-between; padding-top:4px;">
          <button class="text-action" onclick="markOneSeen('${c.item_id}', ${c.revision})">✓ 봤어요 (읽음)</button>
          <a class="text-action muted" href="${c.source_urls[0]}" target="_blank">공식 원문 ↗</a>
        </div>
      </div>
    </article>`;
}

function renderMediaCard(e, showArtistTag) {
  const c = e.card;
  return `
    <article class="media-card">
      <div>
        ${renderThumb(c.item_id, true)}
        <div class="media-meta">
          ${showArtistTag ? `<b style="color:var(--ink);">${e.artist_official_name || c.artist_id}</b>` : ""}
          <span>${c.kind.toUpperCase()} · ${c.role}</span>
          <span>${c.published.display_kst || c.verified_on || "-"}</span>
          <span>${e.read_state.toUpperCase()}</span>
        </div>
        <h3>${c.title}</h3>
      </div>
      <div class="media-links">
        <button class="text-action" onclick="openDetailSheet('${c.item_id}')">원문 대조</button>
        <button class="text-action muted" onclick="markOneSeen('${c.item_id}', ${c.revision})">✓ 봤어요</button>
        <a class="text-action muted" href="${c.source_urls[0]}" target="_blank" style="margin-left:auto;">공식 링크 ↗</a>
      </div>
    </article>`;
}

/* ==================== DETAIL SHEET (Features 3 & 4 + ICS) ==================== */
async function openDetailSheet(itemId, presetIcsHtml = "") {
  document.getElementById("sheet-backdrop").classList.add("open");
  document.getElementById("sheet-ics-area").innerHTML = presetIcsHtml;
  document.getElementById("sheet-body").innerHTML = '<div style="color:var(--stone);font-size:13px;">원문 근거를 불러오는 중...</div>';

  const args = { item_id: itemId };
  if (appState.sessionRef) args.session_ref = appState.sessionRef;
  const r = await apiCall("get_event_details", args);
  if (!r.ok) {
    document.getElementById("sheet-body").innerHTML = `<div class="notice-strip err">[${r.error.code}] ${r.error.message}</div>`;
    return;
  }
  const c = r.data.card;
  const enrich = r._editorial || appState.enrichmentMap[itemId] || {};
  const pairs = enrich.jp_kr_pairs || [];
  const tc = enrich.travel_check || {};
  const notes = r.data.notes || [];

  const pairsHtml = pairs.map(p => `
    <div class="pair-item">
      <div class="pair-label">${p.label}</div>
      <div class="pair-ja">🇯🇵 ${p.ja}</div>
      <div class="pair-ko">🇰🇷 ${p.ko}</div>
    </div>`).join("");

  const winsBtns = (r.data.windows || []).map(w => `
    <button class="editorial-btn subtle" onclick="openIcsAction('${c.item_id}', ${c.revision}, 'window_close', '${w.window_id}')">
      ${w.provider} 마감 .ics 시도 (${w.status}) →
    </button>`).join("");

  const vis = enrich.visual || {};
  const mediaPreviewHtml = vis.youtube_id
    ? `<div>
         <div class="sheet-media-box">
           <iframe src="https://www.youtube-nocookie.com/embed/${vis.youtube_id}" title="${c.title}" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>
         </div>
         <div class="photo-caption" style="margin-top:6px;">공식 YouTube 플레이어 임베드 · ${vis.kicker || "OFFICIAL VIDEO"}</div>
       </div>`
    : vis.thumb_url
    ? `<div>
         <div class="sheet-media-box">
           <img src="${vis.thumb_url}" alt="${vis.kicker || c.title}" onerror="this.onerror=null;this.src='/static/editorial/vinyl.jpg';" />
         </div>
         <div class="photo-caption" style="margin-top:6px;">${vis.caption || ""}</div>
       </div>`
    : "";

  document.getElementById("sheet-body").innerHTML = `
    ${mediaPreviewHtml}
    <div>
      <div class="eyebrow" style="margin-bottom:6px;">${c.kind.toUpperCase()} · 판본 r${c.revision} · 검수 ${c.verified_on || "-"}</div>
      <h3>${c.title}</h3>
      <div style="display:flex; gap:8px; flex-wrap:wrap; margin-top:14px;">
        <button class="editorial-btn filled" onclick="openIcsAction('${c.item_id}', ${c.revision}, 'event_start', null)">📅 회차 시작 .ics 발급</button>
        <button class="editorial-btn subtle" onclick="markOneSeen('${c.item_id}', ${c.revision})">✓ 읽음 처리</button>
        ${winsBtns}
      </div>
    </div>

    <div>
      <div class="sheet-sec-title">01 · 일본 원문 ↔ 한국어 핵심 팩트 1:1 대조</div>
      <div class="pair-table">${pairsHtml}</div>
    </div>

    <div>
      <div class="sheet-sec-title">02 · 한국 팬 원정 · 직관 체크카드</div>
      <div class="travel-card">
        <div class="travel-row"><span>시차 확인</span><span>${tc.timezone_note || "UTC+9 동일"}</span></div>
        <div class="travel-row"><span>해외·예매 조건</span><span>${tc.overseas_ticket || "원문 확인"}</span></div>
        <div class="travel-row"><span>현장 체크 팁</span><span>${tc.entry_tip || "-"}</span></div>
        ${tc.maps_url ? `<div class="travel-row"><span>공연장 위치</span><span><a href="${tc.maps_url}" target="_blank" style="color:var(--ink);">Google Maps 열기 ↗</a></span></div>` : ""}
      </div>
    </div>

    ${notes.length ? `<div>
      <div class="sheet-sec-title">03 · 검수 유의사항</div>
      <ul style="margin:0; padding-left:18px; font-size:13px; color:var(--ink-soft);">
        ${notes.map(n => `<li style="margin-bottom:6px;">${n}</li>`).join("")}
      </ul>
    </div>` : ""}

    <div>
      <div class="sheet-sec-title">04 · 공식 원문 출처</div>
      <div style="display:grid; gap:6px; font-size:12.5px;">
        ${(c.source_urls || []).map(u => `<a href="${u}" target="_blank" style="color:var(--ink); word-break:break-all;">${u} ↗</a>`).join("")}
      </div>
    </div>
  `;
}

function closeSheet() {
  document.getElementById("sheet-backdrop").classList.remove("open");
}

async function openIcsAction(itemId, revision, target, windowId) {
  const args = { item_id: itemId, revision, target };
  if (windowId) args.window_id = windowId;
  const r = await apiCall("export_calendar_ics", args);

  let icsHtml = "";
  if (!r.ok) {
    icsHtml = `<div class="ics-ticket blocked">
      <div style="font-size:11px; letter-spacing:0.16em; color:var(--rust); font-weight:700;">SAFETY GUARD · ${r.error.code}</div>
      <div style="font-size:13.5px; color:var(--ink);">${r.error.message}</div>
    </div>`;
  } else {
    const u = new URL(r.data.url);
    const localUrl = `${window.location.origin}${u.pathname}`;
    icsHtml = `<div class="ics-ticket">
      <div style="font-size:11px; letter-spacing:0.16em; color:var(--forest); font-weight:700;">RFC 5545 CALENDAR PASS ISSUED</div>
      <div style="font-size:12.5px; color:var(--ink-soft);">
        UID: <code>${r.data.uid}</code><br/>
        UTC 시작: <code>${r.data.starts_at_utc}</code>
      </div>
      <div>
        <a class="editorial-btn filled" href="${localUrl}" download="oshi-event.ics">📥 oshi-event.ics 다운로드</a>
      </div>
    </div>`;
  }

  if (document.getElementById("sheet-backdrop").classList.contains("open")) {
    document.getElementById("sheet-ics-area").innerHTML = icsHtml;
  } else {
    await openDetailSheet(itemId, icsHtml);
  }
}

async function markOneSeen(itemId, revision) {
  if (!appState.sessionRef) return;
  const r = await apiCall("mark_items_seen", {
    session_ref: appState.sessionRef,
    items: [{ item_id: itemId, revision }],
  });
  if (r.ok) {
    document.getElementById("archive-notices").innerHTML =
      `<div class="notice-strip ok">읽음 기록 완료 (<code>${itemId}</code> · r${revision}). [같은 세션 재조회]를 누르면 안 본 소식 목록에서 제외됩니다.</div>`;
  } else {
    document.getElementById("archive-notices").innerHTML =
      `<div class="notice-strip err">[${r.error.code}] ${r.error.message}</div>`;
  }
}

async function markAllVisibleSeen() {
  if (!appState.sessionRef || !appState.currentEntries.length) return;
  const items = appState.currentEntries.slice(0, 10).map(e => ({
    item_id: e.card.item_id,
    revision: e.card.revision,
  }));
  const r = await apiCall("mark_items_seen", { session_ref: appState.sessionRef, items });
  if (r.ok) {
    document.getElementById("archive-notices").innerHTML =
      `<div class="notice-strip ok">${r.data.accepted.length}건 일괄 읽음 처리 완료. 다시 조회하면 제외됩니다.</div>`;
  }
}

/* ==================== FEATURE 5: CMD+K COMMAND MODAL ==================== */
function openCmdModal() {
  document.getElementById("cmd-modal").classList.add("open");
  document.getElementById("cmd-result").innerHTML = "";
  setTimeout(() => document.getElementById("cmd-input").focus(), 40);
}
function closeCmdModal() {
  document.getElementById("cmd-modal").classList.remove("open");
}
function openJsonModal() {
  document.getElementById("json-modal").classList.add("open");
}
function closeJsonModal() {
  document.getElementById("json-modal").classList.remove("open");
}

function presetSearch(q) {
  document.getElementById("cmd-input").value = q;
  runCmdSearch();
}

async function runCmdSearch() {
  const q = document.getElementById("cmd-input").value.trim();
  if (!q) return;
  const out = document.getElementById("cmd-result");
  out.innerHTML = '<div style="font-size:13px; color:var(--stone);">resolve_artist 조회 중...</div>';
  const r = await apiCall("resolve_artist", { query: q });
  if (!r.ok) {
    out.innerHTML = `<div class="notice-strip err">[${r.error.code}] ${r.error.message}</div>`;
    return;
  }
  const d = r.data;
  if (d.resolution === "matched") {
    closeCmdModal();
    appState.period = "recent";
    document.querySelectorAll(".f-link[data-period]").forEach(el => el.classList.toggle("active", el.dataset.period === "recent"));
    await enterArtist(d.artist.artist_id, d.artist);
  } else if (d.resolution === "ambiguous") {
    const btns = d.candidates.map(c =>
      `<button class="editorial-btn filled" onclick="pickCmdCandidate('${c.artist_id}', '${c.official_name.replace(/'/g, "")}')">${c.official_name} (${c.label_ko || c.artist_id})로 이동 →</button>`
    ).join(" ");
    out.innerHTML = `<div class="notice-strip"><strong>확인 필요 (ambiguous):</strong> ${d.question}<div style="margin-top:10px;display:flex;gap:8px;flex-wrap:wrap;">${btns}</div></div>`;
  } else {
    out.innerHTML = `<div class="notice-strip"><strong>[${d.resolution}]</strong> ${d.question || "일치하는 음악 아티스트를 찾지 못했습니다."}</div>`;
  }
}

async function pickCmdCandidate(artistId, name) {
  await apiCall("resolve_artist", { query: name, selected_artist_id: artistId });
  closeCmdModal();
  await enterArtist(artistId);
}

document.addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    openCmdModal();
  } else if (e.key === "Escape") {
    closeCmdModal();
    closeJsonModal();
    closeSheet();
  }
});

initLanding();
</script>
</body>
</html>
"""
