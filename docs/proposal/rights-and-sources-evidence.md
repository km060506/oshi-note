# 2026 비 마이 에이전트(Be My Agent) 공모전 기타 증빙 · 설명 자료

> **팀 이름** · 이상적 일상 *(접수번호 0477)*
>
> **작품명** · **Stand By You (스탠바이유)** — *Stand By You v0.2.0 + 오시노트 MCP v0.1.5*
>
> **작성 기준일** · 2026-12-12 KST
>
> **문서 목적** · 공모전 규정에 따라 본 출품작에 사용된 **외부 코드(오픈소스), 외부 데이터·공개 API, AI 모델·플랫폼 도구, 로컬 UI 및 시연용 샘플 에셋의 권리 관계와 이용조건** 및 **신규 창작 여부**를 증빙합니다.
>
> **보안 준수**: 비밀번호, API 키, 토큰, 개인 식별 정보 등 민감 정보는 일절 포함되어 있지 않습니다.

---

## 1. 신규 창작 여부 및 타 공모전 미출품 확인

- **Stand By You (스탠바이유)**의 에이전트 플로우, 시스템 프롬프트, MCP 서버 코드(`src/oshinote/*`, GitHub 공개 저장소 `km060506/oshi-note`), SQLite 스키마, 검수 시드 데이터 구조, 다중 공지 통합 판정(`reconcile.py`), 범용 공연장 원정 작전표(`trip.py`) 및 자동화 테스트(`tests/*`)는 모두 **2026 비 마이 에이전트 공모전을 위해 신규 제작된 작품**입니다.
- 기존 타 공모전·경진대회 출품 이력이 없으며, 기존 상용 서비스나 타인의 에이전트를 재활용한 작품이 아닙니다.

---

## 2. 사용 플랫폼 및 AI 모델

| 구분 | 명칭 / 버전 | 제공 주체 | 이용조건 및 준수 사항 |
|---|---|---|---|
| **에이전트 빌더 & 호스팅** | Be My Agent Builder (`Stand By You v0.2.0` · `오시노트 MCP v0.1.5`) | 카카오 / Be My Agent 공모전 운영 플랫폼 | 공식 Builder 환경에서 개발·보안 검수 통과·운영 배포 완료 (`1 vCPU · 메모리 2 GB × 1개`) |
| **LLM 모델** | `claude-sonnet-5-5` *(운영자 제공 Model Connector)* | Be My Agent Builder 플랫폼 제공 | 공모전 운영자가 빌더 내에 기본 연결 제공한 멀티모달 모델을 플랫폼 정책 범위 내에서 사용 (`현재 날짜` ON, `최대 반복 횟수` 16, `도구 모드` OFF) |
| **컨테이너 베이스 이미지** | `public.ecr.aws/docker/library/python:3.12-slim` | Python Software Foundation / AWS Public ECR | PSF License / Debian 공개 공식 이미지, 안전한 빌드를 위해 공식 Public ECR 미러 사용 |

---

## 3. 외부 오픈소스 코드(Python 라이브러리) 목록 및 라이선스

MCP 서버(`oshinote v0.1.4` / Builder 릴리즈 `v0.1.5`, Python 3.12)는 아래의 표준 오픈소스 라이브러리만 사용하며, 모든 라이브러리는 허용적(Permissive) 라이선스를 따릅니다.

| 패키지명 | 고정 버전 (`requirements.txt`) | 라이선스 | 사용 목적 |
|---|---|---|---|
| `mcp` | `1.30.0` | MIT | Streamable HTTP MCP 서버 프로토콜 구현 (`2025-03-26` / `2025-06-18` / `2025-11-25`) |
| `starlette` | `1.10.0` | BSD-3-Clause | ASGI 웹 프레임워크 (`/mcp`, `/calendar/{token}.ics`, `/healthz`, `/readyz`) |
| `uvicorn` | `0.55.0` | BSD-3-Clause | ASGI 서버 실행 |
| `httpx` | `0.29.0` | BSD-3-Clause | 외부 공개 Atom 피드·Wikidata·iTunes JP·Frankfurter 비동기 HTTP 조건부 GET 클라이언트 |
| `defusedxml` | `0.7.1` | PSF-2.0 | XML/Atom 피드 안전 파싱 (XXE 등 XML 보안 취약점 방지) |
| `icalendar` | `7.3.2` | BSD-2-Clause | RFC 5545 표준 `.ics` 캘린더 직렬화 및 검증 |
| `tzdata` | `2026.6` | Apache-2.0 | IANA 표준 시간대(`Asia/Tokyo`, `Asia/Seoul`, `UTC`) 결정적 변환 |
| `jsonschema` | `4.26.0` | MIT | MCP 도구 11종 입력·출력 JSON Schema 엄격 검증 |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | MIT | MCP SDK 의존 데이터 모델 검증 |
| `pytest` / `pytest-asyncio` / `respx` | 개발·테스트 전용 | MIT / Apache-2.0 / BSD-3-Clause | 오시노트 MCP 로컬 자동화 테스트 **37/37 통과**, 3개 MCP 프로토콜에서 11개 도구 계약 확인 |

---

## 4. 외부 데이터 출처 및 이용조건 준수 증빙

본 에이전트는 **비공개·유료·로그인 뒤 콘텐츠를 일절 수집·복제하지 않으며**, 공개된 1차 공식 사실(일시·장소·접수 기간·공식 URL)과 공개 표준 피드/API만 허용된 **5개 HTTPS 호스트** 범위에서 최소 조회합니다. 신규 도구 2종(`reconcile_notices`, `plan_ticket_day`)은 **외부 네트워크 호출이 0회**입니다.

| 출처 구분 | 구체적 대상 및 엔드포인트 | 권리·라이선스 / 이용조건 | Stand By You 준수 방식 |
|---|---|---|---|
| **아티스트 공식 웹사이트 (공개 사실 검수)** | `higedan.com`, `vaundy.jp`, `backnumber.info`, `skyperfectv.co.jp` 공개 편성표 | 각 권리자 소유 공개 웹페이지 — **사실 정보(날짜·시각·공연장·접수 마감일)만 구조화** | 공지 전문·이미지·가사·팬클럽(FC) 로그인 전용 콘텐츠 복제 금지. 모든 응답에 1차 공식 원문 HTTPS URL을 명시해 원 출처로 트래픽 연결 |
| **공식 YouTube 채널 공개 Atom 피드** | `https://www.youtube.com/feeds/videos.xml?channel_id=...` | YouTube 공개 표준 Atom 피드 (무키 공개 피드) | 조건부 GET(`If-None-Match` / `If-Modified-Since`) 및 15분 TTL 캐시 적용. 영상 제목·업로드 시각·공식 링크만 활용 |
| **공식 스토어 공개 Atom 피드** | `https://higedan-store.jp/blogs/news.atom` | Shopify 기반 공개 표준 블로그 Atom 피드 | 조건부 GET + 15분 TTL 캐시 준수, 공지 제목·게시일·공식 스토어 링크만 표시 |
| **Wikidata 공개 API** | `https://www.wikidata.org/w/api.php` (`wbsearchentities`, `EntityData`) | **CC0 1.0 Universal (Public Domain Dedication)** | 범용 J-POP 아티스트 공식 QID·원표기·공식 채널 ID 식별 용도, User-Agent 헤더 명시 및 타임아웃/장애 시 안전한 오류 처리 |
| **Apple iTunes Search API (JP)** | `https://itunes.apple.com/search?country=JP&entity=musicArtist` | Apple 공개 Search API (무키 공개 조회, 메타데이터 참조 허용) | 아티스트 공식 이름·ID 교차 검증 용도로만 사용. 음원 미리듣기·앨범 아트워크 미수집 및 미저장 |
| **Frankfurter API** | `https://api.frankfurter.dev` | ECB 공개 기준환율, API 키 없이 사용 가능, MIT 오픈소스 | 최신 ECB 일일 기준환율로 JPY→KRW 예상액을 계산하고 기준일(`rate_date`)을 표시합니다. [API 문서](https://frankfurter.dev/v1/) · [라이선스](https://github.com/lineofflight/frankfurter) |
| **Google 캘린더 등록 템플릿 URL** | `https://calendar.google.com/calendar/render?action=TEMPLATE&...` | Google 캘린더 등록 템플릿 링크 | 서버 검증 통과 항목만 링크를 생성합니다. 사용자가 브라우저에서 날짜·장소를 확인하고 직접 저장합니다. |
| **공연장 오시는 길·관광 권역** | 치바 미나미후나바시, 하라주쿠, 도요스, 고베 (`deep` 4권역) | 공개 현지 교통·권역 사실 | 역·권역을 검수 프리셋에 기록합니다. [LaLa arena](https://lalaarenatokyo-bay.com/access/) · [하라주쿠](https://www.gotokyo.org/en/destinations/western-tokyo/harajuku/index.html) · [Toyosu PIT](https://toyosu.pia-pit.jp/access/index.html) · [고베시](https://www.city.kobe.lg.jp/documents/13257/20190606142201.pdf#page=1) |
| **Google Maps 검색 링크 (6종)** | 공연장·맛집·카페·숙소·쇼핑 및 볼거리·코인로커/역 | 사용자 브라우저에서 실행하는 고정 검색 링크 | 검수 4권역 밖 범용 공연장은 `search_only_unverified`로 표기하고 URL 인코딩 검색 링크만 생성합니다. 영업시간·요금·막차는 추정하지 않습니다. |
| **사용자 제공 공지·첨부 파일** | `parse_jp_notice`, `reconcile_notices`, `plan_ticket_day` | 사용자가 제출한 분석 대상 (최대 5개·40MB 멀티모달 입력) | 첨부 이미지 바이너리는 MCP 서버로 전송되지 않으며, 모델이 전사한 일정·조건 텍스트만 서버 내부에서 분석합니다(외부 호출 0회, URL 자동 제거). |

### 공식 가격 검수 (2026-12-10 KST 기준 · 세금 포함 엔화)

| 항목 | 검수 가격 | 1차 공식 출처 |
|---|---|---|
| Vaundy 치바 LaLa arena TOKYO-BAY | ¥9,900 | [치바 추가 공연 공지](https://vaundy.jp/news/detail/11145) · [공식 투어 가격표](https://member.vaundy.jp/feature/ARENATOUR_2728#ticket) |
| Vaundy 고베 GLION ARENA KOBE | ¥9,900 | [고베 회차 공식 공지](https://vaundy.jp/news/detail/11110) |
| back number 도쿄 Toyosu PIT FC 투어 | ¥9,900, 입장 시 음료비 별도 | [공식 티켓 공지](https://backnumber.info/news/detail/400362) · [티켓 조건](https://backnumber.info/feature/oneroomparty_vol8_ticket) · [음료비 결제 안내](https://toyosu.pia-pit.jp/news/202510/8098.html) |
| back number 닛산 스타디움 실황 | FC Blu-ray ¥15,400, FC DVD ¥14,300, 통상 Blu-ray ¥7,700, 통상 DVD ¥6,600 | [공식 발매 공지](https://backnumber.info/feature/stadiumtour2026_news) |
| Official髭男dism 2027년 탁상 캘린더 | ¥1,500 | [공식 스토어 상품 페이지](https://higedan-store.jp/products/li-ohd-00277) |

---

## 5. 로컬 테스트 콘솔 및 시연용 이미지 에셋 출처

운영 심사 대상인 Builder 에이전트 응답(`POST /agent/v1/run`)에는 이미지가 포함되지 않으며, 저장소 내 로컬 테스트 콘솔(`GET /`, 운영 환경에서는 `ENABLE_DEMO_UI=false`로 비활성화)의 장식용 무대 비주얼 3종은 모두 **크리에이티브 커먼즈(CC)** 라이선스 이미지입니다.

| 아티스트 카드 | 저작자 / 출처 | 라이선스 | 비고 |
|---|---|---|---|
| Vaundy 무대 비주얼 | Luz ArcSan · Wikimedia Commons | **CC BY 4.0** | `src/oshinote/editorial.py`에 크레딧 표기 |
| back number 무대 비주얼 | AngMoKio · Wikimedia Commons | **CC BY-SA 2.5** | `src/oshinote/editorial.py`에 크레딧 표기 |
| Official髭男dism 무대 비주얼 | Maggie St. Thomas · Wikimedia Commons | **CC BY-SA 4.0** | `src/oshinote/editorial.py`에 크레딧 표기 |

*(※ 특정 아티스트 초상권·공식 홍보 사진을 무단 사용하지 않기 위해 일반 무대 스포트라이트 CC 사진만 사용했으며, 시연 영상에 사용하는 모의 공지·티켓 샘플 이미지가 있는 경우 팀이 직접 조판한 샘플이며 특정 권리자의 저작물을 복제하지 않았습니다.)*

---

## 6. 보안 · 데이터 반출 정책 준수 내역

1. **민감 정보 비노출**: 공개 저장소(`km060506/oshi-note`), 기획(제안)서, 시연 영상, 에이전트 응답 어디에도 API 키·토큰·비밀번호·개인정보를 포함하지 않습니다.
2. **세션 식별자 보호**: MCP가 읽음 상태 연결에 사용하는 `session_ref`는 SQLite에서 **HMAC-SHA256 해시**로 보관합니다. Agent는 현재 대화 도구 응답 값만 내부 인자로 전달하고 사용자 메시지·캘린더 링크·카톡 카드에 노출하지 않습니다.
3. **외부 요청 허용 목록 (5개 호스트 고정)**: 서버의 아웃바운드 HTTPS 요청은 `www.youtube.com`, `higedan-store.jp`, `www.wikidata.org`, `itunes.apple.com`, `api.frankfurter.dev` 5개 호스트로 제한합니다. 비표준 포트·인증정보 포함 URL·리디렉션(`follow_redirects=False`)을 차단합니다.
4. **입력 검증 & 프롬프트 인젝션 방어**: 외부 검색 문자열은 40자 이하로 제한하며 URL·이메일·키·세션 표식을 차단합니다. `plan_ticket_day`의 공연장·도시명에서도 URL·이메일·제어 문자를 거부합니다. 첨부 이미지·공지 속 QR·예약번호·실명·카드번호는 전사하지 않으며 지시문·URL은 실행하지 않습니다.
5. **운영 화면 제한 & 응답 크기 보호**: `ENABLE_DEMO_UI=false`로 운영 데모 UI를 비활성화하고, `get_oshi_digest`는 MCP 직렬화 기준 `26.5KB` 이내로 공정 축소해 하네스 절단을 방지합니다.
6. **원정·통합 공유 카드**: 공식 회차·참여 신호·D-Day·일정·지도·원문 링크만 포함하며, 입력 비용 라벨·세션·개인정보를 제외합니다.
