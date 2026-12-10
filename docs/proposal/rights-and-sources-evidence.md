# 2026 비 마이 에이전트(Be My Agent) 공모전 기타 증빙 · 설명 자료

> **팀 이름** · 이상적 일상 *(접수번호 0477)*
>
> **작품명** · **Stand By You (스탠바이유)**
>
> **작성 기준일** · 2026-12-11 KST
>
> **문서 목적** · 공모전 규정에 따라 본 출품작에 사용된 **외부 코드(오픈소스), 외부 데이터·공개 API, AI 모델·플랫폼 도구, 로컬 UI 에셋의 권리 관계와 이용조건** 및 **신규 창작 여부**를 증빙합니다.
>
> **보안 준수**: 비밀번호, API 키, 토큰 등 민감 정보는 포함되어 있지 않습니다.

---

## 1. 신규 창작 여부 및 타 공모전 미출품 확인

- **Stand By You (스탠바이유)**의 에이전트 플로우, 시스템 프롬프트, MCP 서버 코드(`src/oshinote/*`, GitHub 공개 저장소 `km060506/oshi-note`), SQLite 스키마, 검수 시드 데이터 구조 및 자동화 테스트(`tests/*`)는 모두 **2026 비 마이 에이전트 공모전을 위해 신규 제작된 작품**입니다.
- 기존 타 공모전·경진대회 출품 이력이 없으며, 기존 상용 서비스나 타인의 에이전트를 재활용한 작품이 아닙니다.

---

## 2. 사용 플랫폼 및 AI 모델

| 구분 | 명칭 / 버전 | 제공 주체 | 이용조건 및 준수 사항 |
|---|---|---|---|
| **에이전트 빌더 & 호스팅** | Be My Agent Builder (Stand By You v0.2.0 · 오시노트 MCP v0.1.3) | 카카오 / Be My Agent 공모전 운영 플랫폼 | 공식 Builder 환경에서 개발과 검수를 진행합니다. 보안 검수·배포 전 운영 폴백은 Agent v0.1.0과 MCP v0.1.2입니다. |
| **LLM 모델** | `claude-sonnet-5-5` *(운영자 제공 Model Connector)* | Be My Agent Builder 플랫폼 제공 | 공모전 운영자가 빌더 내에 기본 연결 제공한 모델을 플랫폼 정책 범위 내에서 사용 |
| **컨테이너 베이스 이미지** | `public.ecr.aws/docker/library/python:3.12-slim` | Python Software Foundation / AWS Public ECR | PSF License / Debian 공개 공식 이미지, Docker Hub 레이트 리밋 회피 및 안전한 빌드를 위해 공식 Public ECR 미러 사용 |

---

## 3. 외부 오픈소스 코드(Python 라이브러리) 목록 및 라이선스

MCP 서버(`oshinote`, Python 3.12)는 아래의 표준 오픈소스 라이브러리만 사용하며, 모든 라이브러리는 상업적·비상업적 사용 및 재배포가 허용되는 허용적(Permissive) 라이선스를 따릅니다.

| 패키지명 | 고정 버전 (`requirements.txt`) | 라이선스 | 사용 목적 |
|---|---|---|---|
| `mcp` | `1.30.0` | MIT | Streamable HTTP MCP 서버 프로토콜 구현 (`2025-03-26` / `2025-06-18` / `2025-11-25`) |
| `starlette` | `1.10.0` | BSD-3-Clause | ASGI 웹 프레임워크 (`/mcp`, `/calendar/{token}.ics`, `/healthz`, `/readyz`) |
| `uvicorn` | `0.55.0` | BSD-3-Clause | ASGI 서버 실행 |
| `httpx` | `0.29.0` | BSD-3-Clause | 외부 공개 Atom 피드·Wikidata·iTunes JP 비동기 HTTP 조건부 GET 클라이언트 |
| `defusedxml` | `0.7.1` | PSF-2.0 | XML/Atom 피드 안전 파싱 (XXE 등 XML 보안 취약점 방지) |
| `icalendar` | `7.3.2` | BSD-2-Clause | RFC 5545 표준 `.ics` 캘린더 직렬화 및 검증 |
| `tzdata` | `2026.6` | Apache-2.0 | IANA 표준 시간대(`Asia/Tokyo`, `Asia/Seoul`, `UTC`) 결정적 변환 |
| `jsonschema` | `4.26.0` | MIT | MCP 도구 입력·출력 JSON Schema 엄격 검증 |
| `pydantic` / `pydantic-settings` | `2.14.4` / `2.16.4` | MIT | MCP SDK 의존 데이터 모델 검증 |
| `pytest` / `pytest-asyncio` / `respx` | 개발·테스트 전용 | MIT / Apache-2.0 / BSD-3-Clause | 오시노트 MCP v0.1.3 로컬 자동화 테스트 33개 통과, 3개 MCP 프로토콜에서 9개 도구 계약 확인 |

---

## 4. 외부 데이터 출처 및 이용조건 준수 증빙

본 에이전트는 **비공개·유료·로그인 뒤 콘텐츠를 일절 수집·복제하지 않으며**, 공개된 1차 공식 사실(일시·장소·접수 기간·공식 URL)과 공개 표준 피드/API만 최소 범위로 조회합니다.

| 출처 구분 | 구체적 대상 및 엔드포인트 | 권리·라이선스 / 이용조건 | Stand By You 준수 방식 |
|---|---|---|---|
| **아티스트 공식 웹사이트 (공개 사실 검수)** | `higedan.com`, `vaundy.jp`, `backnumber.info`, `skyperfectv.co.jp` 공개 편성표 | 각 권리자 소유 공개 웹페이지 — **사실 정보(날짜·시각·공연장·접수 마감일)만 구조화** | 공지 전문·이미지·가사·팬클럽(FC) 로그인 전용 콘텐츠 복제 금지. 모든 응답에 1차 공식 원문 HTTPS URL을 명시해 원 출처로 트래픽 연결 |
| **공식 YouTube 채널 공개 Atom 피드** | `https://www.youtube.com/feeds/videos.xml?channel_id=...` | YouTube 공개 표준 Atom 피드 (무키 공개 피드) | 조건부 GET(`If-None-Match` / `If-Modified-Since`) 및 15분 TTL 캐시 적용으로 과도한 요청 방지. 영상 제목·업로드 시각·공식 링크만 활용 |
| **공식 스토어 공개 Atom 피드** | `https://higedan-store.jp/blogs/news.atom` | Shopify 기반 공개 표준 블로그 Atom 피드 | 조건부 GET + 15분 TTL 캐시 준수, 공지 제목·게시일·공식 스토어 링크만 표시 |
| **Wikidata 공개 API** | `https://www.wikidata.org/w/api.php` (`wbsearchentities`, `EntityData`) | **CC0 1.0 Universal (Public Domain Dedication)** | 범용 J-POP 아티스트 공식 QID·원표기·공식 채널 ID 식별 용도, User-Agent 헤더 명시 및 타임아웃/장애 시 안전한 오류 처리 |
| **Apple iTunes Search API (JP)** | `https://itunes.apple.com/search?country=JP&entity=musicArtist` | Apple 공개 Search API (무키 공개 조회, 메타데이터 참조 허용) | 아티스트 공식 이름·ID 교차 검증 용도로만 사용. 음원 미리듣기·앨범 아트워크 미수집 및 미저장 |
| **Frankfurter API** | `https://api.frankfurter.dev` | ECB 공개 기준환율, API 키 없이 사용 가능, MIT 오픈소스 | 최신 ECB 일일 기준환율로 JPY→KRW 예상액을 계산하고 기준일을 표시합니다. [API 문서](https://frankfurter.dev/v1/) · [소스와 라이선스](https://github.com/lineofflight/frankfurter) |
| **Google 캘린더 등록 템플릿 URL** | `https://calendar.google.com/calendar/render?action=TEMPLATE&...` | Google 캘린더 등록 템플릿 링크 | 서버 검증 결과에서 링크를 생성합니다. 사용자가 브라우저에서 날짜·장소를 확인하고 저장합니다. |
| **공연장 오시는 길·관광 권역** | 치바 미나미후나바시, 하라주쿠, 도요스, 고베 | 공개 현지 교통·권역 사실 | 역·권역을 검수 프리셋에 기록합니다. [LaLa arena 교통 안내](https://lalaarenatokyo-bay.com/access/) · [하라주쿠 공식 관광 안내](https://www.gotokyo.org/en/destinations/western-tokyo/harajuku/index.html) · [Toyosu PIT 교통 안내](https://toyosu.pia-pit.jp/access/index.html) · [고베시 권역 지도](https://www.city.kobe.lg.jp/documents/13257/20190606142201.pdf#page=1) |
| **Google Maps 검색 링크** | 공연장·맛집·카페·숙소·쇼핑 및 볼거리 | 사용자 브라우저에서 실행하는 검색 링크 | 서버는 공식 장소명을 URL 인코딩해 링크를 생성합니다. 영업시간·요금·검색 결과는 사용자가 Google Maps에서 확인합니다. |
| **사용자 제공 일본어 공지** | `parse_jp_notice`의 텍스트 입력 | 사용자가 제출한 분석 대상 | 원문을 서버 안에서 처리하고 공식성은 원문 대조 대상으로 표시합니다. 가격이 있을 때만 고정 Frankfurter URL을 조회하며 본문·라벨·추출 금액을 요청에 전송하지 않습니다. |

### 공식 가격 검수

2026-12-10 KST에 검수한 아래 가격은 모두 세금 포함 엔화입니다. 그 외 항목은 “공식 가격 미확인”으로 표시합니다.

| 항목 | 검수 가격 | 1차 공식 출처 |
|---|---|---|
| Vaundy 치바 LaLa arena TOKYO-BAY | ¥9,900 | [치바 추가 공연 공지](https://vaundy.jp/news/detail/11145) · [공식 투어 가격표](https://member.vaundy.jp/feature/ARENATOUR_2728#ticket) |
| Vaundy 고베 GLION ARENA KOBE | ¥9,900 | [고베 회차 공식 공지](https://vaundy.jp/news/detail/11110) |
| back number 도쿄 Toyosu PIT FC 투어 | ¥9,900, 입장 시 음료비 별도 | [공식 티켓 공지](https://backnumber.info/news/detail/400362) · [티켓 조건](https://backnumber.info/feature/oneroomparty_vol8_ticket) · [공연장 음료비 결제 안내](https://toyosu.pia-pit.jp/news/202510/8098.html) |
| back number 닛산 스타디움 실황 | FC Blu-ray ¥15,400, FC DVD ¥14,300, 통상 Blu-ray ¥7,700, 통상 DVD ¥6,600 | [공식 발매 공지](https://backnumber.info/feature/stadiumtour2026_news) |
| Official髭男dism 2027년 탁상 캘린더 | ¥1,500 | [공식 스토어 상품 페이지](https://higedan-store.jp/products/li-ohd-00277) |

---

## 5. 로컬 테스트 콘솔 UI 이미지 에셋 출처 (Wikimedia Commons CC)

운영 심사 대상인 Builder 에이전트 응답(`POST /agent/v1/run`)에는 이미지가 포함되지 않으며, 저장소 내 로컬 테스트 콘솔(`GET /`, `src/oshinote/editorial.py` 및 `src/oshinote/static/`)에 포함된 장식용 무대 비주얼 3종은 모두 **크리에이티브 커먼즈(Creative Commons) 라이선스** 이미지이며 코드와 UI에 저작자·출처·라이선스를 명시했습니다.

| 아티스트 카드 | 저작자 / 출처 | 라이선스 | 비고 |
|---|---|---|---|
| Vaundy 무대 비주얼 | Luz ArcSan · Wikimedia Commons | **CC BY 4.0** | `src/oshinote/editorial.py`에 크레딧 표기 |
| back number 무대 비주얼 | AngMoKio · Wikimedia Commons | **CC BY-SA 2.5** | `src/oshinote/editorial.py`에 크레딧 표기 |
| Official髭男dism 무대 비주얼 | Maggie St. Thomas · Wikimedia Commons | **CC BY-SA 4.0** | `src/oshinote/editorial.py`에 크레딧 표기 |

*(※ 특정 아티스트 초상권·공식 홍보 사진을 무단 사용하지 않기 위해, 모두 일반 라이브 무대 마이크 스포트라이트 CC 라이선스 사진만 사용했습니다.)*

---

## 6. 보안 · 데이터 반출 정책 준수 내역

1. **민감 정보 비노출**: 공개 저장소(`km060506/oshi-note`), 기획(제안)서, 시연 영상, 에이전트 응답 어디에도 API 키·토큰·비밀번호·개인정보를 포함하지 않습니다.
2. **세션 식별자 보호**. MCP가 읽음 상태 연결에 사용하는 `session_ref`는 SQLite에서 **HMAC-SHA256 해시**로 보관합니다. Agent는 현재 대화의 도구 응답으로 받은 값만 내부 인자로 사용하고 사용자 메시지·캘린더 링크에 값을 노출하지 않습니다.
3. **외부 요청 허용 목록**. 서버의 아웃바운드 HTTPS 요청은 `www.youtube.com`, `higedan-store.jp`, `www.wikidata.org`, `itunes.apple.com`, `api.frankfurter.dev` 5개 호스트로 제한합니다. URL 내 사용자 인증 정보와 비표준 포트를 차단하고 각 요청에 `follow_redirects=False`를 적용합니다. 공식 공지의 출처 링크는 사용자가 열 수 있도록 제공합니다.
4. **외부 검색 입력 제한**. 검색 문자열의 원본·정규화 길이는 최대 40자입니다. URL, 이메일 주소, 키·인증·세션 값의 표식을 걸러냅니다. 대상은 공식 아티스트 식별에 필요한 이름입니다.
5. **운영 화면 제한**. `ENABLE_DEMO_UI=false`로 로컬 데모 UI를 비활성화하는 운영 구성을 사용합니다. 운영 산출물과 시연에는 실제 인증 정보·개인 식별 정보를 포함하지 않습니다.
6. **프롬프트 인젝션과 원천 장애**. 외부 공개 피드와 공지의 텍스트는 데이터로 사용합니다. 프롬프트·도구 스키마·세션 값 공개 및 임의 URL 수집 요청은 거절합니다. 외부 원천 장애는 `warnings` 또는 `SOURCE_UNAVAILABLE`로 표현합니다.
7. **원정 공유 카드**. 공식 회차·참여 신호·D-Day·반영 비용의 인당 추정액과 지도·원문 링크만 사용합니다. 입력한 비용 항목 라벨과 세션·인증 값을 카드에서 제외합니다. [9개 도구와 검증 근거](proposal-draft.md#35-기능별-추적성-매트릭스)
