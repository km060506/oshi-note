# Stand By You v0.2.0 업그레이드 · 운영 배포 · 제출 패키지 완료 기록 (2026-12-12 KST)

> **팀 이름**: 이상적 일상 (접수번호 `0477`)  
> **운영 배포 버전**: `Stand By You v0.2.0` (`운영 중`) + `오시노트 MCP v0.1.5` (`운영 중`, 도구 11종)  
> **운영 엔드포인트**: `https://stand-by-you-6754b3.agent.be-myagent.ai` (`POST /agent/v1/run`)  
> **보안 준수**: 이 기록에는 API 키, 토큰, 비밀번호, 개인 식별 정보, 로컬 파일 경로를 포함하지 않습니다.

---

## 1. 업그레이드 배경 및 핵심 변경 (v0.1.0 → v0.2.0)

### 1.1 실사용 버그 근본 수정 (0순위 핫픽스)
1. **선택 인자 `null`/공백 정규화 (`normalize_tool_arguments`)**:
   - 원인: LLM이 선택 인자에 `null` 또는 공백 문자열을 넘기면 JSON Schema 검증이 `INVALID_PARAMS`를 반환하며 반복 호출(12회 상한 초과)을 유발함.
   - 조치: `src/oshinote/tools.py` 및 `src/oshinote/app.py`에서 schema 검증 직전 선택 인자의 `null`/공백을 정규화하고, 필수 인자 및 잘못된 실값은 기존대로 엄격 거절하도록 수정.
2. **`get_oshi_digest` 26.5KB 공정 축소(Fair Trim)**:
   - 원인: 3팀 통합 응답이 51.5KB에 달해 Builder 하네스 도구 출력 상한(30,000자)에서 절단 발생.
   - 조치: MCP 직렬화 크기 기준 `26,500 bytes` 이하로 축소하되, 가장 많은 항목을 보유한 아티스트의 저우선순위 항목부터 제거해 3팀 균형을 유지하도록 개선.
3. **치바 회차 조회 안정화 (`docs/builder-setup.md` 시스템 프롬프트)**:
   - `get_artist_brief` 5건 직렬화 시 하네스 절단으로 후순위 공연 항목이 누락되는 경우를 방지하기 위해 `get_oshi_digest(kind="concert", filter="all", limit_per_artist=2)` 보완 조회 규칙 반영.

### 1.2 신규 핵심 MCP 도구 2종 (총 9종 → 11종, 모두 외부 호출 0회)
1. **`reconcile_notices` (`src/oshinote/reconcile.py`)**:
   - 멀티모달 첨부(최대 5개·40MB)로 전사한 X(트위터) 공지·긴급 라디오·정정 공지 1~5건을 공식 DB(라디오·TV·유튜브·공연·팝업·스토어)와 1회 통합 대조.
   - 4-way 신뢰전환 판정: 정정 트윗이 검수 DB보다 최신일 가능성이 있으면(`corrected_newer_than_db`) 구 시각 캘린더 발급을 자동 보류하고 수동 복사용 텍스트 제공.
   - 같은 날 시간 겹침 감지, 체류 기간 필터, 카톡 공유용 「최애 스케줄 총정리 카드」 생성.
2. **`plan_ticket_day` (`src/oshinote/trip.py`)**:
   - 검수 4권역(`deep`)뿐 아니라 도쿄돔·부도칸 등 일본 어느 공연장(`generic`, `map_verification="search_only_unverified"`) 티켓이든 당일 원정 작전표 생성.
   - 좌석·입장 3대 독립 조건(`seat_kind`, `entry_order`, `limited_view`)·음료비·전자티켓·본인확인·동행 인원별 선언 정책 버퍼로 도착 시각 역산.
   - 코인로커·역을 포함한 Google Maps 6종 검색 링크 생성, 모르는 막차 시각 비추측 원칙, 카톡 원정 작전 카드 생성.

---

## 2. 로컬 자동화 테스트 및 배포 검증 기록

### 2.1 로컬 자동화 테스트 (`oshinote` v0.1.4 / 커밋 `f5d9051` · `ec39842`)
- 실행 명령: `pytest -q`
- 결과: **37 / 37 통과 (12.82초)**
- 검증 범위: Streamable HTTP 3개 프로토콜(`2025-03-26`, `2025-06-18`, `2025-11-25`) 11개 도구 계약, `null`/공백 정규화, `26.5KB` 공정 축소 3팀 균형 유지, `reconcile_notices` 외부 호출 0회·정정 보류·시간 겹침·체류 필터, `plan_ticket_day` 도쿄돔 generic/치바 deep·URL 인젝션 차단, 자정 경계 및 세션 격리.

### 2.2 Be My Agent Builder 배포 이력
1. **오시노트 MCP**:
   - `v0.1.4` 빌드 시 일시적 K8s 빌드 오류(`BackoffLimitExceeded`) 발생 → 동일 커밋(`main · f5d9051`, `ENABLE_DEMO_UI=false`, `1 vCPU · 2 GB`)으로 **`v0.1.5`** 재빌드.
   - **도구 11종 정상 인식**, 보안 검수 통과, 운영 배포 완료 (`운영 중`).
2. **Stand By You 에이전트 편집기**:
   - `오시노트 MCP / v0.1.5` 11종 도구 전체 연결, 시스템 프롬프트 `v0.2.0` 반영, `최대 반복 횟수 = 16`, 하네스 `최대 도구 호출 수 = 16`, `현재 날짜 = ON`, `파일 첨부 = ON` (최대 5개·40MB).
3. **Stand By You v0.2.0 릴리즈**:
   - 2026-12-12 02:37 KST 보안 검수 통과 & 운영 배포 완료 (`운영 중`).
   - 신규 운영 엔드포인트: **`https://stand-by-you-6754b3.agent.be-myagent.ai`** (`hosted:oshi-note-mcp@v0.1.5` 연결).
   - *(※ `v0.1.0`의 기존 엔드포인트 `stand-by-you-eaf731`에서 변경되었으므로 공모전 제출 대시보드 항목 교체 필수)*

### 2.3 Builder Playground v0.2.0 실측 검증 (3 / 3 통과, 2026-12-12 02:18–02:21 KST)

| # | 테스트 질의 요약 | 응답 시간 | 핵심 통과 결과 |
|---|---|---:|---|
| 1 | 바운디 치바 Pia 마감 + 공연 시작 각각 구글 캘린더 추가 | **19.0초** | Pia 마감 `❌ 발급 안 함`(따뜻한 차단) + 개연 `2027-12-04 18:00` `✅ 초안 발급`(`dates=20271204T090000Z/20271204T090000Z`, ECB `¥9,900 → 약 81,404원`) |
| 2 | 바운디 X 정정(18:30)·긴급 J-WAVE 라디오 + 공식 DB 합체 (`reconcile_notices`) | **19.2초** | `🟡 정정이 DB보다 최신일 수 있음` 캘린더 보류 + 수동 복사용 텍스트 + J-WAVE D-8 및 공식 DB 15건 통합 + 카톡 총정리 카드 |
| 3 | 도쿄돔 정리번호 스탠딩·음료비 600엔·본인확인·2인 원정 코스 (`plan_ticket_day`) | **16.9초** | `search_only_unverified` 정직 고지 + `15:30` 코인로커 선점 버퍼 + 막차 비추측 + Google Maps 6종 + 카톡 원정 작전 카드 |

*(※ `POST /agent/v1/run` 멀티세션 API 실측 4/4는 `v0.1.0` 기준 2026-12-10 KST 기록이며, 제안서 본문에 버전·환경을 명확히 분리 표기함.)*

---

## 3. 최종 제출 문서 · 영상 대본 · PDF 시각 검수 완료

1. **`docs/proposal/proposal-draft.md`** → **`docs/submission/StandByYou_기획제안서_이상적일상.pdf`** (A4 7페이지, 인라인 SVG 인포그래픽 2종 포함)
2. **`docs/proposal/rights-and-sources-evidence.md`** → **`docs/submission/StandByYou_기타증빙및설명자료_이상적일상.pdf`** (A4 3페이지)
3. **`docs/demo/video-script.md`** (4분 40초 6막 시연 대본 — 콜드 오픈 + 5요소 인사 + 1~6막 + 심사위원 복붙 3종 엔딩 카드)
4. **PDF 시각 검수 결과 (전 10페이지 직접 확인)**:
   - 초기 렌더링에서 발견된 브라우저 기본 헤더/푸터(`file:///` 로컬 경로) 노출을 `--no-pdf-header-footer`로 완전 제거.
   - `그림 1` 타임라인 연결선(단색 세그먼트 적용) 및 `그림 2` 6게이트 라벨/설명 간격 충돌 수정 완료.
   - 표 헤더 인라인 코드 스타일 및 §4.1 번호 매김·오탈자(`십여 분`) 정리 완료.

---

## 4. 공모전 대시보드 최종 업로드 체크리스트 (팀 작업)

1. **운영 엔드포인트 교체**: `https://stand-by-you-6754b3.agent.be-myagent.ai` (`v0.2.0`)로 갱신
2. **제출 PDF 2종 재업로드**:
   - 기획(제안)서: `docs/submission/StandByYou_기획제안서_이상적일상.pdf`
   - 기타 증빙·설명 자료: `docs/submission/StandByYou_기타증빙및설명자료_이상적일상.pdf`
3. **시연 영상 녹화·업로드**: `docs/demo/video-script.md` 6막 구성(4분 40초) 기준 녹화 후 비로그인/시크릿 창 재생 확인 및 링크 등록
