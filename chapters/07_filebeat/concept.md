# 7장 개념 정리 · Filebeat로 로그 모으고 대시보드로 보기

7장 실습에서 로그를 만들고, 모으고, 살펴보는 도구들이 **무엇이고 왜 필요한지** 정리합니다. 따라 할 순서는 [실습](lab.md)에 있고, 실습의 각 단계에는 여기의 개념 번호(C1, C2…)가 📘 표시로 적혀 있습니다.

## C1. 로그 — 시스템이 남기는 사건 기록

**로그(log)**는 프로그램이 「언제, 무슨 일이 있었는지」를 한 줄씩 적어 둔 기록입니다. 웹 서버는 요청이 올 때마다, 앱은 로그인이나 주문을 처리할 때마다 한 줄을 남깁니다.

| 로그 | 누가 남기나 | 담긴 것 |
| --- | --- | --- |
| 접근 로그(access log) | 웹 서버 (Nginx 등) | 요청한 IP, 주소(URL), 응답 코드, 보낸 크기 |
| 앱 로그(application log) | 앱 (Spring Boot 등) | 로그인 성공·실패, 처리한 계정, 오류 내용 |

서버가 한두 대일 때는 서버에 들어가 로그 파일을 직접 열어 봐도 됩니다. 서버가 늘고 로그가 하루 수백만 줄이 되면 그렇게는 찾을 수 없습니다. 그래서 로그를 **한곳에 모아 검색·집계**합니다. 「지난 1시간 동안 500 오류가 몇 번 났나」, 「어느 IP가 로그인에 계속 실패하나」 같은 질문에 바로 답할 수 있게 됩니다.

시스템 안을 들여다보는 이런 일을 **관측(observability)**이라고 부릅니다. 관측에 쓰는 데이터는 보통 세 가지입니다.

| 종류 | 예 | 이 교재에서 |
| --- | --- | --- |
| 로그 | 요청 한 건, 로그인 실패 한 건 | 7~10장에서 다룸 |
| 메트릭(metric) | CPU 사용률, 초당 요청 수 같은 숫자 | 8장에서 비교만 |
| 트레이스(trace) | 요청 하나가 여러 서비스를 거친 경로 | 8장에서 비교만 |

2부(7~10장)는 로그를 모으는 데서 출발해, 그 로그로 공격을 찾아내고 자동으로 막는 데까지 이어집니다.

```mermaid
flowchart LR
    A["로그 생성<br/>(7장)"] --> B["Filebeat로 수집<br/>(7장)"]
    B --> C["Kibana에서 확인<br/>(7장)"]
    C --> D["탐지 규칙·경보<br/>(9장)"]
    D --> E["Webhook 전송<br/>(9장)"]
    E --> F["대응 앱이 계정 차단<br/>(10장)"]
```

## C2. 프록시 — 요청을 대신 전달하는 서버

학생이 조교에게 질문하면, 조교가 교수에게 전하고 교수의 답을 다시 학생에게 전해 줍니다. 이렇게 **요청과 응답을 대신 전달하는 역할**을 **프록시(proxy)**라고 하고, 이 일을 하는 서버를 **프록시 서버**라고 합니다.

```mermaid
flowchart LR
    S["학생"] <-->|질문 · 답변| T["조교"]
    T <-->|질문 · 답변| P["교수"]
```

프록시는 **누구 편에 서 있느냐**에 따라 두 가지로 나뉩니다.

| 종류 | 비유 | 하는 일 | 예 |
| --- | --- | --- | --- |
| 포워드 프록시 | 학생 쪽 조교 | **사용자를 대신해** 바깥 서버에 요청 | 회사·학교 네트워크의 인터넷 출입구 |
| 리버스 프록시 | 교수 쪽 접수 창구 | **서버들을 대표해** 요청을 받아 알맞은 서버로 넘김 | Nginx, Kubernetes Ingress Controller |

```mermaid
flowchart LR
    subgraph F["포워드 프록시"]
        S1["학생"] --> F1["조교"]
        F1 --> P1["교수 A"]
        F1 --> P2["교수 B"]
    end
    subgraph R["리버스 프록시"]
        S2["학생"] --> R1["접수 창구"]
        R1 -->|수학 질문| P3["수학 교수"]
        R1 -->|영어 질문| P4["영어 교수"]
    end
```

리버스 프록시를 쓰면 사용자는 뒤에 어떤 서버가 몇 대 있는지 몰라도 됩니다. 접수 창구 하나에만 요청하면 됩니다. 그리고 **모든 요청이 접수 창구를 지나가므로**, 이곳의 기록(접근 로그)만 모아도 서비스 전체에 들어온 요청을 볼 수 있습니다.

## C3. Nginx와 Kubernetes Ingress — 여러 앱 앞의 입구

**Nginx**는 널리 쓰이는 웹 서버이자 리버스 프록시입니다. Spring Boot로 만든 앱 여러 개 앞에 Nginx를 두면, Nginx가 요청의 도메인을 보고 알맞은 앱으로 넘기고 응답을 사용자에게 돌려줍니다([Nginx 공식 안내](https://nginx.org/en/docs/beginners_guide.html#proxy)). 이때 요청한 IP, URL, 응답 코드를 **접근 로그**에 한 줄씩 남깁니다.

```mermaid
flowchart LR
    A["Spring 앱 A"] <-->|shop.example.com| N["Nginx"]
    B["Spring 앱 B"] <-->|api.example.com| N
    C["Spring 앱 C"] <-->|admin.example.com| N
    N <-->|요청 · 응답| U["사용자"]
```

그림은 앱을 왼쪽, 사용자를 오른쪽에 두었습니다. 요청은 오른쪽에서 왼쪽으로, 응답은 그 반대로 오가므로 선 하나에 양쪽 화살표로 그렸습니다.

**Kubernetes**(컨테이너로 만든 앱을 여러 서버에 나눠 띄우고 관리하는 플랫폼)에서는 같은 구조를 다음 부품으로 만듭니다([Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/), [Service](https://kubernetes.io/docs/concepts/services-networking/service/)).

| 부품 | 하는 일 |
| --- | --- |
| Pod | 앱이 실제로 실행되는 단위. 같은 앱을 여러 개 띄울 수 있음 |
| Service | 같은 앱의 Pod 여러 개를 하나의 주소로 묶음 |
| Ingress | 「이 도메인·경로는 이 Service로」라는 **연결 규칙** |
| Ingress Controller | Ingress 규칙을 읽어 **실제로 요청을 넘기는 프로그램** (ingress-nginx 등) |

```mermaid
flowchart LR
    subgraph K["Kubernetes"]
        A["Spring 앱 A Pod"] <--> SA["Service A"]
        B["Spring 앱 B Pod"] <--> SB["Service B"]
        C["Spring 앱 C Pod"] <--> SC["Service C"]
        SA <-->|shop.example.com| I["Ingress Controller"]
        SB <-->|api.example.com| I
        SC <-->|admin.example.com| I
    end
    I <-->|요청 · 응답| U["사용자"]
```

Ingress는 규칙이고 Ingress Controller는 그 규칙을 실행하는 프로그램이라는 점을 구분합니다. 어느 쪽이든 입구 역할을 하는 프로그램이 접근 로그를 남깁니다. 이번 실습에서는 Nginx와 Spring 앱을 실제로 띄우지 않고, 그 형식을 흉내 낸 **샘플 로그**를 Python으로 만들어 씁니다.

## C4. 두 가지 로그 형식 — 접근 로그와 JSON 로그

실습의 샘플 로그는 **같은 요청 하나를 두 파일에 한 줄씩** 기록합니다. 앞단의 Nginx와 뒤쪽의 Spring 앱이 같은 요청을 각자 기록하는 실제 상황을 흉내 낸 것입니다.

### Nginx 접근 로그 — 정해진 순서의 텍스트

```text
198.51.100.23 - - [11/Dec/2026:12:32:25 +0900] "POST /api/auth/login HTTP/1.1" 401 180 "-" "curl/8.10.1"
```

| 부분 | 값 | 뜻 |
| --- | --- | --- |
| 1 | `198.51.100.23` | 요청한 IP |
| 2·3 | `- -` | 자리 채움 `-`와 HTTP 인증 사용자 (없어서 `-`) |
| 4 | `[11/Dec/2026:12:32:25 +0900]` | 요청 시각과 시간대 |
| 5 | `"POST /api/auth/login HTTP/1.1"` | 메서드, 경로, HTTP 버전 |
| 6 | `401` | 응답 코드 |
| 7 | `180` | 보낸 응답 본문의 크기(바이트) |
| 8 | `"-"` | 어느 페이지에서 왔는지(Referer) |
| 9 | `"curl/8.10.1"` | 요청한 프로그램(User-Agent) |

이 형식은 Nginx의 기본 형식(combined)이라 **어느 칸이 무엇인지 미리 알려져 있습니다.** 그래서 이미 만들어진 해석 규칙(C6의 모듈)을 그대로 쓸 수 있습니다. 대신 한 줄짜리 텍스트라서 누군가 칸을 나눠 이름을 붙여 줘야 검색·집계할 수 있습니다.

### Spring 앱 로그 — 한 줄에 JSON 하나

```json
{"@timestamp":"2026-12-11T12:32:25.000+09:00","event.dataset":"spring.application",
 "event.category":["authentication"],"event.action":"login_failed","event.outcome":"failure",
 "source.ip":"198.51.100.23","user.name":"admin","url.path":"/api/auth/login",
 "http.response.status_code":401,"log.level":"WARN","message":"Invalid credentials", …}
```

(보기 좋게 줄을 나눴지만 실제 파일에서는 한 줄입니다.) 한 줄에 JSON 객체 하나를 쓰는 형식을 **NDJSON**(Newline Delimited JSON)이라고 합니다. 앱이 직접 정한 형식이라 미리 만들어진 해석 규칙은 없지만, **이름표가 이미 붙어 있어** JSON으로 읽기만 하면 됩니다.

| | Nginx 접근 로그 | Spring JSON 로그 |
| --- | --- | --- |
| 형식 | 순서가 정해진 텍스트 | 이름표가 붙은 JSON |
| 앱만 아는 정보 | 없음 (계정, 로그인 결과를 모름) | 있음 (`user.name`, `event.action`) |
| 해석 방법 | 이미 만들어진 규칙(Nginx 모듈) | JSON으로 읽기(`ndjson`) |

Nginx는 요청을 앱에 넘길 뿐이라 **로그인에 성공했는지, 어느 계정인지는 모릅니다.** 401 응답만 보입니다. 그런 정보는 판단을 내린 앱이 기록해야 합니다. 9장의 탐지 규칙이 Spring 로그를 쓰는 이유입니다.

Spring 로그의 필드 이름(`source.ip`, `user.name`, `event.outcome`…)은 **ECS**(Elastic Common Schema)라는 공통 필드 규격을 따랐습니다. Nginx 모듈도 접근 로그를 해석해 같은 이름으로 저장합니다. 덕분에 두 로그를 같은 필드 이름으로 함께 검색할 수 있습니다. ECS는 8장에서 자세히 다룹니다.

### 샘플 로그에 담긴 이야기

샘플 로그에는 평범한 요청 사이에 공격 네 가지가 섞여 있습니다. 공격 IP(`198.51.100.x`, `203.0.113.x`)는 문서 예시용으로 따로 떼어 둔 주소이고, 일반 요청 IP(`10.20.0.x`)는 회사 안에서만 쓰는 내부망 주소라 실제 누군가의 주소가 아닙니다. 계정 이름(`alice`, `bob`, `carol`, `admin`)과 `example.com` 주소도 지어낸 값입니다.

| 장면 | 출발지 IP | 기본 건수 | 로그에 남는 모습 |
| --- | --- | ---: | --- |
| 일반 요청 | `10.20.0.10`~`10.20.0.13` | 750 | 대부분 200, 일부 500 오류 |
| 계정 공격 | `198.51.100.23` | 62 | 로그인 실패(401) 59번 → 성공 → 관리자 화면 거부(403) → 고객 데이터 25MB 내려받기 |
| 경로 스캔 | `203.0.113.45` | 50 | `.env`, `.git/config`, `actuator/env` 같은 숨은 경로를 찔러 봄 → 404 |
| SQL 인젝션 시도 | `203.0.113.66` | 37 | 주소에 SQL 조각을 끼워 넣음(`OR 1=1`, `UNION SELECT`), `sqlmap` → 403 |
| 요청 폭주 | `198.51.100.99` | 101 | 상품 API에 30초 동안 몰아서 요청 → 일부 429(요청이 너무 많음) |

공격 네 무리는 모두 **최근 4분 안에**, 무리마다 **30초 안에** 몰려 있습니다. 9장의 탐지 규칙이 「최근 6분」만 보더라도 공격이 빠짐없이 걸리게 하려는 것입니다.

## C5. Filebeat — 파일을 읽어 보내는 수집기

**Filebeat**는 서버의 로그 파일을 계속 지켜보다가, **새로 추가된 줄만** 읽어 Elasticsearch(또는 중간 가공 서버인 Logstash)로 보내는 작은 프로그램입니다. Elastic이 만든 데이터 수집기 묶음인 **Beats**의 하나입니다.

| Beats | 모으는 것 |
| --- | --- |
| Filebeat | 로그 파일 |
| Metricbeat | CPU·메모리 같은 메트릭 |
| Packetbeat | 네트워크 패킷 |
| Winlogbeat | Windows 이벤트 로그 |

```mermaid
flowchart LR
    L1["spring.log"] --> I1["입력: filestream"]
    L2["nginx.log"] --> I2["입력: Nginx 모듈"]
    I1 --> Q["Filebeat 안의 대기열"]
    I2 --> Q
    Q --> O["출력: Elasticsearch"]
    R[("registry<br/>어디까지 읽었나")] -.- I1
    R -.- I2
```

- **입력(input)**: 어떤 파일을 어떻게 읽을지 정합니다. 파일마다 읽는 일꾼(harvester)이 하나씩 붙어, 파일 끝에 줄이 추가되면 그 줄을 읽습니다.
- **출력(output)**: 읽은 줄을 어디로 보낼지 정합니다. 출력은 하나만 켤 수 있습니다.
- **registry**: 파일마다 어디까지 읽었는지 적어 둡니다(C10). 그래서 Filebeat를 껐다 켜도 처음부터 다시 보내지 않습니다.

Filebeat는 로그 파일이 있는 **그 서버**에서 실행합니다. 실제 서비스라면 Nginx 서버마다, 앱 서버마다 Filebeat가 하나씩 돌고, 모두 같은 Elasticsearch로 보냅니다. 이 교재에서는 한 컴퓨터에 모두 있습니다.

## C6. 입력 방식 두 가지 — filestream과 모듈

Filebeat는 로그 형식에 따라 두 가지 방법으로 읽습니다.

| | `filestream` 입력 | 모듈(module) |
| --- | --- | --- |
| 언제 쓰나 | 직접 만든 앱 로그 | Nginx·Apache·MySQL처럼 **알려진** 프로그램의 로그 |
| 설정 위치 | `filebeat.yml`의 `filebeat.inputs` | `modules.d/nginx.yml` 같은 모듈 파일 |
| 해석 | Filebeat가 직접 (`ndjson` 파서로 JSON 읽기) | Elasticsearch의 **ingest pipeline**이 텍스트를 나눔 |
| 덤 | 없음 | 해석 규칙, 필드 정의, 예제 대시보드가 함께 들어 있음 |
| 이번 실습 | `spring.log` | `nginx.log` |

### filestream과 ndjson 파서

`filestream`은 파일에 추가되는 줄을 계속 읽는 입력입니다. `parsers`에 `ndjson`을 넣으면 한 줄을 JSON으로 읽어 필드로 바꿉니다.

| 설정 | 뜻 |
| --- | --- |
| `id: spring-log` | 입력의 고유 이름. registry가 이 이름으로 읽은 위치를 기억하므로 바꾸지 않습니다 |
| `paths` | 읽을 파일. 여러 개, `*.log` 같은 패턴도 가능 |
| `target: ""` | JSON 속성을 문서의 맨 위 필드로 둡니다. `target: "app"`이면 `app.source.ip`처럼 한 단계 아래에 들어갑니다 |
| `overwrite_keys: true` | 로그 안의 `@timestamp` 같은 값이 Filebeat가 붙이는 기본값보다 우선합니다. 빼면 **읽은 시각**이 `@timestamp`가 됩니다 |
| `add_error_key: true` | JSON으로 읽지 못한 줄에 실패 이유 `error.message`를 붙입니다. 그 줄은 이 설정이 없어도 원문 그대로 `message`에 저장되지만, 이 표시가 있어야 골라낼 수 있습니다 |
| `expand_keys: true` | `"log.level"` 같은 점 이름을 `log` 안의 `level`처럼 구조로 펼칩니다 |

### 모듈과 ingest pipeline

Nginx 모듈은 접근 로그 한 줄을 **그대로** Elasticsearch에 보내면서, 「이 규칙으로 해석해 달라」고 **ingest pipeline**(Elasticsearch가 문서를 저장하기 직전에 거치는 처리 단계)의 이름을 함께 보냅니다. 파이프라인이 텍스트를 칸별로 나눠 ECS 필드로 바꾸고, User-Agent를 브라우저·운영체제로 풀어 줍니다.

```mermaid
flowchart LR
    N["nginx.log 한 줄<br/>(텍스트)"] --> F["Filebeat<br/>Nginx 모듈"]
    F -- "원문 + 파이프라인 이름" --> P["Elasticsearch<br/>ingest pipeline<br/>칸 나누기 · ECS 필드로"]
    P --> I[("저장")]
    S["spring.log 한 줄<br/>(JSON)"] --> G["Filebeat<br/>filestream + ndjson"]
    G -- "필드로 바뀐 문서" --> I
```

해석이 끝난 Nginx 문서에는 이런 필드가 생깁니다.

| 필드 | 값 |
| --- | --- |
| `event.dataset` | `nginx.access` |
| `source.ip` | `198.51.100.23` |
| `http.request.method` | `POST` |
| `url.original` | `/api/auth/login` |
| `http.response.status_code` | `401` |
| `user_agent.name` | `curl` |
| `event.original` | 원래 한 줄 전체 |

모듈 덕분에 칸을 나누는 코드를 직접 짜지 않고도 검색·차트에 쓸 필드를 얻습니다. 모듈 안에는 access(접근 로그), error(오류 로그), ingress_controller(Kubernetes의 Ingress Controller인 ingress-nginx 로그)처럼 로그 종류별 설정 묶음인 **fileset**이 있고, 필요한 것만 켭니다.

## C7. 접속 설정과 키스토어

`filebeat.yml`의 `output.elasticsearch`는 「어디로, 누구로, 무엇을 믿고」 보낼지 정합니다. 표의 마지막 줄 `setup.kibana.host`는 출력 설정이 아니라 `setup` 명령이 쓰는 Kibana 주소입니다.

| 설정 | 값 | 뜻 |
| --- | --- | --- |
| `hosts` | `https://localhost:9200` | 보낼 Elasticsearch 주소 |
| `username` / `password` | `elastic` / `${ES_PWD}` | 로그인 계정. 비밀번호는 키스토어에서 꺼냄 |
| `ssl.certificate_authorities` | `…/config/certs/http_ca.crt` | 믿을 인증 기관(CA) 인증서 |
| `preset` | `latency` | 적게 모아 자주 보내 지연을 줄이는 성능 설정 |
| `setup.kibana.host` | `http://localhost:5601` | `setup` 명령이 대시보드를 설치할 Kibana |

실습에서는 1장에서 비밀번호를 정한 `elastic` 계정을 그대로 씁니다. 이 계정은 모든 권한을 가진 최고 관리자입니다. 실제 운영에서는 설치용(setup)과 로그 보내기용(writer)처럼 꼭 필요한 권한만 준 Filebeat 전용 사용자나 API 키를 따로 만들어 씁니다([권한 나누기](https://www.elastic.co/guide/en/beats/filebeat/8.19/feature-roles.html)).

### 인증서 — 접속한 서버가 진짜인지 확인

Elasticsearch는 스스로 만든 CA로 HTTPS 인증서를 발급합니다(1장 C10). Python 실습에서는 내 컴퓨터 안에서만 통신하므로 `verify_certs=False`로 확인을 껐지만(1장 C13), Filebeat에는 **그 CA의 인증서 파일** `http_ca.crt`를 알려 주어 제대로 확인하게 합니다. 같은 폴더의 `http.p12`는 서버 자신의 인증서와 비밀 키 묶음이라 여기에 쓰는 파일이 아닙니다.

Filebeat의 기본 확인 방식(`ssl.verification_mode`의 기본값 `full`)은 인증서가 이 CA에서 발급됐는지와 함께, 접속한 주소의 이름(`localhost`)이 인증서에 적혀 있는지도 봅니다([SSL 설정](https://www.elastic.co/guide/en/beats/filebeat/8.19/configuration-ssl.html#client-verification-mode)). 인터넷의 예제에서 `ssl.verification_mode: none`으로 확인을 끄는 설정을 볼 수 있지만, 그러면 서버인 척하는 상대에게도 비밀번호를 보내게 되므로 쓰지 않습니다.

### 키스토어 — 설정 파일에 비밀번호를 적지 않기

`filebeat.yml`에 비밀번호를 그대로 적으면, 설정 파일을 공유하거나 화면에 띄울 때 함께 드러납니다. Filebeat의 **키스토어(keystore)**는 비밀 값을 `data/filebeat.keystore` 파일에 따로 담아 두는 보관함입니다(1장 C13의 `.env`와 같은 생각입니다).

```mermaid
flowchart LR
    K[("data/filebeat.keystore<br/>ES_PWD = ••••")] -- "실행할 때 채움" --> Y["filebeat.yml<br/>password: ${ES_PWD}"]
    Y --> E["Elasticsearch 로그인"]
```

- 설정 파일의 `${이름}`은 실행할 때 **키스토어 → 환경 변수** 순서로 찾아 바꿉니다.
- macOS 설정 파일의 `${HOME}`도 같은 방법으로 환경 변수 `HOME`(내 홈 폴더, `/Users/내이름`)으로 바뀝니다. 그래서 설정 파일에 내 계정 이름을 적지 않아도 됩니다.
- 키스토어 파일은 Filebeat 폴더 안에만 있습니다. 교재 저장소에는 비밀번호가 들어가지 않습니다.
- 값은 `keystore add` 명령 뒤에 적지 않고, 명령이 `Enter value for …:`로 물을 때 입력합니다. 명령줄에 적으면 터미널의 명령 기록(위 화살표로 다시 부르는 목록)에 비밀번호가 남기 때문입니다.
- 키스토어는 값을 알아보기 어렵게 바꿔(난독화) 저장할 뿐 강한 암호는 아닙니다([키스토어](https://www.elastic.co/guide/en/beats/filebeat/8.19/keystore.html)). 그래서 Filebeat 폴더, 특히 `data` 폴더를 남에게 주거나 공개 저장소에 올리지 않습니다.

### preset — 빨리 보낼까, 모아서 보낼까

Filebeat는 보통 여러 줄을 모아 한꺼번에 보냅니다. 효율은 좋지만 로그가 Elasticsearch에 보이기까지 시간이 걸립니다. `preset: latency`는 적게 모아 자주 보내 **지연을 줄이는** 설정입니다. 9장에서 로그를 넣고 탐지 결과를 바로 확인하려고 씁니다. 이 밖에 무난한 출발점인 `balanced`, 많은 양을 보낼 때 쓰는 `throughput`, 보낼 양이 적은 수집기를 아주 많이 둘 때 자원을 아끼는 `scale`이 있습니다. `preset`을 적지 않으면 개별 값을 직접 정하는 `custom`이 적용됩니다([출력 설정](https://www.elastic.co/guide/en/beats/filebeat/8.19/elasticsearch-output.html#_preset)).

## C8. setup이 준비하는 것 — 템플릿·파이프라인·대시보드

`filebeat setup`은 **로그를 받을 자리를 미리 마련하는** 명령입니다. 수집을 시작하지는 않습니다. 보통 처음 한 번만 실행합니다.

| 준비하는 것 | 어디에 | 하는 일 |
| --- | --- | --- |
| 인덱스 템플릿 `filebeat-8.19.21` | Elasticsearch | 새 인덱스가 만들어질 때 쓸 **매핑**(필드마다의 형식). 예: `source.ip`는 `ip`, `@timestamp`는 `date`, `event.outcome`은 `keyword` |
| ILM 정책 `filebeat` | Elasticsearch | 인덱스 수명 관리(ILM, Index Lifecycle Management) 규칙. 인덱스가 커지면 새 인덱스로 넘김 (C9) |
| ingest pipeline | Elasticsearch | 모듈이 쓸 해석 규칙 (C6) |
| 대시보드와 데이터 뷰 `filebeat-*` | Kibana | Nginx 등 모듈별 예제 화면 |

템플릿이 먼저 있어야 `source.ip`가 IP 형식으로 저장되어 「`198.51.100.0/24` 대역」 같은 검색이 됩니다. 템플릿 없이 데이터부터 들어가면 Elasticsearch가 값을 보고 형식을 짐작하는데, IP가 그냥 글자로 저장되는 식으로 어긋날 수 있습니다.

## C9. 데이터 스트림과 백킹 인덱스

Filebeat 8은 로그를 일반 인덱스가 아니라 **데이터 스트림(data stream)**에 넣습니다. 데이터 스트림은 로그처럼 **시간 순서로 계속 쌓이기만 하는** 데이터를 위한 이름표입니다.

```mermaid
flowchart LR
    W["Filebeat가 쓰기"] --> DS["데이터 스트림<br/>filebeat-8.19.21"]
    DS --> B1[("백킹 인덱스<br/>…-000001<br/>지금 쓰는 곳")]
    B1 -. "커지면 롤오버" .-> B2[("백킹 인덱스<br/>…-000002<br/>새로 쓰는 곳")]
    Q["검색: filebeat-*"] --> DS
```

- 실제 문서는 `.ds-filebeat-8.19.21-2026.12.11-000001`처럼 `.ds-`로 시작하는 **백킹 인덱스(backing index)**에 저장됩니다. 이름 가운데의 날짜는 그 인덱스를 만든 날이고, 끝의 번호는 몇 번째로 만든 백킹 인덱스인지를 나타냅니다.
- 인덱스가 정해진 크기나 기간을 넘으면 ILM이 새 백킹 인덱스를 만들어 쓰기를 넘깁니다(롤오버). 오래된 인덱스는 정책에 따라 지울 수 있습니다.
- 사용자는 백킹 인덱스를 직접 고르지 않고 `filebeat-*`로 검색합니다.
- 데이터 스트림 문서에는 반드시 `@timestamp`가 있어야 하고, 기본적으로 **추가만** 합니다. 고치거나 지우는 일은 드뭅니다.

노드가 하나뿐인 실습 환경에서는 복제본을 둘 곳이 없어 데이터 스트림 상태가 `YELLOW`로 나옵니다. 검색·수집에는 문제가 없습니다(1장 C15).

## C10. Registry — 어디까지 읽었는지 기억하기

Filebeat는 파일마다 **몇 번째 바이트까지 읽었는지**(offset)를 registry에 적습니다. 압축을 푼 폴더에서 실행했다면 `data/registry` 폴더입니다. Windows의 레지스트리와는 관계없는, Filebeat가 쓰는 일반 파일입니다.

| 상황 | Filebeat의 동작 |
| --- | --- |
| Filebeat를 껐다 켬 | 적어 둔 위치부터 이어 읽음. 이미 보낸 줄은 다시 보내지 않음 |
| 파일 끝에 줄이 추가됨 (`--append`) | 추가된 줄만 읽어 보냄 |
| Elasticsearch의 데이터만 지움 | registry는 「이미 보냈다」고 기억하므로 **다시 보내지 않음** |
| 파일을 통째로 새로 씀 | 짧아진 것을 알아채면 처음부터 다시 읽지만, 알아채기 전에 예전 길이만큼 다시 써졌으면 예전 위치부터 이어 읽어 **앞부분이 빠질 수 있음** |

그래서 Filebeat가 읽고 있는 파일에는 **덧붙이기(`--append`)만** 합니다. 처음부터 다시 수집하고 싶으면 데이터 스트림과 registry를 **함께** 초기화합니다(실습 12절).

## C11. Discover와 KQL

**Discover**는 저장된 문서를 시간순으로 훑어보는 Kibana 화면입니다.

| 화면 요소 | 하는 일 |
| --- | --- |
| 데이터 뷰(Data view) | 어느 인덱스를 볼지 (`filebeat-*`) 와 시간 필드(`@timestamp`)를 정해 둔 설정 |
| 시간 범위 | 오른쪽 위. 이 범위 밖의 문서는 **아예 보이지 않음** |
| 검색창 | KQL로 조건을 적음 |
| 막대 그래프 | 시간대별 문서 수 |
| 필드 목록 | 왼쪽. 필드를 표에 열로 추가 |

시간 범위는 **`@timestamp`(사건이 일어난 시각)** 기준입니다. 샘플 로그는 만든 시각 직전 60분에 걸쳐 퍼져 있으므로, 한참 뒤에 보면 기본값 `Last 15 minutes`에서는 아무것도 안 보입니다.

**KQL**(Kibana Query Language)은 Kibana 검색창에 쓰는 짧은 검색 문법입니다.

| KQL | 뜻 |
| --- | --- |
| `event.dataset: "nginx.access"` | 필드가 이 값인 문서 |
| `http.response.status_code: 500` | 숫자 필드도 같은 꼴 |
| `http.response.status_code >= 400` | 범위 |
| `a and b`, `a or b`, `not a` | 조건 잇기 |
| `source.ip: 198.51.100.0/24` | IP 대역 (IP 형식 필드라서 가능) |
| `url.original: *actuator*` | `*`는 아무 글자 |

## C12. 대시보드와 Lens — 집계를 차트로

**대시보드**는 여러 차트를 한 화면에 모아 둔 것입니다. 대시보드는 데이터를 따로 저장하지 않습니다. **검색 조건과 차트 설정**만 저장해 두었다가, 열 때마다 `filebeat-*`에서 그 시간 범위의 데이터를 새로 집계합니다. 그래서 다음 세 가지가 맞아야 차트가 그려집니다.

- 차트가 쓰는 필드가 문서에 있어야 합니다 (모듈이 해석해 만든 필드 등).
- 데이터 뷰가 그 데이터를 가리켜야 합니다.
- 대시보드의 시간 범위 안에 데이터가 있어야 합니다.

**Lens**는 필드를 끌어다 놓아 차트를 만드는 편집기입니다. 차트의 각 칸(Slice by, Horizontal axis 등)에 **함수**를 골라 넣는데, 함수마다 Elasticsearch 집계 하나에 해당합니다.

| Lens 함수 | Elasticsearch 집계 | 하는 일 |
| --- | --- | --- |
| Top values | `terms` | 같은 값끼리 묶고, 문서가 많은 순서로 위에서 N개 |
| Date histogram | `date_histogram` | 시간 구간(1분, 1시간…)마다 묶음 |
| Intervals | `histogram`·`range` | 숫자를 일정 간격의 구간으로 묶음 |
| Count (Count of records) | 문서 수 | 묶음마다 문서가 몇 건인지. 따로 필드를 고르지 않음 |
| Unique Count | `cardinality` | 서로 다른 값이 몇 개인지 |

숫자 필드(`http.response.status_code`)를 끌어다 놓으면 Lens는 **Intervals**를 먼저 고릅니다. 응답 코드는 크기를 재는 숫자가 아니라 **종류를 나타내는 번호**이므로 Top values로 바꿔야 코드별로 정확히 묶입니다. Top values는 기본으로 상위 3~5개 값만 따로 보여 주고 나머지는 `Other`로 뭉치므로, 개수도 늘립니다.

Nginx와 Spring이 **같은 요청을 한 번씩** 기록하므로 `filebeat-*` 전체를 세면 요청이 두 번 세어집니다. 차트마다 `event.dataset: "spring.application"`처럼 한쪽만 고르는 이유입니다.

## 핵심 정리

- 로그는 사건을 한 줄씩 남긴 기록이고, 여러 서버의 로그를 한곳에 모아야 검색·집계·경보가 가능합니다(C1).
- 리버스 프록시(Nginx, Ingress Controller)는 서비스 앞의 입구라 모든 요청이 접근 로그에 남습니다. 계정·로그인 결과처럼 앱만 아는 정보는 앱 로그에 남겨야 합니다(C2~C4).
- Filebeat는 파일에 추가된 줄만 읽어 보내고, 어디까지 읽었는지 registry에 기억합니다(C5·C10).
- 직접 만든 JSON 로그는 `filestream` + `ndjson`으로, 알려진 형식은 모듈 + ingest pipeline으로 필드를 만듭니다(C6).
- 비밀번호는 키스토어에 두고 `${ES_PWD}`로 부르며, Elasticsearch 인증서는 `http_ca.crt`로 확인합니다(C7).
- `setup`은 템플릿·파이프라인·대시보드를 미리 설치하고, 로그는 데이터 스트림의 백킹 인덱스에 쌓입니다(C8·C9).
- Discover는 시간 범위와 KQL로 문서를 찾고, Lens의 Top values·Date histogram·Count는 각각 terms·date_histogram·문서 수 집계입니다(C11·C12).

## 확인 질문

1. Nginx 접근 로그만으로는 9장의 「같은 IP·계정의 로그인 실패」 규칙을 만들기 어렵습니다. 왜 그런가요?
2. `ndjson` 파서에서 `overwrite_keys: true`를 빼면 문서의 `@timestamp`는 무엇이 되고, 어떤 문제가 생기나요?
3. Kibana에서 Filebeat 데이터 스트림을 지운 뒤 Filebeat를 다시 켰는데 문서가 하나도 들어오지 않습니다. 이유와 해결 방법은 무엇인가요?
4. Lens에서 `http.response.status_code`를 Slice by에 끌어다 놓으면 어떤 함수가 골라지고, 왜 Top values로 바꾸나요?
5. 「샘플 로그 모니터링」 대시보드의 요청 수 차트에 `event.dataset` 조건을 빼면 숫자가 어떻게 달라지나요?

<details>
<summary>확인 질문 풀이</summary>

1. Nginx는 요청을 앱에 넘길 뿐이라 어느 계정으로 로그인했는지, 인증에 실패했는지를 모릅니다. 401 응답 코드만 남습니다. 계정(`user.name`)과 인증 결과(`event.outcome`)는 판단한 앱(Spring)의 로그에 있습니다.
2. Filebeat가 붙이는 기본값, 즉 **줄을 읽은 시각**이 됩니다. 60분에 걸친 로그가 모두 수집한 순간 한 점에 몰려, 시간대별 차트와 「최근 6분」 같은 탐지 조건이 사건 시각과 어긋납니다.
3. registry가 「이미 보냈다」고 기억하고 있어 기존 줄을 다시 보내지 않기 때문입니다. Filebeat를 끄고 `data/registry` 폴더의 이름을 바꾼(또는 지운) 뒤 다시 켜면 처음부터 읽습니다.
4. 숫자 필드라 Intervals(구간 묶기)가 골라집니다. 응답 코드는 종류를 나타내는 번호이므로 값마다 정확히 묶는 Top values(terms 집계)가 맞습니다.
5. 같은 요청이 Nginx와 Spring 로그에 한 번씩 있으므로 대략 두 배가 됩니다.

</details>
