---
title: Oshi Note MCP
emoji: 🎵
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 8000
pinned: false
---

# 오시노트 (Oshi Note)

**2026 비 마이 에이전트(Be My Agent)** 출품용 J-POP 공식 공지·회차·마감·변경 브리핑·`.ics` 캘린더 MCP 서버입니다.

## 핵심 기능
- 한국어 별명·오타·일문·영문 → 공식 아티스트 ID 정규화 (`resolve_artist`)
- 심층 3팀(`Official髭男dism`, `Vaundy`, `back number`) + 임의 J-POP 아티스트 범용 조회 (`get_artist_brief`)
- 회차별 입장·개연·신청 창·자격·마감 원문 대조 (`get_event_details`)
- 앱 세션별 읽음 판본 영속 저장 및 변경 diff (`mark_items_seen`)
- 확정 미래 회차 시작 / 고정 접수 마감 전용 RFC 5545 HTTPS `.ics` 링크 발급 (`export_calendar_ics`)

## 주요 엔드포인트
- `POST /mcp` — Streamable HTTP MCP 서버 (`2025-03-26` / `2025-06-18` / `2025-11-25`)
- `GET /calendar/{token}.ics` — RFC 5545 일정 파일 다운로드 (실시간 DB 재검증)
- `GET /healthz`, `GET /readyz` — 상태 점검
- `GET /` — 로컬/브라우저 테스트 콘솔

## 로컬 실행 & 테스트
```bash
uv sync
uv run uvicorn oshinote.app:app --host 0.0.0.0 --port 8000
uv run pytest
```
