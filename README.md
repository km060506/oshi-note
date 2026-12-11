# Stand By You (스탠바이유)

**2026 비 마이 에이전트(Be My Agent)** 출품작. J-POP 공식 공지·회차·마감·변경을 챙기는 **Stand By You v0.2.0**과 **오시노트 MCP v0.1.4**입니다.

공식 공지·마감을 검증하고 캘린더에 등록합니다. 최대 5장의 X(트위터) 공지 캡처와 공식 DB(라디오·TV·유튜브·공연·팝업)를 합쳐 정정·충돌을 판정하고 카톡 총정리 카드를 만듭니다. 일본 어느 공연장 티켓이든 좌석·입장 조건별 맞춤 당일 원정 작전표와 주변 지도 6종을 생성합니다.

## MCP 도구 11종

| 도구 | 기능 |
|---|---|
| `resolve_artist` | 한국어 별명·오타·일문·영문을 공식 아티스트 ID로 정규화 |
| `get_artist_brief` | Official髭男dism·Vaundy·back number 심층 브리핑과 범용 J-POP 공식 채널 조회 |
| `get_oshi_digest` | 심층 3팀의 일정·마감·변경에 참여 신호와 D-Day를 표시하고 종류·캘린더 등록 가능 여부로 필터링 |
| `get_event_details` | 입장·개연·신청 창, 원문·공식 가격 대조, 참여 신호와 D-Day |
| `mark_items_seen` | 세션별 읽음 판본 저장과 변경 감지 |
| `export_calendar_ics` | 공연 시작·접수 시작·마감·당첨 발표 검증, 서버 생성 Google 캘린더 링크와 RFC 5545 발급 |
| `convert_jpy_krw` | Frankfurter 최신 ECB 기준환율로 단일 금액·묶음 총액·카드 수수료·인당 원화 계산 |
| `plan_trip_route` | 공식 회차 기반 주변 지도 링크 5종, 준비 체크리스트, 일정별 동선, 예산, 카톡 카드 |
| `parse_jp_notice` | 붙여 넣은 일본어 공지의 날짜·시각·접수·가격·용어·참여 신호 분석 |
| `reconcile_notices` | 첨부 X 공지 1~5건과 공식 DB(라디오·TV·유튜브·공연·팝업)를 1회 호출로 합체·정정/충돌 판정·카톡 총정리 카드 |
| `plan_ticket_day` | 일본 어느 공연장 티켓이든 좌석·입장 조건별 정책 버퍼 역산·주변 지도 6종·맞춤 체크리스트·카톡 원정 작전 카드 |

## 주요 엔드포인트

- `POST /mcp` — Streamable HTTP MCP 서버 (`2025-03-26` / `2025-06-18` / `2025-11-25`)
- `GET /calendar/{token}.ics` — RFC 5545 일정 파일 다운로드와 DB 재검증
- `GET /healthz`, `GET /readyz` — 상태 점검
- `GET /` — 로컬 테스트 콘솔. 운영 배포는 `ENABLE_DEMO_UI=false`로 비활성화

## 로컬 실행과 테스트

```bash
uv sync
uv run uvicorn oshinote.app:app --host 0.0.0.0 --port 8000
uv run pytest -q
```

오시노트 MCP v0.1.4 로컬 자동화 테스트 **37개 통과**. 지도 링크는 사용자 브라우저에서 열리고, 공지 원문·통합 판정은 서버 내부에서 분석합니다. 서버 외부 요청은 기존 HTTPS 호스트 5개로 제한합니다. [Builder 연동 가이드](docs/builder-setup.md) · [기능별 검증 근거](docs/proposal/proposal-draft.md#35-기능별-추적성-매트릭스)
