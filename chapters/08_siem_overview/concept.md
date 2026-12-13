# 8장 개념 정리 · SIEM으로 보안 모니터링 구조 잡기

7장에서 모은 로그로 **공격을 찾아내고 막는** 구조를 세웁니다. 이 장은 9장(탐지 규칙과 경보)과 10장(대응 앱)에서 만들 것들이 **어떤 역할을 맡고 서로 무엇을 주고받는지** 먼저 정리합니다. 실습의 각 단계에는 여기의 개념 번호(C1, C2…)가 📘 표시로 적혀 있습니다.

## C1. SIEM — 보안 로그를 모아 탐지하고 조사하는 체계

**SIEM**(Security Information and Event Management, 보안 정보 및 이벤트 관리)은 여러 시스템의 보안 관련 로그를 모아 검색·분석하고, 의심스러운 행동을 **탐지해 경보를 만들고**, 사건 조사를 돕는 체계입니다([Elastic의 SIEM 설명](https://www.elastic.co/what-is/siem)).

로그는 곳곳에 흩어져 있습니다. 웹 서버에는 요청과 응답이, 앱에는 로그인 결과와 업무 처리 기록이, 서버에는 프로그램 실행 기록이 남습니다. 한 곳만 봐서는 사건 전체가 보이지 않습니다. SIEM은 이 기록들을 **같은 기준으로 모아 연결**합니다.

| SIEM이 하는 일 | 7장 샘플 로그의 예 |
| --- | --- |
| 모으기 | Nginx 접근 로그와 Spring 앱 로그를 한곳에 저장 |
| 탐지하기 | 「같은 IP가 같은 계정으로 6분 안에 로그인을 10번 이상 실패」 조건에 맞으면 경보 |
| 조사 돕기 | 경보를 누르면 근거가 된 로그 59건, 같은 IP의 이후 행동(관리자 화면 접근, 고객 데이터 내려받기)을 이어서 조회 |

경보가 났다는 것은 **정해 둔 조건에 맞았다**는 뜻일 뿐입니다. 정말 계정이 도용됐는지는 관련 로그를 더 보고 사람이 판단합니다. 비밀번호를 잊은 직원이 여러 번 틀렸을 수도 있습니다.

## C2. 보안 로그에 담을 정보 — 누가·언제·어디서·무엇을

SIEM은 로그에 **적혀 있는 것만** 분석할 수 있습니다. 그래서 로그를 남길 때부터 필요한 정보를 담아야 합니다.

**OWASP**(Open Worldwide Application Security Project)는 소프트웨어 보안을 위한 도구·문서를 공개하는 비영리 단체입니다([OWASP 소개](https://owasp.org/about/)). OWASP의 보안 로깅 지침([Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-attributes))은 로그에 **언제·어디서·누가·무엇을** 기록하고, 행동의 대상·결과·이유를 덧붙이라고 안내합니다. 육하원칙으로 정리하면 다음과 같습니다.

| 질문 | 로그에 담을 정보 | 7장 Spring 로그의 필드 |
| --- | --- | --- |
| 누가 (Who) | 계정, 요청한 주체 | `user.name` = `admin` |
| 무엇을 (What) | 한 행동, 대상, 결과 | `event.action` = `login_failed`, `event.outcome` = `failure` |
| 언제 (When) | 사건이 일어난 시각 | `@timestamp` |
| 어디서 (Where) | 출발지, 대상 서비스·경로 | `source.ip`, `service.name`, `url.path` |
| 어떻게 (How) | 요청 방식, 요청한 프로그램 | `http.request.method`, `user_agent.original` |
| 왜 (Why) | 결과가 그렇게 된 이유 | `message` = `Invalid credentials` |

「왜」는 **시스템이 기록한 결과의 이유**(비밀번호 틀림, 권한 부족)입니다. 공격자의 속마음 같은 것은 로그로 알 수 없으므로 추측해 채우지 않습니다.

## C3. 감시 목적에서 필요한 기록 정하기

무엇을 기록할지는 **무엇을 감시하고 싶은지**에서 출발합니다. 반복 로그인 실패를 찾으려면 계정·IP·시각·성공 여부가 있어야 하고, 대량 다운로드를 찾으려면 대상·크기·횟수가 있어야 합니다.

| 보호 대상 | 알고 싶은 사실 | 필요한 기록 |
| --- | --- | --- |
| 계정 | 누가 어떤 계정으로 로그인을 시도했나? | 계정 이름, 결과, 실패 이유, 시각 |
| 접속 IP | 어느 출발지에서 시도가 몰렸나? | 출발지 IP, 시각, 서비스 |
| HTTP 요청 | 어느 경로에 어떤 요청을 보냈나? | URL, 메서드, 응답 코드 |
| 고객 데이터 | 어떤 계정이 어떤 데이터를 얼마나 가져갔나? | 내려받기 이벤트, 대상, 결과, 건수·크기 |
| 서버 | 그 뒤 어떤 프로그램·파일 활동이 있었나? | 프로세스·파일·네트워크 이벤트 |

표를 만든 뒤에는 **그 값이 실제 로그에 있는지** 확인합니다. 7장에서 본 것처럼 Nginx 접근 로그에는 계정과 로그인 결과가 없습니다. 수집기(Filebeat)는 있는 기록을 옮길 뿐이고, 변환 규칙은 적힌 값을 꺼낼 뿐입니다. **원본에 없는 정보는 그 정보를 아는 곳**, 즉 판단을 내린 앱이나 인증 서버에서 기록하도록 개발팀과 정해야 합니다.

어떤 행동을 감시할지는 회사의 보안 정책과 한국인터넷진흥원(KISA)의 [보안 권고·사고 분석 자료](https://www.krcert.or.kr/kr/bbs/list.do?menuNo=205020&bbsId=B0000133) 같은 공개 자료를 참고해 정합니다.

## C4. 기록에서 조치까지 — 여덟 단계

로그 한 줄이 경보를 거쳐 실제 조치로 이어지기까지는 여덟 단계를 지납니다. 조치한 결과도 다시 로그로 남아 처음으로 돌아갑니다.

```mermaid
block-beta
    columns 7
    A["1 기록"] space B["2 수집"] space C["3 정규화"] space D["4 저장"]
    space:7
    H["8 조치"] space G["7 대응"] space F["6 경보"] space E["5 탐지"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> A
```

| 단계 | 하는 일 | 이 교재에서 맡는 것 |
| --- | --- | --- |
| 1 기록 | 앱은 로그인 결과를, 웹 서버는 요청·응답을 남김 | 로그 생성기 (Nginx·Spring 흉내) — 7장 |
| 2 수집 | 로그 파일을 읽어 보냄 | Filebeat — 7장 |
| 3 정규화 | 원본에서 값을 꺼내 공통 필드 이름·형식으로 맞춤 | Nginx 모듈의 ingest pipeline, ECS로 쓴 Spring JSON — 7장 |
| 4 저장 | 계정·IP·시간으로 검색·집계할 수 있게 보관 | Elasticsearch — 7장 |
| 5 탐지 | 정해 둔 조건에 맞는지 주기적으로 확인 | Elastic Security 탐지 규칙 — 9장 |
| 6 경보 | 화면에 표시하고 외부로 알림 | Alerts 화면, Webhook 커넥터 — 9장 |
| 7 대응 | 경보를 받아 확인하고, 정해 둔 절차를 진행 | 대응 앱 — 10장 |
| 8 조치 | 계정 잠금, 접속 차단 같은 실제 실행 | 인증 앱의 계정 차단 — 10장 |

이 교재에서는 세 낱말을 이렇게 구분해 씁니다.

- **정규화**: 원본을 해석해 필드 이름·형식·표현을 공통 기준에 맞추는 일
- **대응**: 경보의 근거를 확인하고 무엇을 할지 판단·관리하는 일
- **조치**: 계정 잠금, 접속 제한처럼 실제로 실행하는 일

SIEM 제품은 수집부터 경보까지(2~6단계)를 묶어서 제공하는 경우가 많습니다. 대응과 조치(7·8단계)를 어디서 할지는 제품과 연결 방식에 따라 다릅니다.

## C5. SOAR와 플레이북 — 대응을 절차로 만들기

**SOAR**(Security Orchestration, Automation and Response)는 여러 보안 도구를 연결해 **대응 절차를 자동으로 실행·관리**하는 역할입니다([SOAR 설명](https://www.elastic.co/what-is/soar)). 「이런 경보가 오면 무엇을 어떤 순서로 할지」 정리해 둔 절차를 **플레이북(playbook)**이라고 합니다.

```mermaid
block-beta
    columns 5
    A["SIEM 경보<br/>(Webhook)"] space B["SOAR·대응 앱<br/>대상 확인·정보 조회"] space C["정책 확인<br/>필요하면 담당자 승인"]
    space:5
    H["조치 결과 기록"] space G["인증 서버의 계정 잠금<br/>방화벽·WAF의 접속 제한"] space F["조치 시스템<br/>API 호출"]
    A --> B
    B --> C
    C --> F
    F --> G
    G --> H
```

그림의 WAF(Web Application Firewall, 웹 방화벽)는 웹 요청의 내용을 보고 공격으로 보이는 요청을 막는 장치입니다.

SIEM은 **탐지와 조사**, SOAR는 **대응 절차의 연결과 자동화**가 중심이라고 이해하면 됩니다. 10장의 대응 앱은 아주 작은 SOAR입니다. 심각도가 높은 경보를 받으면 인증 앱에 「이 계정을 막아라」라고 요청합니다. 실제 계정을 막는 일(조치)은 인증 앱이 합니다.

경보와 조치를 이을 때는 다음 정보가 함께 다녀야 나중에 「어느 경보 때문에 누가 무엇을 했고 성공했는지」 추적할 수 있습니다.

| 연결 | 함께 보낼 정보 |
| --- | --- |
| 경보 → 대응 앱 | 경보 ID, 규칙 이름, 조치 대상(계정·IP), 심각도 |
| 대응 앱 → 조치 시스템 | 대상, 실행할 조치, 요청 ID |
| 조치 시스템 → 결과 기록 | 요청 ID, 대상, 실행 시각, 성공·실패, 오류 내용 |

## C6. ECS — 공통 필드 규격

**ECS**(Elastic Common Schema)는 로그 필드의 **이름·형식·의미**를 정해 둔 규격입니다([ECS 필드 참조](https://www.elastic.co/guide/en/ecs/current/ecs-field-reference.html)). 어떤 앱은 접속 IP를 `clientIp`로, 다른 앱은 `src_ip`로 적습니다. 모두 `source.ip`로 맞춰 두면 한 번의 검색으로 모든 로그를 볼 수 있고, 탐지 규칙도 하나만 만들면 됩니다.

| ECS 필드 | 뜻 | 형식 |
| --- | --- | --- |
| `@timestamp` | 사건이 일어난 시각 | `date` |
| `source.ip` | 요청이 출발한 IP | `ip` |
| `user.name` | 계정 이름 | `keyword` |
| `event.category` | 사건의 큰 분류 (`authentication`, `web` …) | `keyword` |
| `event.action` | 구체적인 행동 (`login_failed` …) | `keyword` |
| `event.outcome` | 결과 (`success`, `failure`, `unknown`) | `keyword` |
| `event.dataset` | 어떤 로그에서 왔는지 (`nginx.access` …) | `keyword` |
| `event.original` | 해석하기 전 원본 한 줄 | 저장만 함 |

`event.category`·`event.outcome`처럼 **분류 필드**는 ECS가 쓸 수 있는 값까지 정해 두었습니다. 그래서 Nginx 모듈이 만든 문서든 Spring 앱이 직접 쓴 문서든 `event.outcome: "failure"` 하나로 실패를 찾을 수 있습니다. `event.action`은 앱마다 자유롭게 정합니다.

비슷해 보이는 세 가지를 구분합니다.

| 무엇 | 하는 일 | 7장 예 |
| --- | --- | --- |
| ECS | 이름·형식·의미의 **기준**(문서) | `source.ip`는 출발지 IP, 형식은 `ip` |
| 변환 규칙 | 원본을 그 기준에 맞게 **바꾸는 프로그램** | Nginx 모듈의 ingest pipeline |
| Elasticsearch 매핑 | 저장할 때 필드의 **형식을 정하는 설정** | `filebeat-8.19.21` 템플릿의 `source.ip: ip` |

셋 중 하나만 어긋나도 문제가 생깁니다. 기준은 맞는데 변환 규칙이 값을 못 꺼내면 필드가 비고, 이름은 맞는데 매핑이 `text`면 IP 대역 검색이 안 됩니다.

## C7. 값의 의미를 맞추는 명세서

관계형 데이터베이스(RDB, 표 형태로 데이터를 저장하는 데이터베이스)에서 테이블을 만들 때 컬럼 이름과 형식을 정합니다. 그런데 `status`가 문자열이라는 정보만으로는 값의 **뜻**을 모릅니다. 주문 서비스의 `completed`는 결제가 끝났다는 뜻이고, 배송 서비스의 `completed`는 물건이 도착했다는 뜻일 수 있습니다. 둘을 같은 「완료」로 묶으면 아직 배송되지 않은 주문이 배송 완료로 세어집니다.

그래서 두 가지 명세서를 함께 씁니다.

- **메타데이터 명세**: 컬럼(필드)의 이름·형식·단위·빈 값 허용 여부
- **도메인 명세**: 그 데이터가 나타내는 업무의 뜻과 값의 판단 기준

| 명세할 것 | RDB의 예 | 로그의 예 |
| --- | --- | --- |
| 이름과 형식 | 주문 상태 컬럼, 문자열 | 인증 결과 필드, `keyword` |
| 값의 뜻 | 완료가 결제 완료인가 배송 완료인가 | 성공이 HTTP 응답 성공인가 로그인 성공인가 |
| 단위와 시각 기준 | 금액의 통화, 주문 생성 시각 | 크기의 단위(바이트), 사건 시각인가 수집 시각인가 |
| 허용 값과 빈 값 | 상태 코드 목록, 값이 없을 때 | 결과 값 목록, 계정·IP를 모를 때 |
| 누가 만드나 | 어느 서비스가 상태를 바꾸나 | 어느 앱·장비가 기록하나 |

로그도 마찬가지입니다. 이름을 `source.ip`로 맞췄어도 한 앱은 사용자의 IP를, 다른 앱은 중간 프록시의 IP를 적었다면 뜻이 다릅니다. HTTP 200을 로그인 성공으로 볼 수 있는지도 앱의 동작을 확인해야 압니다. **필드 이름을 맞추기 전에 그 값이 무엇을 뜻하는지 먼저 합의합니다.**

## C8. ECS와 OpenTelemetry

**OpenTelemetry**는 여러 회사가 함께 만드는 관측 데이터(로그·메트릭·트레이스)의 공통 기반입니다. 데이터를 만들고 모으고 보내는 도구와 규약을 함께 다루고, 그중 **Semantic Conventions**가 속성의 이름과 의미를 정합니다([Semantic Conventions](https://opentelemetry.io/docs/concepts/semantic-conventions/)). ECS가 Elastic 안에서의 공통 규약이라면, Semantic Conventions는 여러 회사 제품이 함께 쓰는 규약입니다.

| 시점 | 일어난 일 |
| --- | --- |
| 2019년 4월 | [ECS 1.0 정식 공개](https://www.elastic.co/about/press/elastic-introduces-elastic-common-schema-ecs-to-enable-uniform-data-modeling) — 서로 다른 로그를 공통 필드로 정리 |
| 2019년 5월 | [OpenTelemetry 출범](https://www.cncf.io/blog/2019/05/21/a-brief-history-of-opentelemetry-so-far/) — OpenTracing과 OpenCensus를 합침 |
| 2020~2021년 | Elastic이 [OpenTelemetry 연동](https://www.elastic.co/blog/whats-new-elastic-observability-7-9-0-unified-agent-kpi-overview-dashboard/)과 [직접 수신](https://www.elastic.co/blog/whats-new-elastic-observability-7-13-0)을 지원 |
| 2023년 4월 | [ECS와 Semantic Conventions를 하나로 합치기로 함](https://opentelemetry.io/blog/2023/ecs-otel-semconv-convergence/) |

두 규약은 모두 Apache 2.0 라이선스로 공개되어 있고, 하나의 공통 규약으로 합쳐지는 중입니다([ECS와 OpenTelemetry의 관계](https://www.elastic.co/docs/reference/ecs/ecs-opentelemetry)). 그 전까지는 둘 사이의 대응표가 필요합니다. 예를 들어 Elastic APM은 OpenTelemetry의 `deployment.environment`를 ECS의 `service.environment`로 바꿔 저장합니다([Elastic 8.19 대응 예](https://www.elastic.co/guide/en/observability/8.19/apm-open-telemetry-resource-attributes.html)).

여기서도 C7과 같은 원칙이 보입니다. 이름이 다른 두 규약을 잇는 일은 결국 **값의 의미를 합의하고, 그 합의를 변환·저장·분석 설정에 반영하는 일**입니다.

## C9. ELK와 LGTM — 같은 역할, 다른 구성요소

보안 모니터링에 필요한 역할은 어떤 제품을 쓰든 같습니다. 이 교재가 쓰는 **ELK**(Elasticsearch·Logstash·Kibana와 Filebeat 등 Elastic 제품)와, 자주 비교되는 **LGTM 스택**(Loki·Grafana·Tempo·Mimir, [Grafana 스택](https://grafana.com/about/grafana-stack/))을 역할별로 나란히 놓아 봅니다.

| 역할 | ELK 계열 | LGTM 스택 |
| --- | --- | --- |
| 로그 모으기 | Filebeat | Grafana Alloy |
| 메트릭 모으기 | Metricbeat | Prometheus 또는 Alloy |
| 항목 맞추기 | Logstash 또는 ingest pipeline | Alloy의 처리 단계(`loki.process` 등) |
| 공통 이름 정하기 | ECS | OpenTelemetry Semantic Conventions, Loki 라벨 설계 |
| 로그 보관 | Elasticsearch | Loki |
| 메트릭 보관 | Elasticsearch | Prometheus, 중앙 보관은 Mimir |
| 트레이스 보관 | Elasticsearch (APM) | Tempo |
| 조회·확인 | Kibana Discover·대시보드 | Grafana Explore·대시보드, LogQL 검색 |
| 조건 확인 | Elastic Security 탐지 규칙 | Grafana Alerting |
| 알리기 | Kibana 경보 화면·Webhook 커넥터 | Grafana 경보 화면·Webhook 연락처(contact point) |
| 조치하기 | 연결한 SOAR·대응 앱 → 인증 서버·방화벽 | 같음 |

- 로그만 보면 LGTM의 기본 흐름은 **Alloy → Loki → Grafana**입니다.
- **Prometheus**는 로그가 아니라 CPU 사용률·요청 수 같은 **숫자(메트릭)**를 모아 저장합니다. 중앙에 모아 오래 보관하려면 Mimir로 보냅니다.
- **Loki 라벨**은 서비스·환경처럼 값의 종류가 적은 항목에만 붙입니다. 계정·IP처럼 값이 끝없이 늘어나는 항목은 본문이나 추가 정보(structured metadata)에 둡니다([Loki 라벨](https://grafana.com/docs/loki/latest/get-started/labels/)).
- **Elastic Security**는 보안 전용 탐지·조사·사건 관리 기능이 있는 SIEM입니다. LGTM은 관측(로그·메트릭·트레이스)을 위한 도구 묶음이라, 보안 전용 기능이 필요하면 다른 SIEM이나 업무 앱과 연결합니다.

제품 이름을 바꿔도 각 역할과 연결이 설명된다면 구조를 제대로 이해한 것입니다.

## C10. SIEM 플랫폼 비교

| 플랫폼 | 특징 |
| --- | --- |
| [Elastic Security](https://www.elastic.co/what-is/siem) | Elastic Stack에 쌓인 데이터로 탐지·조사·사건 관리. 이 교재에서 사용 |
| [Splunk Enterprise Security](https://www.splunk.com/en_us/products/enterprise-security.html) | 수집한 데이터의 보안 분석·탐지·조사와 대응 흐름 |
| [Microsoft Sentinel](https://learn.microsoft.com/en-us/azure/sentinel/overview) | 클라우드 SIEM. 데이터 커넥터·정규화·분석 규칙·사건 조사·대응 연동 |
| [Wazuh](https://documentation.wazuh.com/current/getting-started/components/index.html) | 공개 소프트웨어. 서버마다 에이전트를 두고 로그 분석·호스트 보안 감시 |
| [OpenSearch Security Analytics](https://docs.opensearch.org/latest/security-analytics/) | 로그 종류별 필드 대응·탐지·경보와 여러 로그 사이의 상관 분석 |

플랫폼을 비교할 때는 C4의 단계마다 **무엇이 그 일을 하는지**와, 각 플랫폼이 쓰는 **공통 필드 규격**(Elastic은 ECS, Sentinel은 ASIM 등)을 확인합니다. 규격이 다르면 탐지 규칙을 옮길 때 필드 이름을 바꿔야 합니다.

## C11. 연결마다 주고받는 데이터와 실패 지점

C4의 단계 사이에는 연결이 있고, 연결마다 넘겨주는 데이터와 **실패할 수 있는 지점**이 있습니다. 문제가 생기면 어느 연결에서 끊겼는지부터 찾습니다.

| 연결 | 넘겨주는 데이터 | 설계·확인할 것 |
| --- | --- | --- |
| 기록 → 수집 | 원본 로그 | 파일 위치·형식·인코딩, 읽기 권한, 로그 파일 교체(rotation) |
| 수집 → 정규화 | 원본과 수집 정보 | 보내기 실패 시 재시도, 지연 |
| 정규화 → 저장 | 공통 필드로 바뀐 이벤트 | 필드의 뜻·형식, 원본 보존, 해석 실패 처리 |
| 저장 → 탐지 | 검색·집계할 이벤트 | 대상 데이터, 사건 시각, 조회 구간·실행 주기, 지연·중복 |
| 탐지 → 경보 | 규칙, 맞은 조건, 근거 | 경보 ID, 심각도, 근거 이벤트로 돌아가는 길 |
| 경보 → 대응 | 경보 ID·규칙·대상 | 보낼 데이터 형식, 인증, 전달 실패·재전송·중복 |
| 대응 → 조치 | 대상·조치·요청 ID | 승인, 실행 권한, 호출할 API |
| 조치 → 기록 | 조치 결과 | 결과를 남길 곳, 경보 ID와의 연결 |

이 교재의 구성에서 각 실패를 어디서 확인하는지 정리하면 다음과 같습니다.

| 실패 | 확인하는 곳 |
| --- | --- |
| 수집이 멈춤 | Filebeat 터미널의 오류, 문서 수(`_count`)가 늘지 않음 |
| 해석(정규화) 실패 | 문서의 `error.message` 필드 |
| 저장(색인) 실패 | Filebeat 터미널의 `Failed to index … events were dropped!` 경고, Filebeat 폴더 `logs`의 이벤트 로그 |
| 수집 지연 | `@timestamp`와 `event.ingested`의 차이 (C12) |
| 규칙이 경보를 못 만듦 | 규칙의 실행 기록 (9장) |
| 경보가 앱에 안 옴 | 커넥터의 실행 기록, 수신 앱·대응 앱 터미널 (9·10장) |

실제 서비스에서는 로그가 아주 많거나 Elasticsearch가 잠시 멈출 때를 대비해 수집과 저장 사이에 **버퍼**(Kafka 같은 메시지 큐)를 두기도 합니다. 데이터 양, 복구에 걸리는 시간, 잃어도 되는 범위에 따라 정합니다. 이 교재는 버퍼 없이 단순한 흐름으로 갑니다.

## C12. 사건 시각과 수집 시각

로그 문서에는 시각이 여럿 있습니다.

| 필드 | 뜻 | 누가 채우나 (7장 구성) |
| --- | --- | --- |
| `@timestamp` | **사건이 일어난 시각** | 로그 줄에 적힌 시각 (Nginx 파이프라인, Spring JSON) |
| `event.created` | 수집기가 그 줄을 **읽은 시각** | Nginx 파이프라인이 Filebeat의 시각을 옮겨 둠 |
| `event.ingested` | Elasticsearch에 **도착한 시각** | Nginx 파이프라인 (Spring 로그에는 없음) |

사건이 일어나고 Elasticsearch에 들어오기까지는 시간이 걸립니다. 이것이 **수집 지연**입니다. 탐지 규칙은 보통 「1분마다 실행하면서 **사건 시각 기준** 최근 몇 분을 본다」는 식으로 동작합니다.

```mermaid
flowchart LR
    A["12:00:00<br/>로그인 실패 발생<br/>(@timestamp)"] --> B["12:00:40<br/>Elasticsearch 도착<br/>(event.ingested)"]
    B --> C["12:01:00 규칙 실행<br/>최근 6분 = 11:55~12:01<br/>→ 찾음"]
```

조회 구간이 **실행 주기와 같으면**(1분마다 최근 1분만 보면) 늦게 도착한 사건은 이미 지나간 구간에 속해 영영 검사되지 않습니다. 그래서 규칙은 실행 주기보다 **조금 더 넓게**(추가 조회 시간, look-back) 봅니다. 9장 규칙이 1분마다 최근 6분을 보는 이유입니다. 넓게 보면 같은 사건을 두 번 볼 수 있으므로, Elastic Security는 이미 경보를 만든 사건을 기억해 중복 경보를 줄입니다.

조회 구간을 정하려면 실제 지연이 얼마인지 알아야 합니다. Nginx 문서는 `event.ingested`가 있어 바로 잴 수 있지만, Spring 문서에는 없어서 잴 수 없습니다. 운영 환경이라면 모든 로그에 수집 시각을 남기도록 정규화 단계를 맞춰 둡니다.

## 핵심 정리

- SIEM은 흩어진 보안 로그를 모아 조건에 맞으면 경보를 만들고 조사를 돕습니다. 경보는 「조건에 맞았다」는 뜻이지 사고 확정이 아닙니다(C1).
- 보안 로그에는 누가·언제·어디서·무엇을·어떻게·왜를 담고, 원본에 없는 값은 그 값을 아는 곳(앱·인증 서버)에서 기록해야 합니다(C2·C3).
- 로그는 기록→수집→정규화→저장→탐지→경보→대응→조치의 여덟 단계를 거치고, SOAR는 대응 절차를 플레이북으로 자동화합니다(C4·C5).
- ECS는 필드 이름·형식·의미의 기준이고, 변환 규칙은 그 기준에 맞게 바꾸는 프로그램, 매핑은 저장 형식 설정입니다. 이름보다 먼저 값의 뜻을 합의합니다(C6·C7).
- ECS와 OpenTelemetry Semantic Conventions는 하나로 합쳐지는 중이며, ELK·LGTM·여러 SIEM 제품은 같은 역할을 다른 구성요소로 나눠 맡습니다(C8~C10).
- 문제가 생기면 어느 연결에서 끊겼는지 찾고, 탐지 규칙의 조회 구간은 수집 지연을 덮을 만큼 실행 주기보다 넓게 잡습니다(C11·C12).

## 확인 질문

1. 7장의 Nginx 접근 로그에 `admin` 계정의 로그인 실패를 찾는 탐지 규칙을 만들 수 없는 이유는 무엇이고, 어떻게 해결해야 하나요?
2. 두 앱이 모두 `source.ip` 필드를 씁니다. 그런데 한 앱 앞에는 프록시가 있어 모든 값이 `10.0.0.5` 하나뿐입니다. 이 상황에서 생기는 문제와, 이것이 C6·C7의 어느 쪽 문제인지 설명해 보세요.
3. 탐지 규칙을 「1분마다 실행, 최근 1분 조회」로 설정했더니 가끔 경보가 빠집니다. 원인과 해결책은 무엇인가요?
4. 10장의 대응 앱은 SIEM·SOAR·조치 시스템 중 어디에 해당하고, 실제 계정을 막는 것은 무엇인가요?

<details>
<summary>확인 질문 풀이</summary>

1. Nginx는 요청을 앱에 넘길 뿐이라 어느 계정으로 로그인했는지, 인증이 실패했는지 모릅니다(C3). 수집기·변환 규칙은 원본에 없는 값을 만들 수 없으므로, 판단을 내리는 앱이 계정·결과를 기록하도록 해야 합니다. 7장의 Spring 로그가 그 역할을 합니다.
2. 프록시 뒤의 앱은 사용자의 IP가 아니라 프록시의 IP를 적었습니다. 이름(`source.ip`)과 형식(`ip`)은 맞지만 **값의 뜻**이 다릅니다. 메타데이터는 같고 도메인 의미가 다른 C7의 문제입니다. 「출발지 IP별 실패 횟수」 같은 규칙이 모든 사용자를 한 IP로 묶어 버립니다. 앱이 프록시가 넘겨준 원래 사용자 IP(`X-Forwarded-For` 등)를 기록하도록 맞춥니다.
3. 수집 지연 때문입니다. 사건이 일어나고 Elasticsearch에 도착하기까지 시간이 걸리므로, 늦게 도착한 사건은 이미 지나간 1분 구간에 속해 검사되지 않습니다. 조회 구간을 실행 주기보다 넓게(예: 최근 6분) 잡습니다(C12).
4. 경보를 받아 절차를 진행하는 작은 SOAR(대응)입니다. 실제로 계정을 막는 조치는 인증 앱이 합니다(C4·C5).

</details>
