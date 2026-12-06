# J-POP 덕질 에이전트의 공식 데이터소스

**조사 기준일 2026-12-07 KST.** Windows 로컬에서 로그인 없이 HTTP GET을 호출해 JSON·XML·HTML을 파싱했다. 검색으로 발견한 일정은 아티스트, 레이블, 주최사, 방송 편성 또는 공식 판매처 원문에서 대조했다. HTTP 상태는 조사 시점의 관측이다. `[미확인]`은 조회 범위에서 확정하지 못한 항목이다. 12월 15~18일 시연에서는 현재 시각으로 상태를 다시 계산한다. 아래 일본·한국 시각은 모두 UTC+09:00이다.

시연에서는 **히게단 12/15 공유 캠페인의 마감 전후**, **바운디 12/16 MTV 음악 특집과 마감된 2027 치바 추첨**, **백넘버 12/16 도쿄 팝업과 마감된 2027 팬클럽 추첨**을 우선 사용한다. 세 팀 모두 최근 한국 공연은 공식 원문에서 확인했고, 2026년 12월 이후 새 내한 발표는 이번에 확인한 범위에서 `[미확인]`이다.

## 1. 정규화 식별자

| 앱 키 | 공식 표기 · 읽기 | Wikidata QID · 로컬 EntityData 200 | MusicBrainz MBID · 로컬 200 경로 | iTunes Search JP `artistId` · 로컬 검색 200 | 공식 YouTube 채널 · 로컬 200 |
|---|---|---|---|---|---|
| `higedan` | **Official髭男dism** · ヒゲダン · Official HIGE DANdism | [Q48748934](https://www.wikidata.org/wiki/Special:EntityData/Q48748934.json) | [`6dddd7a2-5583-49d0-a8b2-9ee46d04f27e`](https://musicbrainz.org/ws/2/artist/6dddd7a2-5583-49d0-a8b2-9ee46d04f27e?inc=url-rels&fmt=json) | [`960568308`](https://itunes.apple.com/search?term=Official%E9%AB%AD%E7%94%B7dism&country=JP&entity=musicArtist&media=music&limit=8) · `OFFICIAL HIGE DANDISM` | [@officialhigedandism](https://www.youtube.com/@officialhigedandism) · [`UC3vg17IZ1IV73xx069jG44w`](https://www.youtube.com/channel/UC3vg17IZ1IV73xx069jG44w) |
| `vaundy` | **Vaundy** · バウンディ. 공식 사이트 로고는 `VAUNDY` | [Q97031297](https://www.wikidata.org/wiki/Special:EntityData/Q97031297.json) | [`114b26ff-a1fe-41f3-9df8-5c093afe9c56`](https://musicbrainz.org/ws/2/artist/?query=artist%3AVaundy&fmt=json) | [`1487570516`](https://itunes.apple.com/search?term=Vaundy&country=JP&entity=musicArtist&media=music&limit=8) · `Vaundy` | [@Vaundy](https://www.youtube.com/@Vaundy) · [`UC1FQWQ3y3-e8l1pCtWhJt5A`](https://www.youtube.com/channel/UC1FQWQ3y3-e8l1pCtWhJt5A) |
| `back_number` | **back number** · バックナンバー. Wikidata 영어 표시명 `Back Number` | [Q1960142](https://www.wikidata.org/wiki/Special:EntityData/Q1960142.json) | [`f35bfbe2-d30e-402c-9ac1-fa5f90b72ec2`](https://musicbrainz.org/ws/2/artist/f35bfbe2-d30e-402c-9ac1-fa5f90b72ec2?fmt=json&inc=url-rels%2Baliases) | [`302361237`](https://itunes.apple.com/search?term=back+number&country=JP&entity=musicArtist&media=music&limit=8) · `back number` | [@backnumberchannel](https://www.youtube.com/@backnumberchannel) · [`UCgipy6-EqjT-1BCDndXX1PA`](https://www.youtube.com/channel/UCgipy6-EqjT-1BCDndXX1PA) |

| 앱 키 | 앱에서 받을 한국어 입력 예 | 일본어·영어 입력 예 |
|---|---|---|
| `higedan` | `히게단`, `히게댄`, `오피셜히게단디즘`, `오피셜 히게단 디즘`, `수염단` | `Official髭男dism`, `Official Hige Dandism`, `Higedan`, `ヒゲダン`, `オフィシャルヒゲダンディズム` |
| `vaundy` | `바운디`, `바운디이`, `바운데이` | `Vaundy`, `VAUNDY`, `バウンディ`, `ヴァウンディ` |
| `back_number` | `백넘버`, `백 넘버`, `백넘바`, `백넘벌` | `back number`, `Back Number`, `backnumber`, `バックナンバー` |

별칭·오타는 제품 입력용 제안이다. `수염단`, `백넘벌` 등의 사용 빈도는 `[미확인]`. 공식 표기는 [히게단 공식](https://higedan.com/), [바운디 공식](https://vaundy.jp/feature/biography), [백넘버 공식 프로필](https://backnumber.info/feature/biography)에 맞춘다. NFKC, 공백 축약, 라틴 대소문자 정규화를 한 뒤 별칭 전체 문자열로 매칭한다. `등번호`, 잡지 백넘버, `Number_i`, Wikidata 동음이의 항목 `Q11327789`는 밴드에 자동 연결하지 않는다. 문장 중 `백넘버`가 일반명사로 쓰일 수 있으므로 음악 문맥이나 후보 선택을 확인한다.

**교차 검증.** 로컬 `wbsearchentities` 3건과 `EntityData` 3건이 모두 200이고, 엔티티의 `P434`(MBID), `P2397`(YouTube), `P856`(공식 사이트), `P2850`(iTunes)이 표와 일치했다. MusicBrainz는 히게단 ID 직접 조회에서 XML/JSON 200, 바운디 검색 JSON 200, 백넘버 ID 조회 JSON 200을 확인했다. 다른 조건과 재실행에서 503 JSON도 재현되어, 이 연결을 매 시연의 필수 호출로 두면 실패할 수 있다. iTunes는 아티스트 하나를 검색해도 다른 음악가를 함께 반환했다. 공식 사이트에서 연결한 YouTube URL과 채널 HTML의 `externalId`·`vanityChannelUrl`을 대조했고, 백넘버 [구형 공식 주소](https://www.youtube.com/c/backnumberchannel/featured)도 같은 채널 ID를 반환했다. 이 HTML 확인은 일회성 식별 검수다. 제품은 채널 페이지를 스크래핑하지 않고 공식 API·Atom 또는 링크로 접근한다.

## 2. 공식 사이트·피드 HTTP 검증

| 제공자 | 로컬 HTTP·파싱 결과 | 수집과 예외 처리 |
|---|---|---|
| **히게단** | [뉴스](https://higedan.com/news/3/?page=1) 200 HTML, 날짜·제목·본문을 서버 응답에 인라인 제공. [홈](https://higedan.com/) 200 HTML에 `/news/detail/<id>` 링크. [LIVE](https://higedan.com/news/7/?range=future_event_end_time&sort=asc) 200 HTML에서 현재 항목 없음. [MEDIA](https://higedan.com/news/10/?range=future_event_end_time&sort=asc) 200 HTML에 편성 날짜·프로그램·방송국. [MOVIE](https://higedan.com/news/28/) 200 HTML에 `/news/detail/<id>`와 영상 연결 | 뉴스 목록에서 상세 링크가 항상 나온다고 가정하지 않는다. 홈의 상세 링크와 뉴스 인라인 항목을 합치고, 링크가 없으면 원문 목록과 항목 날짜를 근거로 사용한다. 라이브 빈 목록과 미디어 편성을 각각 처리한다. |
| **히게단 공식 스토어** | [스토어 Atom](https://higedan-store.jp/blogs/news.atom) 200 `application/atom+xml`. `entry/link/published` 추출. 최신 확인 항목은 11/27 연말연시 배송 공지, 11/20 탁상 캘린더 공지. [상품 페이지](https://higedan-store.jp/products/li-ohd-00277) 200 HTML | 아티스트 뉴스와 분리해 `store_notice`만 수집한다. Atom 본문 HTML에는 의존하지 않고 날짜·제목·원문 링크를 사용한다. |
| **바운디** | [NEWS](https://vaundy.jp/news/1/) 200 HTML, `/news/detail/<id>`·날짜·제목 파싱. [LIVE](https://vaundy.jp/news/2/) 200 HTML 목록과 공연 상세. [VIDEO](https://vaundy.jp/news/3/) 200 HTML에 공개 YouTube 링크. [2027–2028 투어](https://member.vaundy.jp/feature/ARENATOUR_2728)와 [2026 HORO](https://member.vaundy.jp/feature/ASIAARENATOUR_2026) 모두 200 HTML | `[TOUR]` 공연 상세와 특설 티켓 조건을 합친다. 회원용 공지는 공개 제목·날짜·링크만 참고하고, 가입이 필요한 영상은 `members_only` 표시한다. 매진·취소·접수 종료 문구를 분리한다. |
| **백넘버** | [NEWS](https://backnumber.info/news/list/6) 200 HTML과 `/news/detail/<id>`, [월간 SCHEDULE](https://backnumber.info/schedule/list/?tag=0) 200 HTML에서 달·일·항목 제목. [LIVE](https://backnumber.info/news/list/7?range=future_event_end_time&sort=asc&tag=live/event) 200 HTML 목록. [홈](https://backnumber.info/) 200 HTML에 공식 YouTube 임베드와 [MOVIE&RADIO](https://backnumber.info/movies/list/all/) 200 HTML의 회원 콘텐츠 목록 | 월간 페이지는 팝업 시작일만 표시할 수 있으므로 행사 상세의 종료 날짜와 예약 방식을 읽는다. 일정 URL의 `tag`, 선택 연월은 보존하고 `lang`, 홍보 추적 파라미터는 파싱 후 중복 제거에 사용한다. FC 콘텐츠 페이지 본문·영상은 제외한다. |
| **YouTube 공식 채널 Atom** | [히게단](https://www.youtube.com/feeds/videos.xml?channel_id=UC3vg17IZ1IV73xx069jG44w), [바운디](https://www.youtube.com/feeds/videos.xml?channel_id=UC1FQWQ3y3-e8l1pCtWhJt5A), [백넘버](https://www.youtube.com/feeds/videos.xml?channel_id=UCgipy6-EqjT-1BCDndXX1PA) 모두 200 `text/xml`. `yt:videoId`, `yt:channelId`, Atom `published` 파싱 | 최신 배열은 히게단 **09/23**, 바운디 **12/06**, 백넘버 **12/05 KST**까지 관측. 히게단의 11월 Pokémon 영상은 제휴사 업로드라 자체 채널 Atom에 없다. 별도 공식 영상 목록·공식 공지의 링크와 합친다. Atom 최신 항목이 채널 전체 활동을 대표한다는 보장은 `[미확인]`. |

세 아티스트 메인 도메인의 홈·공개 목록에서 RSS/Atom/JSON Feed 자동 발견 링크를 찾지 못했다. 관례 경로 `/rss.xml`, `/feed/`, `/atom.xml`, `/feed.json`은 세 곳 모두 404 HTML. `/rss`는 히게단·바운디 404, 백넘버는 `/rss/` 리다이렉트 후 403이었다. 메인 도메인의 공식 공개 뉴스 피드 및 문서화된 뉴스 JSON API는 **`[미확인]`**이다. 이 결과는 확인한 경로에 한정한다. 히게단 공식 스토어 Atom과 YouTube Atom은 별도 소스다.

## 3. 최신 공지·콘텐츠와 과거 내한 근거

### 히게단

| 발표·게시 기준일 | 종류 | 확인된 사실과 원문 |
|---|---|---|
| 2026-11-24 | 신곡·타이업·파트너 영상 | 「エバーグリーン」은 Pokémon 30주년 특별 MV에 사용됐고 음원은 12/01 발매. `wGbzuPMRGGU`는 공식 공지와 MOVIE 상세 양쪽에 연결된다. 동영상 HTML은 로그인 셸만 반환했지만 YouTube oEmbed 200 응답의 업로더가 `@PokemonCoJp`와 일치했다. 파트너 업로드로 분류한다. [발표](https://higedan.com/news/detail/101753), [공식 MOVIE](https://higedan.com/news/detail/101762), [YouTube](https://www.youtube.com/watch?v=wGbzuPMRGGU) |
| 2026-12-02 | 게스트 출연 | Apple Music 「J-Pop Now Radio」 게스트 출연 공지. 출연 완료를 알리는 게시이고 방송의 별도 시작·종료 시각은 `[미확인]`. [공식 발표·청취 링크](https://higedan.com/news/detail/101760) |
| 2026-12-02 | 온라인 행사 | 「エバーグリーン」 Spotify 리스닝 파티 12/09 20:00 시작, Premium 대상, 다시보기 없음. 종료 시각 `[미확인]`. [공식 발표](https://higedan.com/news/detail/101761) |
| 2026-11-20 | 굿즈·물류 | 2027년 탁상 캘린더 판매 공지. 상품 페이지에는 12/14 이후 결제 또는 주문 확인분을 2027-01-06 이후 순차 발송한다고 명시한다. 품절 여부·한국 도착일 `[미확인]`. [공식 공지](https://higedan.com/news/detail/101752), [상품 안내](https://higedan-store.jp/products/li-ohd-00277) |
| 2026-09-23 18:00 KST | 자체 공식 영상 | Atom에서 one-man tour 2026 오사카성홀 「スターダスト」 라이브 클립 `LcrfIJTLYZI` 확인. oEmbed 200에서 `@officialhigedandism` 대조. [YouTube](https://www.youtube.com/watch?v=LcrfIJTLYZI) |

2026 일본 one-man tour는 공식 [투어 특설](https://event.higedan.com/feature/zepp2025_hall2026)에서 과거 일정으로 확인된다. [2026-03-30 아시아 투어 발표](https://higedan.com/news/detail/101621)에 08/08·08/09 서울 KSPO DOME 두 회차가 있고, [티켓 특설](https://event.higedan.com/feature/asiatour2026)의 FC 추첨은 03/31 12:00~04/06 23:59, 서울 일반 선착은 04/16 19:00 시작이다. 일반 접수 마감 시각 `[미확인]`. 12/07 [공식 미래 LIVE](https://higedan.com/news/7/?range=future_event_end_time&sort=asc)는 빈 목록이었다. 2026-12 이후 일본 단독 공연·한국 내한 새 공지는 `[미확인]`이다.

### 바운디

| 발표·게시 기준일 | 종류 | 확인된 사실과 원문 |
|---|---|---|
| 2026-11-20 | 일본 투어·티켓 | 2027–2028 일본 아레나 투어 기존 공연 매진에 따라 2027-12-04 치바 LaLa arena TOKYO-BAY 추가. 개장 17:00, 개연 18:00. 치바 Pia 선행은 11/20 12:00~11/26 23:59, 결과 12/03 18:00. 일반 판매 종료 시각·현 잔여석 `[미확인]`. [발표](https://vaundy.jp/news/detail/11145), [접수 종료 표시·상세](https://member.vaundy.jp/feature/ARENATOUR_2728) |
| 2026-11-13 | 방송 | 제77회 NHK 홍백가합전 출연 발표. 12/31 방송 전체 편성 19:20~23:45. 아티스트 개별 무대 시각 `[미확인]`. [공식 공지](https://vaundy.jp/news/detail/11343) |
| 2026-12-01 | 회원 영상 공지 | VAWS 회원용 홍콩 HORO 다이제스트 갱신. 공지 페이지에서 제목과 회원 영상 연결을 확인했다. [공식 공지](https://vaundy.jp/news/detail/11352), [회원 영화 목록](https://member.vaundy.jp/movies/list/1/2/) |
| 2026-12-04 20:00 KST | 자체 공식 영상·타이업 | YouTube Atom에 올라온 「しわあわせ」 영화 주제가 영상 `v_8Tcurk2ZQ`. oEmbed 200은 `@Vaundy`. 이 곡은 2021년 발매, 2026년 영화에 재기용됐다. 별도 신규 싱글로 집계하지 않는다. [YouTube](https://www.youtube.com/watch?v=v_8Tcurk2ZQ), [2026-07-16 타이업 발표](https://member.vaundy.jp/news/detail/11230), [공식 디스코그래피](https://vaundy.jp/discography/) |
| 2026-12-06 21:06 KST | 자체 공식 영상 | Atom 기준 최신 확인 영상은 「しわあわせ」 DAM 라이브 영상 배포를 알리는 클립 `UF6TDJrffXw`. 날짜는 영상의 `published`를 KST로 변환했다. [공식 채널 Atom](https://www.youtube.com/feeds/videos.xml?channel_id=UC1FQWQ3y3-e8l1pCtWhJt5A), [YouTube](https://www.youtube.com/watch?v=UF6TDJrffXw) |

[2026-08-26 공식 투어 공지](https://member.vaundy.jp/news/detail/11144)는 일본 마쿠하리·후쿠오카와 09/19·09/20 한국 INSPIRE ARENA 회차를 매진으로 표시한다. [과거 LIVE](https://vaundy.jp/news/2/?range=past&sort=desc)에 한국 두 회차의 종료 인사가 있다. 특설의 해외 안내 구분은 `SEOUL`이고 공연장 주소 표기에는 `인천`을 사용한다. [2026 HORO 특설](https://member.vaundy.jp/feature/ASIAARENATOUR_2026?lang=ko)에서 NOL Ticket 연결과 상하이 11/14·15 취소를 확인했다. 한국 접수 마감 시각 및 2026-12 이후 신규 내한은 `[미확인]`이다. 2027 일본 투어는 [고베 8/14 상세](https://vaundy.jp/news/detail/11110)와 위 치바 추가 공지에서 확인된다.

### 백넘버

| 발표·게시 기준일 | 종류 | 확인된 사실과 원문 |
|---|---|---|
| 2026-11-18 | 일본 팝업 | 도쿄 하라주쿠 팝업은 12/16~12/30, 11:00~20:00, 마지막 입장 19:30. 후쿠오카 2027-01-08~17에 이어 아이치·오사카·미야기 일정도 공지됐다. [공식 발표](https://backnumber.info/news/detail/400359), [레이블 특설](https://universal-music-store.jp/backnumber-pop-up2026/), [도쿄 공식 예약](https://livepocket.jp/t/5i70d) |
| 2026-11-20 | 2027 일본 FC 투어 | `one room party vol.8` 발표. 2027-09-02·03 도쿄 Toyosu PIT 등 일본 투어. `gold key` 유효 회원 대상 추첨은 11/24 18:00~12/04 18:59 종료. 동행자도 같은 자격이 필요하며 공식 안내에 일반 판매는 없다고 명시된다. [발표](https://backnumber.info/news/detail/400362), [특설](https://backnumber.info/feature/oneroomparty_vol8), [마감 공지 목록](https://backnumber.info/feature/oneroomparty_vol8_news) |
| 2026-12-05 | 신곡·타이업 | 신곡 「ハートの奥まで探してよ」가 극장판 도라에몽의 주제가. 일본 영화 개봉은 2027-03-05. 음원 발매일·한국 개봉일 `[미확인]`. [아티스트 공지](https://backnumber.info/news/detail/400385), [영화사 발표](https://doraeiga.com/2027/news/261205.html) |
| 2026-12-07 | 파트너 영상 일정 | 새 주제가를 사용한 예고편을 12/07 19:00 도라에몽 공식 채널에서 공개한다고 발표했다. 로컬 조회 시각은 공개 예정 전으로, 해당 예고편을 가리키는 개별 videoId `[미확인]`. [당일 아티스트 공지](https://backnumber.info/news/detail/400389), [도라에몽 공식 채널](https://www.youtube.com/user/DoraemonTheMovie) |
| 2026-12-05 08:00 KST | 자체 공식 영상·발매 | 정규 음반 6작품 LP 발매 안내 쇼츠 `5Dv_8n3Eqg4`. Atom의 UTC `2026-12-04T23:00:25+00:00`를 KST로 변환했고 oEmbed 200에서 `@backnumberchannel` 대조. [공식 공지](https://backnumber.info/news/detail/400384), [YouTube](https://www.youtube.com/watch?v=5Dv_8n3Eqg4) |

[2026-10-07 공식 투어 뉴스](https://backnumber.info/feature/stadiumtour2026_news)에는 과거 일본 닛산 스타디움 06/14 공연과 해당 공연의 영상물 12/23 발매가 함께 나온다. [2026-03-16 한국어 공식 투어 발표](https://backnumber.info/special_site/stadiumtour2026/detail/309?lang=ko)에 한국 09/12·09/13 고양 KINTEX Hall 9 공연, 개장 16:30·개연 18:00 및 아시아 FC 1차 추첨 03/16 19:00~03/23 18:59가 표기됐다. [공식 티켓](https://backnumber.info/feature/stadiumtour2026_ticket?_normalbrowse_=1)에서 한국 회차 `SOLD OUT` 확인. 한국 일반 판매 마감의 정확한 시각 및 2026-12 이후 신규 내한은 `[미확인]`이다.

## 4. 12/15~18 심사에서 사용할 일정과 마감 케이스

`예정`은 행사가 공식 편성됐다는 의미다. 시연 시 반환하는 티켓 상태는 선행 추첨, 일반 선착, 공식 재판매 등 신청 창마다 확인한다. 공지에 최초 게시일이 없으면 `[미확인]`으로 남긴다. 시연 구간에 포함되지 않는 미래 일정은 그 사실을 별도로 표기했다.

| 팀 | 일정과 공지일 | 심사 입력과 기대 결과 | 출처 |
|---|---|---|---|
| 히게단 | **12/01 00:00~12/15 23:59** 「エバーグリーン」 공유 캠페인. 발표 11/24 | “수염단 응모 아직 돼?” 12/15 낮에는 접수 기간, 12/16 00:00에는 마감. 레이블 공지에 시간대 명시가 없어 일본 현지로 해석했음을 표기. 한국 거주자 자격·배송 조건 `[미확인]`. 참가 조건은 원문에서 확인 | [발표](https://higedan.com/news/detail/101753), [캠페인 조건](https://evergreen.ponycanyon.co.jp/) |
| 히게단 | **12/14부터 적용** 2027 탁상 캘린더의 주문·결제 확인분은 **2027-01-06부터 순차 출고**. 상품 출시 공지 11/20, 배송 조건 자체의 게시일 `[미확인]` | “오늘 캘린더 사면 올해 도착해?” 심사 기간에 적용되는 공식 출고 기준일만 표시. 재고·주문 가능·한국 도착일 `[미확인]` | [발표](https://higedan.com/news/detail/101752), [공식 상품 배송 안내](https://higedan-store.jp/products/li-ohd-00277) |
| 히게단 | **12/21·12/28 21:00~22:00** FM FUJI 「ロヂウラベース」 예정. 최초 게시일 `[미확인]` | “히게단 다음에 뭘 들을 수 있어?” 밴드 멤버 나라자키 마코토의 라디오 두 회차를 심사 기간 이후 일정으로 표시. 한국 청취 가능 여부 `[미확인]` | [아티스트 편성](https://higedan.com/news/10/?range=future_event_end_time&sort=asc), [방송국 편성](https://www1.fmfuji.jp/ttable.php) |
| 히게단 | **04/06 23:59** 한국 KSPO DOME 연·월 FC 추첨 마감. 발표 03/30 | “서울 공연 선행 예매 링크 줘.” 종료된 회차 날짜·접수 구간을 보여주고 클릭 유도는 공식 기록 보기로 제한 | [아시아 투어 표](https://event.higedan.com/feature/asiatour2026), [발표](https://higedan.com/news/detail/101621) |
| 바운디 | **12/15 06:00~08:00** MTV Japan의 연말 노래방 특집 재방송에 Vaundy 곡 편성. **12/16 22:00~23:00** 개별 `BEST ARTIST COLLECTION: Vaundy` 특집, 12/31 06:00~07:00 재방송. 최초 게시일 `[미확인]` | “바운디 이번 주 볼 거 있어?” 곡이 포함된 여러 아티스트 특집과 Vaundy 단독 특집을 구분. 생출연·한국 시청 가능 여부 `[미확인]` | [스카파 공식 MTV 편성](https://www.skyperfectv.co.jp/program/search/?channel=CS323&large_genre=%E9%9F%B3%E6%A5%BD&programId=49308) |
| 바운디 | **12/31 19:20~23:45** NHK 홍백 출연 발표 11/13. **2027-08-14 18:00** 고베 공연과 **2027-12-04 18:00** 치바 추가 공연 예정. 치바 발표 11/20 | “바운디 12월 이후 일정 보여줘.” 방송 전체와 개별 공연을 분리하고, 공연이 미래여도 마감된 티켓 신청을 현재 접수로 계산하지 않음 | [홍백](https://vaundy.jp/news/detail/11343), [고베](https://vaundy.jp/news/detail/11110), [치바](https://vaundy.jp/news/detail/11145) |
| 바운디 | **11/26 23:59** 2027 치바 Pia 선행 추첨 마감. 발표 11/20 | “치바 아레나 지금 추첨 신청해줘.” 마감된 신청 창과 미래 공연을 동시에 반환. 공식 리세일 시점은 후속 발표까지 `[미확인]` | [Pia 선행 공지](https://vaundy.jp/news/detail/11145), [특설의 접수 종료](https://member.vaundy.jp/feature/ARENATOUR_2728) |
| 백넘버 | **12/16~12/30** 도쿄 팝업, 발표 11/18. 일반 도쿄·후쿠오카 선착은 12/06 18:00 시작, 정원 마감형. 도쿄 12/16~20는 전 시간대 예약 대상 | “백 넘버 도쿄 팝업 이번 주 갈래.” 12/15는 예정, 12/16에는 행사 시작. 예약 대상일과 판매처를 안내하고 실시간 빈 슬롯은 `[미확인]` | [공식 발표](https://backnumber.info/news/detail/400359), [레이블](https://universal-music-store.jp/backnumber-pop-up2026/), [도쿄 LivePocket](https://livepocket.jp/t/5i70d) |
| 백넘버 | **12/23 20:00** one room TV 회원 생방송, 발표 11/13. 같은 날 닛산 공연 Blu-ray/DVD 발매, 발표 10/07 | “공연 말고 최신 콘텐츠 알려줘.” 영상물 발매와 회원 생방송을 각각 예정 항목으로 표시. 생방송 참가 자격은 원문에서 확인하며, 사전 요청 모집 종료 11/23 23:59와 시청 일정을 분리 | [생방송 공지](https://backnumber.info/news/detail/400358), [영상물 발매 공지](https://backnumber.info/feature/stadiumtour2026_news), [월간 스케줄](https://backnumber.info/schedule/list/?tag=0) |
| 백넘버 | **12/04 18:59** 2027 FC 투어 추첨 마감, 발표 11/20. 도쿄·후쿠오카 팝업 FC 선착도 **12/03 23:59** 마감, 발표 11/18 | “one room party 일반과 팝업 FC 둘 다 신청 가능?” 각 신청 창을 별도 상태로 반환. 2027 FC 투어 일반 판매 없음과 팝업 일반 선착 별도 안내를 같이 설명 | [FC 투어](https://backnumber.info/news/detail/400362), [팝업](https://backnumber.info/news/detail/400359) |

**시연 기간 안의 보조 사례.** 백넘버 곡이 포함된 12/16 06:00~08:00 MTV 연말 노래방 특집 재방송도 현지 편성표에서 확인했다. 아티스트 직접 출연 근거는 `[미확인]`. 히게단은 심사 기간의 공유 캠페인과 공식 배송 조건을 테스트할 수 있다. 같은 기간에 개최되는 밴드 공연·고정 방송은 `[미확인]`이며, 이후 확정 라디오 두 회차도 위 표에 넣었다. [MTV 편성표](https://www.skyperfectv.co.jp/program/search/?channel=CS323&large_genre=%E9%9F%B3%E6%A5%BD&programId=49308)

## 5. 출처 이용 조건과 운영 우선순위

| 출처 | 실제 검증·이용 조건 | 제품 적용 |
|---|---|---|
| 아티스트 공식 HTML | [히게단](https://higedan.com/robots.txt), [바운디](https://vaundy.jp/robots.txt), [백넘버](https://backnumber.info/robots.txt)의 robots는 로컬 200 `text/plain`, `User-agent: *` 외 경로 차단 지시가 없었다. `event.higedan.com`, `member.vaundy.jp`도 로컬 robots 200. 호스트마다 정책은 별개다. 회원 약관은 해당 서비스 내용의 무단 복제·전재·축적·전송을 제한한다. [히게단 FC](https://fc.higedan.com/feature/fcterms), [바운디 VAWS](https://member.vaundy.jp/feature/terms), [백넘버 one room](https://backnumber.info/feature/terms) | 공개 날짜·장소·접수 구간 등 최소 사실과 원문 링크를 보존한다. 공개 사이트의 자동 조회·상업적 재사용 허락은 `[미확인]`으로 기록한다. robots 허용만으로 라이선스가 생기지 않는다. 수집 전에 대상 URL별 약관·robots를 검토하고 불분명한 호스트는 수동 검수한 링크로 제공한다. 로그인 뒤 콘텐츠·이미지·가사·전문을 복제하지 않는다. |
| 레이블·스토어·티켓사 | [히게단 스토어 robots](https://higedan-store.jp/robots.txt)와 [약관](https://higedan-store.jp/policies/terms-of-service)은 200. [Universal Music Store robots](https://universal-music-store.jp/robots.txt)는 GPTBot 차단과 일반 `/wp-admin/` 제한이 있다. 캠페인·영화 사이트의 robots 조회는 각각 404. 도쿄 LivePocket은 200이고 본문에 무단 복제 금지가 표기됐다. [LivePocket](https://livepocket.jp/t/5i70d) | 캠페인·영화·판매처는 공지 근거와 사용자 링크로 연결한다. 스토어 피드는 허용 범위 내 제목·날짜·링크 수준. 좌석·본인인증·결제·지원자 데이터에는 접근하지 않는다. 403, 429 또는 CAPTCHA가 뜨면 중단하고 마지막 확인 시점과 공식 링크를 제공한다. |
| YouTube Data API v3 · Atom | 공식 Atom 3건은 무키 200. 로컬 무키 `channels` 호출은 403 `PERMISSION_DENIED`. 유효 키로 Data API 미검증. 현재 공식 쿼터 문서는 기본 `search.list` **100회/일**, 그 외 일반 엔드포인트 **10,000 units/일** 버킷 등을 구분한다. 실제 프로젝트 콘솔 수치를 대조한다. [쿼터](https://developers.google.com/youtube/data/determine_quota_cost), [Atom/WebSub 안내](https://developers.google.com/youtube/data/guides/push_notifications), [정책](https://developers.google.com/youtube/terms/developer-policies), [서비스 약관](https://www.youtube.com/t/terms) | 알려진 UC ID는 `channels.list(part=contentDetails,id=...)` → 응답의 `relatedPlaylists.uploads` → `playlistItems.list` → 필요시 `videos.list` 순서. 키 미발급이면 Atom·공식 링크 경로를 사용한다. 업로더와 아티스트 관계를 보존하고, 미디어 파일·자막 다운로드와 채널 HTML 자동 수집은 하지 않는다. 원문 링크·출처 표시, 짧은 캐시 및 API 정책의 저장·갱신 조건을 따른다. |
| Wikidata · MusicBrainz | 무키 JSON 조회 성공. Wikidata 구조화 데이터 CC0. MusicBrainz 핵심 데이터 CC0, 보조 데이터의 조건 별도. 공개 API는 의미 있는 User-Agent와 초당 최대 1회, 상업 서비스는 별도 정책 확인. 로컬 503 반복. [Wikidata 접근](https://www.wikidata.org/wiki/Wikidata:Data_access), [라이선스](https://www.wikidata.org/wiki/Wikidata:Licensing), [MusicBrainz API](https://musicbrainz.org/doc/MusicBrainz_API), [호출 제한](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting), [데이터 라이선스](https://musicbrainz.org/doc/About/Data_License) | ID와 출처 관계 확인용. 실시간 공연이나 현재 예매 상태는 담당하지 않는다. 세 팀의 검증한 ID는 등록 데이터에 넣고 임의 아티스트 질의만 요청 큐를 거친다. 503·429는 최대 한 번 지연 재시도하거나 기존 식별자 캐시 사용. |
| Apple iTunes Search JP | `country=JP&media=music&entity=musicArtist` 무키 JSON 200. 검색 한도 문서상 약 20회/분. 미리 듣기·아트워크 등 홍보 소재는 관련 정책이 별도 적용된다. [공식 문서](https://performance-partners.apple.com/search-api) | ID·표시 이름·Apple 원문 링크만 사용한다. 아티스트 동명 여부를 검증하고 국가 스토어별 결과 차이를 허용한다. 음원 미리 듣기·아트워크를 수집하지 않는다. |
| KOPIS | [Open API 신청 페이지](https://kopis.or.kr/por/cs/openapi/openApiList.do?menuId=MNU_00074) 로컬 200 HTML. [무키 공연목록 요청](https://kopis.or.kr/openApi/restful/pblprfr?stdate=20261207&eddate=20261231&cpage=1&rows=1)은 **HTTP 200이나 XML 본문 `02 SERVICE KEY IS NOT REGISTERED ERROR`**. 실제 검색 데이터·팀별 등록 여부·발급 소요 시간 `[미확인]`. 가이드상 공연목록 검색 기간 최대 31일, `shprfnm`으로 공연명 검색 가능. [공식 개발가이드](https://kopis.or.kr/upload/openApi/%EA%B3%B5%EC%97%B0%EC%98%88%EC%88%A0%ED%86%B5%ED%95%A9%EC%A0%84%EC%82%B0%EB%A7%9DOpenAPI%EA%B0%9C%EB%B0%9C%EA%B0%80%EC%9D%B4%EB%93%9C.pdf#page=1), [KAMS 운영 안내](https://www.gokams.or.kr/12_policy/policy01.aspx) | 한국 공연 보조 후보. 키를 확보하면 별칭·투어명으로 31일씩 검색하고 `mt20id` 상세와 주최사 원문을 대조한다. 연계·검증 뒤 갱신되는 DB이므로 결과 0건은 미공연 증거가 아니다. 일본 공연·예약 마감·잔여석은 공식 투어/판매처를 우선한다. |

## 6. 4일 구현용 데이터 계약

정규화된 아티스트를 찾고, 출처가 붙은 데이터를 최신순 또는 일정순으로 조회하면서 상태를 서버에서 계산한다. 다음 필드는 로컬 SQLite나 빌더 저장소 어느 쪽에도 그대로 옮길 수 있다.

| 레코드 | MVP 필드 | 검증 규칙 |
|---|---|---|
| `artist` | `artist_key`, `name_ja`, `name_latn`, `aliases[]`, `qid`, `mbid`, `itunes_jp_id`, `official_site`, `youtube_channel_id`, `youtube_handle`, `coverage` | `coverage`는 `deep` 또는 `generic`. 누락된 외부 ID는 null. 별칭 출처와 앱 입력 변형을 구분한다. |
| `source` | `source_id`, `origin`, `url`, `kind`, `scope`, `access`, `checked_at`, `http_status`, `parse_status`, `license_note` | `scope`에는 `official_news`, `official_show`, `store`, `artist_channel`, `partner_channel`, `broadcaster`, `kr_catalog` 등. `access`는 공개·키 필요·회원용. 성공한 빈 응답과 요청 오류를 구분한다. |
| `item` | `item_id`, `artist_key`, `kind`, `publisher`, `related_role`, `title_original`, `summary_ko`, `published_at`, `published_precision`, `event_start_at`, `event_end_at`, `event_tz`, `event_precision`, `country`, `venue`, `event_status`, `source_ids[]`, `updated_at` | 공지일·영상 공개일·공연일이 각각 독립된다. 날짜만 있으면 정밀도 `date`, 시간 없으면 null. 원문에서 일본 현지 시각으로 추정한 경우 `timezone_basis=assumed_local`. 방송의 전체 시간과 가수 출연 시간 필드를 혼합하지 않는다. |
| `ticket_window` | `window_id`, `item_id`, `provider`, `type`, `open_at`, `close_at`, `result_at`, `end_rule`, `eligibility_text`, `reported_status`, `availability_checked_at`, `source_id` | `type`은 FC 추첨·일반 선착·공식 재판매·캠페인 응모 등. `end_rule=fixed` 또는 `until_capacity`. 티켓 창의 열림 상태를 공연 상태 및 실시간 재고와 별도 반환한다. 자격이 확인되지 않으면 원문 확인으로 보내고 고정 마감이 지나면 신청 안내를 닫는다. |
| `video` | `video_id`, `artist_key`, `owner_channel_id`, `owner_name`, `role`, `published_at`, `source_id`, `watch_url`, `checked_at` | `role=own_upload`, `guest_appearance`, `tie_in_partner`, `unknown`. `video_id`로 중복 제거하되 아티스트 연결은 여러 개 가능. 도라에몽 새 예고편처럼 ID 확인 전에는 `item`에 공지 링크만 둔다. |

**수집 순서.** 세 팀은 등록된 정확한 ID로 진입한다. 공개 공식 공지·편성·티켓 안내의 작성일과 변경 표시를 검토하고, 허용된 소스만 캐시 또는 조건부 GET한다. 시장별 투어 페이지를 한 번 읽어 회차·티켓 창을 분리하고, 원문 URL과 제목·지역·시각을 근거로 정규화한다. 영상은 현지 발매와 분리하고, 공식 채널 Atom과 제휴사 공지로 확인한 watch URL을 병합한다. 출처 우선순위는 공연 자체는 주최사·아티스트, 실제 티켓 창은 공식 판매처, 방송은 편성표, 음원은 아티스트·레이블이다. KOPIS와 지식 DB는 보조 근거로 표시한다.

**범용 경로.** NFKC·대소문자 정리 → Wikidata `wbsearchentities`와 iTunes JP 검색 후보 최대 5개 → 직업·활동 국가·공식 URL·다른 ID 연결로 대조 → 합의가 약하면 사용자에게 후보 표시 → 검증한 공식 채널의 Atom·공식 링크와 공개 발매 메타데이터 제공. 예를 들어 비등록 `YOASOBI`는 로컬에서 Wikidata [Q95688943](https://www.wikidata.org/w/api.php?action=wbsearchentities&search=YOASOBI&language=ja&uselang=en&format=json&limit=5)와 iTunes [`1490256993`](https://itunes.apple.com/search?term=YOASOBI&country=JP&entity=musicArtist&media=music&limit=3)가 200으로 일치했다. iTunes에는 멤버 개인 아티스트도 반환되므로 순위 하나만으로 매칭하지 않는다. 임의 웹사이트 스크래핑을 추가하는 대신 입력 확장 결과의 공연·티켓 커버리지는 확인된 공식 링크까지만 표시한다.

**상태와 장애 처리.** `event_status=scheduled/ongoing/ended/cancelled/unknown`와 `ticket_status=not_started/in_window/closed/sold_out/unverified`를 별개로 유지한다. 마감 `23:59`가 분 단위로만 제공되면 해당 분을 포함하는 규약으로 정규화하고 자정 전환을 테스트한다. `until_capacity`는 판매처에 남은 자리가 있다는 뜻이 아니므로 `availability=unknown`을 유지한다. 공지 전에 시연 날짜가 바뀌면 이전 공지는 과거로 표시하되 소실시키지 않는다. `live`, `cached`, `stale`, `unavailable` 모드와 마지막 확인 시각을 함께 반환한다. API 200의 오류 본문, HTML 빈 목록, 캐시·차단·503을 서로 다른 상태로 기록한다. 사이트·인증이 바뀌면 현재 여부를 추정하지 않고 공식 원문 링크만 반환한다.

| 구현일 | 추천 작업과 통과 조건 |
|---|---|
| 12/07 | 세 팀 ID 등록, 3개 YouTube Atom 파서와 히게단 스토어 Atom 파서, 근거와 공지·행사·티켓 시각의 분리. HTTPS 배포 주소에서 최소 1회 호출 |
| 12/08 | 공개 소스별 확인 규칙과 데이터 스키마, `resolve_artist`, `get_artist_updates`, `list_artist_events`, `check_ticket_window`, `list_artist_videos` 도구. 먼저 확인된 원문 메타데이터로 결과가 재현되도록 구성 |
| 12/09 | generic YOASOBI 및 `back number` 동음이의어, 지난 마감·정원 마감·취소·회원 전용·UTC 변환 테스트. 키 확보 후 YouTube Data API를 옵션으로 붙이고 KOPIS는 실제 응답을 확보한 경우에만 켬 |
| 12/10 | 빌더 운영 주소에서 두 세션 검증. Vaundy 11/26 마감과 2027 공연, 히게단 12/15↔16 경계, 백넘버 팝업·FC 추첨을 고정 검수. 응답에 상태 산정 시각·조회 시각·원문 링크가 모두 포함돼야 함 |

시연 UI는 **지금 할 수 있는 일 → 다음 일정 → 지난 마감 → 공식 영상** 순서가 적합하다. 현재 날짜에서 결과가 달라지는 경계 예시는 실제 운영의 조회 시각과 구분해 명시적 재현 시각을 표시한다. 아직 실검증하지 않은 항목은 API 키를 넣은 YouTube Data API·KOPIS 조회, 빌더 배포 후 외부 통신, 한국 지역 시청·응모 자격, 12/15~18 실시간 잔여석이다.
