# 2026 비 마이 에이전트 Builder 공급자 가이드 기술 명세

2026년 12월 7일 공개 문서 기준. 공급자 가이드 95개와 사용자 가이드 48개를 따라가며 확인했다. 공급자 문서와 별도로 대회 공개 규정을 대조했다. Builder 로그인 전에는 팀 설정, 비공개 포팅 MCP, 대시보드 공지, 실제 릴리즈 응답을 시험할 수 없었다. [공급자 가이드](https://docs.be-myagent.ai/provider-guide) · [대회 안내](https://arena.aifactory.space/bemyagent)

## 1. 아키텍처와 제출 주소

**최종 에이전트는 Be My Agent Builder의 카드 플로우로 만들고 릴리즈를 배포한다.** 모델 호출, 프롬프트, 도구 선택과 응답은 Builder가 맡는다. 로컬에서 작성한 데이터 조회·정규화·검증·파일 생성 로직을 재사용하려면 공급자 포팅 가이드가 안내하는 방식대로 MCP 서버로 감싸 연결한다. 단일 REST 데이터 소스는 Builder의 API 요청 카드에 직접 연결할 수도 있다. 단순 플로우에는 자체 MCP가 선택 사항이며, 대회 주제와 실제 작품 기능에 맞춰 선택한다. 공개 가이드가 문서화한 방식은 카드 구성과 MCP 연결이다. 완성된 A2A 서버 등록이나 외부 REST 에이전트 URL을 제출하는 흐름은 공개 문서에 제시되지 않았다. [Agent의 구성](https://docs.be-myagent.ai/provider-guide/concepts/how-agents-work) · [포팅 안내](https://docs.be-myagent.ai/provider-guide/flow/porting) · [API 요청 카드](https://docs.be-myagent.ai/provider-guide/flow/nodes/api-request) · [공급자 FAQ](https://docs.be-myagent.ai/provider-guide/qna)

| 연결 | 누가 누구를 호출하나 | 공개 원문이 확인하는 형식 |
|---|---|---|
| Builder 운영 Agent | 심사 또는 테스트 호출자 → 배포된 릴리즈 | 미공개 릴리즈 주소 `https://<slug>-<hash>.<domain>`, 실제 호출 `POST /agent/v1/run`, JSON, `x-api-key` |
| 팀 MCP | Builder MCP 도구 카드 → 등록한 팀 서버 | Streamable HTTP, 서버에서 제공한 엔드포인트 URL, 외부 등록 시 선택적 인증 헤더 |
| 공개 Agent 상품 | Marketplace 이용자 → 공개 릴리즈 | `https://<slug>.<domain>/agent/v1/run` 형태, Marketplace 상품 이용 권한과 이용자 키. Builder 공급자 키 발급 경로와 별도 |
| 공개 MCP 상품 | Claude·Codex 등 → Marketplace에서 제공한 MCP 서버 | 상품의 연결 주소, `x-api-key`, OAuth 로그인 없음 |
| 포팅 안내 MCP | 개발자 코딩 도구 → 운영사가 제공하는 읽기 전용 안내 도구 | `https://agentflow-porting.mcp.be-myagent.ai/mcp`, Streamable HTTP, Builder 키를 `x-api-key` 또는 `Authorization: Bearer`로 전달 |

출처 [릴리즈 Endpoint 호출](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [Marketplace Agent API](https://docs.be-myagent.ai/user-guide/agent/external-call) · [Marketplace MCP 인증](https://docs.be-myagent.ai/user-guide/faq/mcp) · [포팅 안내 MCP](https://docs.be-myagent.ai/provider-guide/flow/porting)

대회 제출물은 제공 양식 PDF, 5분 이내 실제 시연 영상 링크, Builder에서 생성된 운영 엔드포인트다. 대시보드가 **경로 없는 릴리즈 주소와 전체 POST 호출 주소 중 무엇을 받는지**, 별도 실행 화면과 심사용 키 전달 절차를 이 보고서에서 확인하지 못했다. 두 주소를 구분해 확보하고 대시보드 안내에 맞춰 입력한다. Marketplace 공개 등록은 심사 요건에 포함되지 않는다. 제출 마감은 12월 11일 15:00 KST이며, 제출 버전을 12월 21일 결과 발표까지 실행 가능하게 유지한다. [대회 전용 페이지](https://arena.aifactory.space/bemyagent) · [대회 규칙](https://aifactory.space/ko/competitions/9323/rules) · [참가자 대시보드](https://arena.aifactory.space/bemyagent/dashboard)

## 2. 외부 MCP 규격과 등록

### 2.1 전송과 지원 버전의 증거

- **Builder 외부 서버 등록 규격**은 **Streamable HTTP**다. `MCP URL`에는 실제 엔드포인트를 넣는다. 공식 등록 실습은 `https://mcp.deepwiki.com/mcp`를 인증 헤더 없이 등록하고 도구 세 개를 읽는다. 따라서 공개 무인증 서버는 일반 Builder에서 문서로 확인된다. 모든 서버가 `/mcp` 경로를 써야 한다는 명시는 없다. 연결 시 서버 상태가 `사용 가능`이어야 편집기에서 선택할 수 있다. [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [외부 MCP 실습](https://docs.be-myagent.ai/provider-guide/flow/templates/external-mcp)
- **공식 Marketplace MCP 이용자 실습**은 POST에 `Content-Type: application/json`과 `Accept: application/json, text/event-stream`을 쓰고, JSON-RPC 2.0 `initialize`의 요청 버전으로 `2025-03-26`을 제시한다. `tools/call` 응답 예시는 SSE `event: message`와 JSON-RPC `result.content`다. 응답에 `mcp-session-id`가 있는 서버의 후속 요청에는 `Mcp-Session-Id`를 보낸다고 명시한다. 이 증거는 Marketplace MCP의 문서상 호출 예시다. [MCP 연결 튜토리얼](https://docs.be-myagent.ai/user-guide/tutorials/mcp-connect#verify-with-curl)
- **[확인 필요]** Builder가 팀의 외부 MCP에 실제 제안·협상하는 버전, 최저·최고 지원 버전, `2025-11-25`·`2026-07-28` 호환, 필수 `MCP-Protocol-Version`·`Mcp-Method`·`Mcp-Name`, 초기화 알림과 `GET`·`DELETE` 지원, stateless JSON 응답 수용 여부는 공급자 공개 HTML에서 규정하지 않는다. 구형 별도 HTTP+SSE 엔드포인트의 지원도 확인되지 않았다. 공급자 계정이 있으면 공식 포팅 MCP의 `get_mcp_server_spec`을 먼저 조회하고, 등록과 호출 로그에서 실제 값을 확인한다. [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [포팅 안내 MCP](https://docs.be-myagent.ai/provider-guide/flow/porting)

공식 실습에서 JSON과 SSE를 함께 광고하는 헤더와 POST의 SSE 응답을 확인할 수 있다. Builder가 별도의 레거시 SSE 연결을 지원하는지, Agent의 릴리즈 API가 토큰 단위 SSE를 보내는지는 각각 별도 검증 대상이다. [MCP 연결 튜토리얼](https://docs.be-myagent.ai/user-guide/tutorials/mcp-connect) · [릴리즈 Endpoint 호출](https://docs.be-myagent.ai/provider-guide/testing/endpoints)

### 2.2 등록 방식

| 방식 | 등록 입력과 절차 | 운영 특성 |
|---|---|---|
| 외부 MCP 연결 | 리소스 → MCP Server → 생성 → 외부 MCP 연결 → 이름, 공인 URL, 필요시 인증 헤더 → 연결 | Builder가 도구 목록을 직접 읽는다. `사용 가능`이면 카드에서 선택 가능. 외부 서버의 호스팅과 비용은 팀이 관리. 연결 리소스 자체의 Builder 자원 사용료와 별도 MCP 릴리즈가 없음 |
| Git 소스 빌드 | 이름·Slug·설명, Git URL, ref 기본 `main`, Dockerfile 경로 기본 `Dockerfile`, 비공개 저장소는 PAT, 필요한 환경 변수·시크릿·포트 | MCP 리소스 생성 후 별도 릴리즈·운영자 검수·배포. 운영 중부터 시간당 자원 사용료 |
| 이미지 등록 | 이름·Slug·설명, 레지스트리·이미지·태그, 필요한 레지스트리 자격증명, 환경 변수·시크릿·포트 | Git 방식과 동일한 릴리즈 절차 |

- MCP 이름 2~50자. 외부 연결은 워크스페이스 안에서 이름 중복이 거절된다. 직접 배포용 Slug는 3~40자 소문자·숫자·하이픈, 첫 글자는 소문자, 끝 하이픈·연속 하이픈·예약어 제한, 생성 후 변경·삭제 후 재사용 불가.
- 직접 배포 컨테이너 포트는 1024~65535 중 지정, 8080 제외, 기본 8000. 환경 변수 최대 10개와 시크릿 최대 5개. 환경 변수명은 영문 대문자·숫자·밑줄로 구성하며 `PATH`, `PORT` 및 `AGENTFLOW_`, `KUBERNETES_` 접두사는 제한된다.
- 외부 MCP 연결은 등록 창에서 헤더 이름·값을 최대 10개 저장한다. 저장 값은 다시 표시되지 않는다. 주소·헤더 변경 후에는 서버 상세의 수정에서 저장하면 재확인한다.
- 팀이 Builder에 직접 배포한 MCP는 릴리즈 생성 시 도구 이름·설명·입력 형식이 고정된다. 런타임 정의가 달라진 도구는 목록에서 빠지고 막힌다. 문서는 민감한 값이 든 인자와 결과도 차단한다고 설명한다. 외부 연결에 같은 고정 정책이 적용되는지는 [확인 필요]다.

출처 [MCP Server 등록·릴리즈·보안](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp)

### 2.3 인증과 키 보관

| 자격증명 | 넣는 곳과 사용 대상 | 확인 상태 |
|---|---|---|
| Builder 계정 | 운영자 발급 또는 조직 소유자 초대 이메일로 로그인. Builder 주소 `https://builder.be-myagent.ai` | 공개 문서 확인. 팀별 초대·역할·워크스페이스는 로그인 후 확인 |
| 팀 MCP 인증 | 외부 리소스의 커스텀 헤더 이름·값. MCP 도구 카드 설정에도 추가 헤더와 TLS 검증 설정이 있으며 TLS 검증 기본 켬 | 고정 헤더와 헤더 없는 등록 확인. 온보딩·토큰 갱신을 Builder가 수행하는 외부 MCP OAuth는 [확인 필요] |
| 팀 MCP 내부 외부 API 키 | 직접 배포 시 시크릿, 자체 호스팅 시 해당 호스트의 서버 비밀 저장소로 주입 | 공개 문서는 코드·이미지·저장소·내보낸 JSON에 키를 두지 않도록 안내 |
| 모델 Provider 키 | 워크스페이스 Model Connectors. 등록 후 마지막 네 자리만 표시 | 카드 지시문·입력 텍스트에 넣지 않는다 |
| Builder 릴리즈 호출 키 | 설정 → API 키 또는 Endpoint의 키 관리. 대상 Agent 선택. 키 발급 창에서 한 번만 복사 | `x-api-key`로 공급자 릴리즈 호출. 파일 처리를 하려면 키의 `files` 권한 필요 |
| Marketplace MCP 키 | 내 공간에서 이용 중인 상품을 호출 대상으로 지정 | `x-api-key`. FAQ가 OAuth 없음 명시 |
| 포팅 안내 MCP 키 | Builder 내 Agent·MCP Server 호출 키, 최소 필요 대상 지정 | `x-api-key` 또는 Bearer 허용. 30일·90일·1년 기간이 이 문서에 제시됨 |

출처 [Builder 로그인](https://docs.be-myagent.ai/provider-guide/account/login) · [MCP 도구 설정](https://docs.be-myagent.ai/provider-guide/flow/nodes/mcp-tools) · [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [Model Connectors](https://docs.be-myagent.ai/provider-guide/flow/editor/models) · [릴리즈 호출](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [Marketplace MCP FAQ](https://docs.be-myagent.ai/user-guide/faq/mcp) · [포팅 안내](https://docs.be-myagent.ai/provider-guide/flow/porting)

릴리즈 키와 MCP 인증 키는 역할과 노출 범위가 다르다. 심사용 접근이 필요하면 대회가 지정한 비공개 경로를 확인한다. 기획서·영상에는 비밀번호, API 키, 토큰을 담지 않는다. [대회 규칙](https://aifactory.space/ko/competitions/9323/rules)

### 2.4 도구 발견과 실행

1. 리소스에서 MCP 서버를 등록하고 도구 이름·설명이 정상 조회되는지 확인한다. 도구 목록과 설명은 서버에서 제공된다.
2. 편집기에서 **MCP 도구** 카드를 놓고 서버와 허용할 도구를 선택한다. 도구 선택 칸은 필수다.
3. 카드의 도구 모드를 켜고 `MCP 도구.도구 세트 → 에이전트.도구`로 연결한다. 도구를 호출할 수 있는 모델을 선택하고, 지시문에 요청 유형과 호출할 도구를 구체적으로 적는다.
4. 저장한 플로우를 Playground에서 실행해 실제 도구 결과가 나왔는지 확인한다. 운영 릴리즈에서는 모니터링의 호출 상세로 도구와 오류를 확인한다.

도구 스키마의 Builder 전용 문법, 최대 도구 수·이름 길이·JSON Schema 깊이/크기, `structuredContent`·이미지·파일 리소스 반환 처리는 공개 문서에서 [확인 필요]다. MCP 릴리즈 고정과 에이전트 카드의 도구 선택은 확인된다. 한국어 설명을 명확히 하고, 서버와 Agent에서 허용하는 도구 수를 작게 시작해 등록과 호출을 확인한다. [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [MCP 도구 카드](https://docs.be-myagent.ai/provider-guide/flow/nodes/mcp-tools) · [외부 MCP 실습](https://docs.be-myagent.ai/provider-guide/flow/templates/external-mcp) · [호출 상세](https://docs.be-myagent.ai/provider-guide/flow/editor/traces)

## 3. 운영 Agent API와 제약

### 3.1 비공개 릴리즈 호출

릴리즈 상세 **Endpoint** 영역에서 생성된 전체 POST 호출 주소, 인증, curl 예시를 확인한다. 공급자 문서의 JSON 호출 예시는 아래 값으로 재현할 수 있다. [릴리즈 Endpoint 호출](https://docs.be-myagent.ai/provider-guide/testing/endpoints)

```http
POST /agent/v1/run
Content-Type: application/json
x-api-key: <Builder에서 발급한 이 Agent 호출 키>

{"input_value":"히게단의 새 공식 공지를 알려줘","input_type":"chat","output_type":"chat"}
```

응답은 JSON이며 예시의 답변 텍스트는 `outputs[0].outputs[0].results.message.text`에 있다. `session_id`를 클라이언트가 정해 보내거나 서버가 발급한 값을 다음 요청에 사용한다. 첨부 입력은 공급자 문서의 `files[]`에 `filename`, `mime_type`, `data_base64`를 넣으며 키에 `files` 권한이 필요하다. Marketplace 이용자 API 문서에 나오는 multipart와 HTTPS `file_path`는 별도 API 경로의 문서 근거다. 비공개 릴리즈에서 같은 입력 채널과 수치를 적용할지는 [확인 필요]다. [릴리즈 Endpoint 호출](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [이용자 Agent API](https://docs.be-myagent.ai/user-guide/agent/external-call)

실행 확인에서는 401이면 키 누락·만료·폐기, 403이면 호출 대상 권한, 404이면 경로와 운영 상태, 500이면 모델·도구 오류부터 확인한다. HTTP 200에서도 세션 포화 메시지나 출력 카드 미연결로 결과가 비어 있을 수 있어 본문과 호출 내역을 함께 본다. [릴리즈 오류 안내](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [호출 상세](https://docs.be-myagent.ai/provider-guide/flow/editor/traces)

### 3.2 공개된 수치와 적용 범위

| 적용 범위 | 공식 수치 또는 설정 | 제한의 의미 |
|---|---|---|
| 공급자 릴리즈 API | 같은 IP·같은 호출 주소 분당 600건, API 키당 분당 70건 | 초과 시 429. 동일 IP가 60초에 600건을 초과하면 24시간 급증 차단 |
| 공급자 릴리즈 세션 | 동시 활성 세션 API 키당 2개, Agent당 20개. 최근 요청 후 6분을 활성으로 계산 | 키의 세 번째 새 세션이 HTTP 200이면서 실행 불가 메시지를 받을 수 있다 |
| 공급자 릴리즈 세션 정리 | 마지막 요청 후 6시간 또는 생성 후 24시간 | 종료된 ID 재호출은 409 |
| Marketplace 이용자 Agent API | 키당 60초 70회, 파일 제외 본문 1MB, 파일 최대 5개·각 40MB·합계 200MB | 빈도 초과 429, 본문 초과 413, 파일 조건 위반 422 |
| Builder API 요청 카드 | 응답 최대 100MB, 기다리는 시간 기본 30초 | 카드의 외부 HTTP 호출 설정이다 |
| Builder 에이전트 하네스 | 최대 도구 호출 수, 최대 실행 시간(초), 도구 결과 글자 상한 설정 | 제작자가 정하는 한도. 공개 예시의 30초는 구성 예시값 |
| Knowledge 리소스 | 파일 100개, 총 500MB, 파일당 50MB. 파일당 2,000만 자, Knowledge당 4,000만 자 | 문서 업로드·처리 한도 |
| 공개 모델 연결 | Provider 5개. KakaoCloud A2S Endpoint, Anthropic, OpenAI, Google Generative AI, Amazon Bedrock | 워크스페이스의 운영자 제공 모델 SKU와 대회 무료 토큰 한도는 로그인 확인 |

출처 [릴리즈 Endpoint](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [이용자 한도](https://docs.be-myagent.ai/user-guide/limits) · [이용자 API 파일](https://docs.be-myagent.ai/user-guide/agent/external-call) · [API 요청 카드](https://docs.be-myagent.ai/provider-guide/flow/nodes/api-request) · [하네스](https://docs.be-myagent.ai/provider-guide/flow/nodes/agent-harness) · [구성 예시](https://docs.be-myagent.ai/provider-guide/flow/examples) · [Knowledge](https://docs.be-myagent.ai/provider-guide/flow/editor/knowledge) · [Model Connectors](https://docs.be-myagent.ai/provider-guide/flow/editor/models)

**[확인 필요]** 일반 Builder와 대회 워크스페이스 각각의 전체 요청 강제 timeout, MCP 한 호출의 timeout과 최대 응답 크기, 공급자 연결별 호출 제한·툴 상한, 비공개 릴리즈 요청·파일 상한, 아티팩트 크기·다운로드 인증, 외부 API 송신 고정 IP/허용 목록, 대회 무료 토큰·자원비 예외를 공개 문서에서 확정하지 못했다. API 요청 카드의 30초·100MB와 Marketplace 파일 제한을 이 값들에 대입하지 않는다. [공급자 릴리즈 API](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [API 요청 카드](https://docs.be-myagent.ai/provider-guide/flow/nodes/api-request) · [대회 안내](https://arena.aifactory.space/bemyagent)

### 3.3 스트리밍·다운로드·Markdown

| 표면 | 공개 문서가 보여 주는 기능 | 이번 작품에서 검증할 것 |
|---|---|---|
| MCP | Streamable HTTP, Marketplace 예시의 SSE 응답과 텍스트 도구 결과 | Builder에 자체 MCP의 JSON·SSE 응답을 각각 등록해 호환 여부 확인 |
| 에이전트·모델 | 카드에서 생성 중 스트리밍 설정을 제공. 릴리즈 호출 문서는 완결 JSON 응답을 보여 줌 | 릴리즈 API·심사 화면의 실제 이벤트 흐름과 첫 응답 시간 |
| 플랫폼 결과 파일 | API 키로 배포 Agent 호출 시 세션 작업 공간 작동. `input/` 및 `out/` 이용, 응답 `artifacts`에 이름·크기, `/agent/v1/sessions/{session_id}/files/…`에서 파일을 받는 방식. 실습 출력 `summary.md` | `.ics` MIME·파일명, 정확한 경로·다운로드 헤더·키 권한, 심사 표면의 다운로드 재현 |
| 카드·링크 렌더링 | 채팅 출력은 메시지, 텍스트 출력은 추가 결과, 구조화 출력은 카드 사이의 Data. Marketplace 상품 설명에는 고정 단계 카드가 있음 | 임의 Markdown·HTML·위젯·이미지·버튼과 앵커 렌더링 여부는 [확인 필요]. 최종 응답에서는 일반 텍스트와 검증된 HTTPS URL을 기본으로 시험 |

출처 [에이전트 카드](https://docs.be-myagent.ai/provider-guide/flow/nodes/agent) · [모델 카드](https://docs.be-myagent.ai/provider-guide/flow/nodes/language-model) · [세션 작업 공간](https://docs.be-myagent.ai/provider-guide/flow/nodes/session-workspace) · [작업형 실습](https://docs.be-myagent.ai/provider-guide/flow/templates/workspace) · [릴리즈 Endpoint](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [채팅 출력](https://docs.be-myagent.ai/provider-guide/flow/nodes/chat-output) · [구조화 출력](https://docs.be-myagent.ai/provider-guide/flow/nodes/structured-output) · [상품 등록](https://docs.be-myagent.ai/provider-guide/marketplace/register-agent)

세션 작업 공간과 세션 컨텍스트는 **배포 Agent의 API 키 호출에서만** 동작한다. 공식 카드 문서에 따르면 편집기 단독 실행, Playground, Marketplace 웹에서는 그 기능 없이 실행된다. 따라서 그 표면에서 파일 작업이나 대화 기억을 재현하기 어렵다면 핵심 브리핑을 한 요청으로 완결하고, 일정 다운로드는 HTTPS 링크를 통해 별도로 시험한다. [세션 작업 공간](https://docs.be-myagent.ai/provider-guide/flow/nodes/session-workspace) · [세션 컨텍스트](https://docs.be-myagent.ai/provider-guide/flow/nodes/message-history)

## 4. 개발부터 제출까지

| 순서 | 작업 | 통과 조건 |
|---|---|---|
| 1 | 운영자 초대 메일로 Builder 로그인, 팀 워크스페이스 선택. 조직 소유자만 IAM으로 팀원 초대·워크스페이스 멤버 추가 | 팀원이 Agent·리소스·릴리즈 메뉴에 접근한다 |
| 2 | 지원 모델이 있으면 사용. 필요시 Model Connectors로 연결. 직접 작성할 도메인 로직은 좁은 MCP 도구로 분리하고 로컬에서 사전 확인 | 도구 목록·입출력·실제 데이터·오류 동작을 확인한다 |
| 3 | 자체 호스팅 MCP는 외부 연결로 등록. Builder에서 호스팅하려면 Git/이미지 리소스 생성 → MCP 릴리즈 검수 → 배포 | 외부 연결은 `사용 가능`, 직접 배포는 `운영 중` |
| 4 | Agent 생성, Slug 결정, 카드 연결과 저장. Playground에서 정상·빈 결과·도구 실패 시험 | 저장본을 실행하며 도구와 원문 근거가 출력까지 이어진다 |
| 5 | Agent 릴리즈 탭에서 기준 저장본·버전·내용·자원 설정 확인 후 생성. 일반 가이드상 보안 검수는 릴리즈마다 진행 | `검수 완료` 확인. 알림이 따로 없으며 소요시간은 공개 보장값이 없다 |
| 6 | `배포하기` → `운영 중`. 릴리즈 상세에서 호출 주소 복사, 대상 한정 API 키 발급 후 별도 팀원 환경에서 API 호출 | Endpoint 실제 실행 및 모니터링 확인. 세션·파일은 이 단계에서 검증 |
| 7 | 대회 화면에서 대표가 지정 PDF·영상 링크·운영 엔드포인트 제출. 접근 정보를 별도 안내에 맞춰 제공 | 제출 완료 상태 확인, 당일 제출본과 실행 버전 일치 |
| 8 | 발표까지 같은 배포본 유지. 실패 로그·외부 원천·잔량 확인. 장애와 변경은 대회 사무국 안내 범위를 따른다 | 릴리즈·도구·키·외부 서버가 실행 가능 상태 |

Agent 생성 창에서 이름은 2~100자, 설명은 최대 200자다. 주소에 포함되는 Slug는 3~40자 영문 소문자·숫자·하이픈을 허용하며 예약어를 제외한다. 생성 후 바꿀 수 없고 삭제한 Slug도 재사용할 수 없다. [Agent 생성과 템플릿](https://docs.be-myagent.ai/provider-guide/flow/create-agent)

일반 Agent 릴리즈 자원은 인스턴스당 최소 1 vCPU/2 GB, 기본 1개다. 버전명은 1~100자이며 중복 불가, 내용은 2,000자 제한이다. 저장은 편집본에만 반영되고 이미 만든 릴리즈는 고정된다. 기본 공급자 제품에서는 배포 시부터 시간당 자원 사용료가 붙으며, 대회 계정에 적용되는 비용·검수 예외는 [확인 필요]다. 외부 MCP가 `사용 가능`이면 카드에 쓸 수 있으나 릴리즈 문서는 MCP가 사용 가능한 상태여야 한다고 안내하므로 대회 계정에서 외부 연결을 쓴 실제 Agent 릴리즈 생성까지 먼저 확인한다. [IAM](https://docs.be-myagent.ai/provider-guide/account/iam) · [워크스페이스](https://docs.be-myagent.ai/provider-guide/account) · [Agent 생성](https://docs.be-myagent.ai/provider-guide/flow/create-agent) · [Playground](https://docs.be-myagent.ai/provider-guide/flow/editor) · [포팅](https://docs.be-myagent.ai/provider-guide/flow/porting) · [MCP](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [릴리즈](https://docs.be-myagent.ai/provider-guide/releases) · [상태 사전](https://docs.be-myagent.ai/provider-guide/reference/states) · [대회 규칙](https://aifactory.space/ko/competitions/9323/rules)

**Marketplace 운영이 별도로 필요한 경우** 조직 공급자 자격 승인, 검수 완료 릴리즈 선정, 7단계 상품 작성, 상품 검수와 승인, 공개하기 순서다. 사용 승인과 고객 문의, 요금과 모니터링은 그 이후의 상품 운영 기능이다. 공급자 자격 승인 전에도 홈·Agent 빌더·리소스·모니터링·설정을 사용할 수 있다. [공급자 자격](https://docs.be-myagent.ai/provider-guide/account/business-verification) · [상품 등록](https://docs.be-myagent.ai/provider-guide/marketplace/register-agent) · [상품 검수](https://docs.be-myagent.ai/provider-guide/marketplace/publish-release) · [공개 관리](https://docs.be-myagent.ai/provider-guide/marketplace/review-result) · [고객 요청](https://docs.be-myagent.ai/provider-guide/start/customer-requests)

## 5. J-POP 덕질 에이전트 적용 체크리스트

아래는 공개 명세를 바탕으로 한 **프로젝트 설계와 검증 항목**이다. 새 요청에서 지정한 세 아티스트를 사용한다. 한국어 별칭은 팀이 관리하며 원문은 제작자가 검수한 공식 링크와 대조한다. [Official髭男dism](https://higedan.com/) · [Vaundy](https://vaundy.jp/) · [back number](https://backnumber.info/)

- [ ] `채팅 입력 → 에이전트 → 채팅 출력`과 `MCP 도구 → 에이전트.도구`를 잇고, 도구를 지원하는 모델을 선택한다. 첫 릴리즈는 작은 MCP 도구 한 개로 등록·Playground·외부 호출까지 성공시킨다. [외부 MCP 실습](https://docs.be-myagent.ai/provider-guide/flow/templates/external-mcp)
- [ ] 아티스트 이름을 `higedan`, `vaundy`, `back-number` 같은 내부 ID로 정규화한다. ‘히게단·오피셜 히게단디즘’, ‘바운디’, ‘백넘버·back number’와 모호한 입력을 시험한다. 공식 아티스트 페이지의 공지 원문과 사용자에게 제시한 날짜·회차·링크를 대조한다.
- [ ] 기본 도구는 `get_artist_brief(artist_query, date_range, event_kinds)`와 `get_event_details(event_id)`처럼 입력 및 출력 책임이 분명한 2개로 시작한다. 외부 코드의 규칙은 도구 쪽에서 검증한다. 결과에 `artist_id`, `event_kind`, `starts_at`, `ends_at`, `timezone`, `source_url`, `checked_at`, `status`를 넣고, 공개 시각·신청 시작·마감·공연 입장·개연을 별도 값으로 관리한다.
- [ ] 정상 세 아티스트, 지원 범위 밖, 모호한 이름, 마감 경과, 시각 없는 공지, 취소·변경, 원천 장애를 시험한다. 근거가 불충분하면 링크와 조회 범위를 표시하고 캘린더 추가를 보류한다. 일본 공연은 현지 및 KST를 함께 표시하며, 다른 국가 회차는 개최지의 시간대를 사용한다.
- [ ] 제안하는 1차 일정 전달은 팀 MCP·별도 호스트가 생성하는 한정된 HTTPS `.ics` 링크다. 확정된 `event_id`, 버전, 이벤트 종류를 검증하고 동일 회차 재발급 시 UID가 유지되도록 한다. 심사 화면에서 실제 링크를 열고 캘린더 두 곳에 가져와 시각·제목·원문을 확인한다. 렌더러가 링크를 클릭 가능하게 처리하지 않으면 복사할 수 있는 URL을 함께 제공한다.
- [ ] 플랫폼 파일 반환을 추가하려면 세션 작업 공간을 연결하고 배포 릴리즈 API에서 `artifacts`와 다운로드 경로를 검증한다. 이 경로가 심사 환경에서 재현되는 경우에만 그 다운로드 방식을 제안서와 영상에 포함한다. [작업형 실습](https://docs.be-myagent.ai/provider-guide/flow/templates/workspace) · [파일 반환 API](https://docs.be-myagent.ai/provider-guide/testing/endpoints)
- [ ] ‘읽음’과 공지 변경 추적이 필요하면 팀 서비스의 사용자별 또는 명시적 세션별 영속 상태로 분리한다. Builder 세션의 6시간/24시간 정리 규칙과 Marketplace 웹의 새 작업 동작을 고려해, 심사용 기본 브리핑은 이전 세션 없이 실행한다. 상태 기능을 제공하는 경우 새 세션 격리·중복 실행·만료를 검증한다. [세션 컨텍스트](https://docs.be-myagent.ai/provider-guide/flow/nodes/message-history) · [릴리즈 세션](https://docs.be-myagent.ai/provider-guide/testing/endpoints)
- [ ] MCP 인증, 모델 키, 심사 Agent 키를 분리한다. 릴리즈 주소에서 대표 질의와 실패 질의를 실제 호출하고, 키·세션·호출량·자격증명 만료·외부 호스트 가용성을 확인한다. [릴리즈 테스트](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [모니터링](https://docs.be-myagent.ai/provider-guide/start/first-agent-operation)
- [ ] 대회 계정의 검수 속도와 외부 연결 허용 여부를 첫날 확인한다. 공인 외부 MCP 연결을 사용할 수 있으면 자체 MCP에서 별도 Builder 배포 검수를 줄일 수 있다. 제안된 기본 흐름은 에이전트 최종 릴리즈의 보안 검수·배포가 완료되어야 한다. [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [릴리즈 검수](https://docs.be-myagent.ai/provider-guide/releases)

## 6. 01 보고서의 [확인 필요] 대조

| 01 보고서 항목 | 이번 문서에서 확인한 범위 | 아직 확인할 곳 |
|---|---|---|
| 12/4 실제 개방·접속 | Builder의 공식 주소가 로그인 화면을 반환한다 | 팀 초대, 대회 워크스페이스·역할, 실사용 가능 여부는 참가자 계정 |
| 빌더 명칭·URL·운영사 | Be My Agent Builder, `builder.be-myagent.ai`, 가이드는 Be My Agent 운영팀과 지원창구를 설명한다 | 대회 참가자 계정 공급과 서비스 운영사의 법인·담당 주체 세부는 대회 안내 |
| 배포 단위 | 저장된 플로우의 Agent 릴리즈, 검수·배포, 운영 주소. 자체 호스팅 MCP 또는 별도 MCP 릴리즈 | 대회 릴리즈 검수 예외·소요시간, 제출 주소의 정확한 형식 |
| 지원 모델 | 일반 Builder의 5개 Provider와 운영자 제공 모델 메뉴 | 팀 계정 모델 목록, 툴 지원, 무료 토큰·비용·만료·보충 |
| 외부 MCP 지원과 PlayMCP | 외부 Streamable HTTP 연결, Builder 자체 등록 화면과 도구 선택 | 해당 팀 계정 외부 연결 권한, Kakao PlayMCP 현재 추천·전체 목록·폼·승인 시간은 별개 미확인 |
| MCP 버전, JSON/SSE | Streamable HTTP 명시. 사용자용 MCP 튜토리얼에 2025-03-26 초기화와 헤더·SSE 예시 | 공급자 포팅 MCP의 `get_mcp_server_spec`, 외부 등록 시 실제 협상 버전·응답 형식 |
| 무인증·키·OAuth 허용 | 헤더 없는 외부 MCP 실습, 등록 헤더 최대 10개, 릴리즈 API는 `x-api-key` | 대회 허용 여부, 외부 MCP OAuth·갱신·allowlist, 키 범위 |
| 호출 제한·timeout | 릴리즈 API의 수치, API 요청 카드 기본 30초/응답 100MB, 하네스 설정 | Agent·MCP의 플랫폼 강제 timeout, MCP 크기·도구 수·스키마 상한, 대회 대비 제한 |
| 파일 크기·출력 | 사용자 상품 API·Knowledge 제한, 공급자 API의 기본 첨부·세션 결과 경로 확인 | 비공개 릴리즈 입출력 제한, 아티팩트 권한·보존·`.ics`·심사 화면 렌더링 |
| 기획서 실제 양식·분량 | 대회 공개 규칙은 지정 양식 PDF 요구 | 대시보드 공지 또는 첨부 안내 |
| 심사용 접근 정보와 비밀정보 제출 | 릴리즈 호출 키 발급 위치와 권한, 대회는 심사 정보를 별도 안내한다고 명시 | 대시보드 입력란/안전한 전달 경로, 필요한 테스트 계정·MFA, 심사 도구 |
| 제출 완료 표시·영상 권한 | 공개 대회 규칙은 마감·재제출·5분 이내 링크를 명시 | 대시보드의 상태, 최종 제출 버튼, 링크 권한·호스트 요구 |
| 갱신·보안 패치·장애 복구 | Builder 릴리즈는 고정. 대회는 결과 발표 전 변경 금지 및 승인된 보완/플랫폼 장애 예외를 명시 | 외부 데이터 정기 갱신·키 회전·같은 버전 재시작 등 구체적인 허용 범위 |

대조 근거 [01 보고서](01-competition-and-platform.md) · [Builder 로그인](https://docs.be-myagent.ai/provider-guide/account/login) · [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp) · [포팅 안내 MCP](https://docs.be-myagent.ai/provider-guide/flow/porting) · [릴리즈 API](https://docs.be-myagent.ai/provider-guide/testing/endpoints) · [대회 공식 안내](https://arena.aifactory.space/bemyagent) · [공식 규칙](https://aifactory.space/ko/competitions/9323/rules)

비로그인 HTTP 요청에서 Builder는 로그인 화면으로, 대회 대시보드는 `next`를 붙인 대회 공개 페이지로 이동했다. 참가 계정으로 먼저 확인할 항목은 **릴리즈 보안 검수 일정, 실제 외부 MCP 협상과 연결, 운영 주소의 심사 입력 형식 및 키 전달, 파일 링크의 심사 표면 접근**이다. 포팅 규격·빌더 정책은 제품 지원에, 키 제출과 마감 이후 변경 범위는 대회 운영사무국에 문의할 수 있다. [Builder](https://builder.be-myagent.ai) · [참가자 대시보드](https://arena.aifactory.space/bemyagent/dashboard) · [제품 문의 양식](https://help-bemyagent.kakaoenterprise.com/hc/ko/requests/new) · [대회 문의처](https://aifactory.space/ko/competitions/9323/rules)

## 7. 공식 문서 사이트 목차와 URL 인벤토리

공개 HTML을 직접 읽었다. 공식 사이트맵 50개 경로에는 홈·검색과 사용자 문서 48개가 들어 있었고, 공급자 가이드는 제공받은 시작 주소에서 사이드바·본문·문서 간 링크를 재귀적으로 따라가 95개를 확인했다. 페이지 경로 단위로 중복을 제거했다. 문서의 화면 이미지·개별 앵커 및 외부 서비스 링크는 별도의 문서 페이지로 집계하지 않았다. 공급자 가이드는 시작하기, 제작, 배포와 공개, 튜토리얼, 레퍼런스로 안내한다. 사용자 가이드에는 Agent와 MCP의 사용 시작·연결·API·한도·FAQ가 있다. [공식 홈](https://docs.be-myagent.ai/) · [공식 검색](https://docs.be-myagent.ai/search) · [공식 sitemap.xml](https://docs.be-myagent.ai/sitemap.xml)

### 공급자 시작·제작·배포·레퍼런스 (34개)

- [공급자 가이드](https://docs.be-myagent.ai/provider-guide)
- [워크스페이스 생성](https://docs.be-myagent.ai/provider-guide/account)
- [공급자 자격 등록](https://docs.be-myagent.ai/provider-guide/account/business-verification)
- [조직 멤버 초대 (IAM)](https://docs.be-myagent.ai/provider-guide/account/iam)
- [계정 생성과 로그인](https://docs.be-myagent.ai/provider-guide/account/login)
- [리소스 등록](https://docs.be-myagent.ai/provider-guide/account/resource-management)
- [설계 패턴](https://docs.be-myagent.ai/provider-guide/applications/design-patterns)
- [Agent의 구성](https://docs.be-myagent.ai/provider-guide/concepts/how-agents-work)
- [Agent 만들기](https://docs.be-myagent.ai/provider-guide/flow)
- [Agent 생성과 템플릿](https://docs.be-myagent.ai/provider-guide/flow/create-agent)
- [플로우 구성과 실행](https://docs.be-myagent.ai/provider-guide/flow/editor)
- [편집기 상세](https://docs.be-myagent.ai/provider-guide/flow/editor/details)
- [Knowledge](https://docs.be-myagent.ai/provider-guide/flow/editor/knowledge)
- [MCP Server](https://docs.be-myagent.ai/provider-guide/flow/editor/mcp)
- [Model Connectors](https://docs.be-myagent.ai/provider-guide/flow/editor/models)
- [호출 상세 확인](https://docs.be-myagent.ai/provider-guide/flow/editor/traces)
- [플로우 구성 예시](https://docs.be-myagent.ai/provider-guide/flow/examples)
- [카드별 설명](https://docs.be-myagent.ai/provider-guide/flow/nodes)
- [기존 Agent 옮기기 (포팅 안내 MCP)](https://docs.be-myagent.ai/provider-guide/flow/porting)
- [템플릿별 실습](https://docs.be-myagent.ai/provider-guide/flow/templates)
- [마켓플레이스 상품 등록](https://docs.be-myagent.ai/provider-guide/marketplace)
- [상품 검수와 승인](https://docs.be-myagent.ai/provider-guide/marketplace/publish-release)
- [상품 등록 (7단계)](https://docs.be-myagent.ai/provider-guide/marketplace/register-agent)
- [공개, 정보 수정, 새 버전, 공개 중지](https://docs.be-myagent.ai/provider-guide/marketplace/review-result)
- [문제 해결 (FAQ)](https://docs.be-myagent.ai/provider-guide/qna)
- [첫 Agent 생성과 배포](https://docs.be-myagent.ai/provider-guide/quickstart)
- [상품 등록과 사용 확인](https://docs.be-myagent.ai/provider-guide/quickstart/publishing)
- [용어 사전](https://docs.be-myagent.ai/provider-guide/reference/glossary)
- [상태 사전](https://docs.be-myagent.ai/provider-guide/reference/states)
- [릴리즈 생성과 배포](https://docs.be-myagent.ai/provider-guide/releases)
- [사용 신청과 고객 문의](https://docs.be-myagent.ai/provider-guide/start/customer-requests)
- [모니터링](https://docs.be-myagent.ai/provider-guide/start/first-agent-operation)
- [릴리즈 Endpoint 호출](https://docs.be-myagent.ai/provider-guide/testing/endpoints)
- [튜토리얼](https://docs.be-myagent.ai/provider-guide/tutorials)

### 공급자 템플릿·실습 (9개)

- [대화형 답변 Agent](https://docs.be-myagent.ai/provider-guide/flow/templates/chat)
- [분석·비교 Agent](https://docs.be-myagent.ai/provider-guide/flow/templates/compare)
- [빈 Agent](https://docs.be-myagent.ai/provider-guide/flow/templates/empty)
- [외부 작업 Agent](https://docs.be-myagent.ai/provider-guide/flow/templates/external)
- [외부 MCP 서버 연결](https://docs.be-myagent.ai/provider-guide/flow/templates/external-mcp)
- [분류·추출 Agent](https://docs.be-myagent.ai/provider-guide/flow/templates/extract)
- [문서 질의응답 Agent](https://docs.be-myagent.ai/provider-guide/flow/templates/knowledge)
- [Knowledge 질의응답 확장](https://docs.be-myagent.ai/provider-guide/flow/templates/knowledge-search)
- [작업형 Agent (세션 작업 공간)](https://docs.be-myagent.ai/provider-guide/flow/templates/workspace)

### 카드 분류 (9개)

- [프롬프트/LLM](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/ai)
- [번들](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/bundles)
- [데이터 처리](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/data)
- [파일/Knowledge](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/files)
- [흐름 제어](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/flow)
- [입력/출력](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/io)
- [모델/에이전트](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/models)
- [데이터 소스](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/sources)
- [유틸리티](https://docs.be-myagent.ai/provider-guide/flow/nodes/groups/utilities)

### 개별 카드 (43개)

- [Advanced Managed Search](https://docs.be-myagent.ai/provider-guide/flow/nodes/advanced-managed-search)
- [에이전트](https://docs.be-myagent.ai/provider-guide/flow/nodes/agent)
- [에이전트 하네스](https://docs.be-myagent.ai/provider-guide/flow/nodes/agent-harness)
- [에이전트 루프](https://docs.be-myagent.ai/provider-guide/flow/nodes/agent-loop)
- [에이전트 스킬](https://docs.be-myagent.ai/provider-guide/flow/nodes/agent-skill)
- [API 요청](https://docs.be-myagent.ai/provider-guide/flow/nodes/api-request)
- [일괄 실행](https://docs.be-myagent.ai/provider-guide/flow/nodes/batch-run)
- [계산기](https://docs.be-myagent.ai/provider-guide/flow/nodes/calculator)
- [채팅 입력](https://docs.be-myagent.ai/provider-guide/flow/nodes/chat-input)
- [채팅 출력](https://docs.be-myagent.ai/provider-guide/flow/nodes/chat-output)
- [현재 날짜](https://docs.be-myagent.ai/provider-guide/flow/nodes/current-date)
- [Data 작업](https://docs.be-myagent.ai/provider-guide/flow/nodes/data-operations)
- [DataFrame 작업](https://docs.be-myagent.ai/provider-guide/flow/nodes/dataframe-operations)
- [동적 Data 생성](https://docs.be-myagent.ai/provider-guide/flow/nodes/dynamic-create-data)
- [임베딩 모델](https://docs.be-myagent.ai/provider-guide/flow/nodes/embedding-model)
- [가드레일](https://docs.be-myagent.ai/provider-guide/flow/nodes/guardrails)
- [조건 분기](https://docs.be-myagent.ai/provider-guide/flow/nodes/if-else)
- [Knowledge](https://docs.be-myagent.ai/provider-guide/flow/nodes/knowledge-asset)
- [모델](https://docs.be-myagent.ai/provider-guide/flow/nodes/language-model)
- [알림 수신](https://docs.be-myagent.ai/provider-guide/flow/nodes/listen)
- [LLM 선택기](https://docs.be-myagent.ai/provider-guide/flow/nodes/llm-selector)
- [긴 문서 요약](https://docs.be-myagent.ai/provider-guide/flow/nodes/long-doc-summary)
- [반복](https://docs.be-myagent.ai/provider-guide/flow/nodes/loop)
- [MCP 도구](https://docs.be-myagent.ai/provider-guide/flow/nodes/mcp-tools)
- [세션 컨텍스트](https://docs.be-myagent.ai/provider-guide/flow/nodes/message-history)
- [모의 데이터](https://docs.be-myagent.ai/provider-guide/flow/nodes/mock-data)
- [모델 라우터](https://docs.be-myagent.ai/provider-guide/flow/nodes/model-router)
- [알림 보내기](https://docs.be-myagent.ai/provider-guide/flow/nodes/notify)
- [파서](https://docs.be-myagent.ai/provider-guide/flow/nodes/parser)
- [프롬프트 템플릿](https://docs.be-myagent.ai/provider-guide/flow/nodes/prompt-template)
- [저장소 파일 불러오기](https://docs.be-myagent.ai/provider-guide/flow/nodes/read-file)
- [에이전트 호출](https://docs.be-myagent.ai/provider-guide/flow/nodes/run-agent)
- [세션 작업 공간](https://docs.be-myagent.ai/provider-guide/flow/nodes/session-workspace)
- [스마트 라우터](https://docs.be-myagent.ai/provider-guide/flow/nodes/smart-router)
- [텍스트 분할](https://docs.be-myagent.ai/provider-guide/flow/nodes/split-text)
- [SQL 데이터베이스](https://docs.be-myagent.ai/provider-guide/flow/nodes/sql-database)
- [구조화 출력](https://docs.be-myagent.ai/provider-guide/flow/nodes/structured-output)
- [텍스트 입력](https://docs.be-myagent.ai/provider-guide/flow/nodes/text-input)
- [텍스트 작업](https://docs.be-myagent.ai/provider-guide/flow/nodes/text-operations)
- [텍스트 출력](https://docs.be-myagent.ai/provider-guide/flow/nodes/text-output)
- [유형 변환](https://docs.be-myagent.ai/provider-guide/flow/nodes/type-convert)
- [URL](https://docs.be-myagent.ai/provider-guide/flow/nodes/url)
- [저장소 파일 쓰기](https://docs.be-myagent.ai/provider-guide/flow/nodes/write-file)

### 사용자 가이드·API·MCP 연결 (31개)

- [서비스 개요](https://docs.be-myagent.ai/user-guide)
- [Agent 개요](https://docs.be-myagent.ai/user-guide/agent)
- [API 호출](https://docs.be-myagent.ai/user-guide/agent/external-call)
- [Agent 찾기와 상품 상세](https://docs.be-myagent.ai/user-guide/agent/find)
- [실행과 결과](https://docs.be-myagent.ai/user-guide/agent/run)
- [이용 시작: Trial · 바로 시작 · 사용 신청](https://docs.be-myagent.ai/user-guide/agent/start)
- [FAQ](https://docs.be-myagent.ai/user-guide/faq)
- [시작하기](https://docs.be-myagent.ai/user-guide/getting-started)
- [용어 사전](https://docs.be-myagent.ai/user-guide/glossary)
- [제한과 한도](https://docs.be-myagent.ai/user-guide/limits)
- [MCP 개요와 사용 시작](https://docs.be-myagent.ai/user-guide/mcp)
- [MCP 연결 - ChatGPT](https://docs.be-myagent.ai/user-guide/mcp/chatgpt)
- [MCP 연결 - Claude.ai](https://docs.be-myagent.ai/user-guide/mcp/claude-ai)
- [MCP 연결 - Claude Code](https://docs.be-myagent.ai/user-guide/mcp/claude-code)
- [MCP 연결 - Codex](https://docs.be-myagent.ai/user-guide/mcp/codex)
- [AI 도구 연결](https://docs.be-myagent.ai/user-guide/mcp/connections)
- [MCP 연결 - Cursor](https://docs.be-myagent.ai/user-guide/mcp/cursor)
- [MCP 연결 - 사내 시스템](https://docs.be-myagent.ai/user-guide/mcp/internal)
- [연결 후 사용](https://docs.be-myagent.ai/user-guide/mcp/use)
- [MCP 연결 - VS Code](https://docs.be-myagent.ai/user-guide/mcp/vs-code)
- [MCP 연결 - Windsurf](https://docs.be-myagent.ai/user-guide/mcp/windsurf)
- [내 공간](https://docs.be-myagent.ai/user-guide/my-space)
- [API 키 관리](https://docs.be-myagent.ai/user-guide/my-space/api-keys)
- [사용 신청 내역](https://docs.be-myagent.ai/user-guide/my-space/applications)
- [사용량과 비용](https://docs.be-myagent.ai/user-guide/my-space/usage)
- [AI 추천받기](https://docs.be-myagent.ai/user-guide/recommendations)
- [레퍼런스](https://docs.be-myagent.ai/user-guide/reference)
- [튜토리얼](https://docs.be-myagent.ai/user-guide/tutorials)
- [Agent 사용 신청과 첫 작업 실행](https://docs.be-myagent.ai/user-guide/tutorials/agent-first-task)
- [API 키 발급과 Agent 호출](https://docs.be-myagent.ai/user-guide/tutorials/api-call)
- [MCP 연결과 도구 호출](https://docs.be-myagent.ai/user-guide/tutorials/mcp-connect)

### 사용자 FAQ와 용어 (17개)

- [사용 신청과 승인](https://docs.be-myagent.ai/user-guide/faq/application)
- [MCP 연결과 API 키](https://docs.be-myagent.ai/user-guide/faq/mcp)
- [상품 찾기와 로그인](https://docs.be-myagent.ai/user-guide/faq/product)
- [Trial](https://docs.be-myagent.ai/user-guide/faq/trial)
- [사용량과 비용](https://docs.be-myagent.ai/user-guide/faq/usage)
- [작업 실행과 결과](https://docs.be-myagent.ai/user-guide/faq/work)
- [Agent](https://docs.be-myagent.ai/user-guide/glossary/agent)
- [AI 도구](https://docs.be-myagent.ai/user-guide/glossary/ai-client)
- [AI 추천](https://docs.be-myagent.ai/user-guide/glossary/ai-recommendation)
- [API 키](https://docs.be-myagent.ai/user-guide/glossary/api-key)
- [사용 신청과 승인](https://docs.be-myagent.ai/user-guide/glossary/application)
- [MCP](https://docs.be-myagent.ai/user-guide/glossary/mcp)
- [내 공간](https://docs.be-myagent.ai/user-guide/glossary/my-space)
- [공급자](https://docs.be-myagent.ai/user-guide/glossary/supplier)
- [도구](https://docs.be-myagent.ai/user-guide/glossary/tool)
- [Trial](https://docs.be-myagent.ai/user-guide/glossary/trial)
- [사용량과 비용](https://docs.be-myagent.ai/user-guide/glossary/usage)
