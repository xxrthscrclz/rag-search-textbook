# 9장 개념 정리 · 탐지 규칙으로 경보 만들고 Webhook으로 보내기

8장에서 나눈 여덟 단계 가운데 **탐지**와 **경보**를 만듭니다. Elastic Security의 탐지 규칙이 「같은 IP와 계정의 반복 로그인 실패」를 찾아 경보를 만들고, Kibana가 그 경보를 JSON으로 바꿔 우리가 만든 작은 앱에 보냅니다. 실습의 각 단계에는 여기의 개념 번호(C1, C2…)가 📘 표시로 적혀 있습니다.

## C1. 탐지 규칙 — 정해진 주기로 도는 저장된 검색

**탐지 규칙**(detection rule)은 「어떤 데이터에서, 어떤 조건을, 얼마나 자주 찾을지」를 저장해 둔 검색입니다. Kibana는 규칙을 정해진 주기마다 실행하고, 조건에 맞는 결과가 있으면 **경보**(alert)를 만듭니다([Elastic Security 탐지 규칙](https://www.elastic.co/guide/en/security/8.19/about-rules.html)).

8장 8절에서는 사람이 Dev Tools에서 집계를 직접 실행해 「(198.51.100.23, admin) 59건」을 찾았습니다. 탐지 규칙은 같은 계산을 **1분마다 대신 실행**하고, 결과를 경보 문서로 남깁니다.

| | 사람이 집계 실행 (8장) | 탐지 규칙 (9장) |
| --- | --- | --- |
| 언제 실행하나 | 사람이 요청을 보낼 때 | 정해진 주기마다 자동으로 |
| 결과는 어디에 | 화면에 한 번 보이고 끝 | 경보 문서로 저장, Alerts 화면에서 관리 |
| 다음 단계 | 사람이 보고 판단 | 액션으로 다른 시스템에 알림(C8) |

규칙은 네 부분으로 나눠 정합니다. 규칙 만들기 화면의 네 단계도 이 순서입니다.

| 단계 | 정하는 것 | 이번 실습 값 |
| --- | --- | --- |
| Define rule | 어떤 데이터에서 무엇을 찾나 | `filebeat-*`, 로그인 실패 KQL, IP·계정별 10건 이상 |
| About rule | 이름·설명·심각도 | 반복 로그인 실패 탐지, High |
| Schedule rule | 얼마나 자주, 얼마만큼 되돌아보나 | 1분마다, 추가 5분 |
| Rule actions | 경보가 나면 어디로 알리나 | Webhook(나중에 연결) |

## C2. 규칙 유형 — 무엇을 기준으로 경보를 만드나

Elastic Security에는 여러 규칙 유형이 있습니다. 찾으려는 행동에 따라 고릅니다([규칙 유형](https://www.elastic.co/guide/en/security/8.19/about-rules.html#rule-types)).

| 유형 | 경보를 만드는 기준 | 예 |
| --- | --- | --- |
| Custom query | 조건에 맞는 이벤트 **하나하나** | 관리자 화면에 접근한 요청마다 |
| Threshold | 조건에 맞는 이벤트를 **묶어 센 수**가 기준 이상 | 같은 IP·계정의 로그인 실패가 10건 이상 |
| Event Correlation (EQL) | 이벤트가 **정해진 순서**로 일어남 | 로그인 실패 여러 번 → 성공 → 고객 데이터 내려받기 |
| Indicator match | 이벤트 값이 **위협 정보 목록**에 있음 | 알려진 공격 IP에서 온 요청 |
| New terms | 처음 보는 값이 나타남 | 그 계정에 처음 보는 IP로 로그인 |
| ES\|QL | ES\|QL(파이프 방식 조회 언어) 검색 결과의 줄 | IP별 실패 수가 기준을 넘은 줄 |
| Machine learning | 평소와 다른 패턴 | 평소보다 훨씬 많은 요청 |

로그인 실패 한 번은 흔한 일입니다. 문제는 **같은 곳에서 짧은 시간에 여러 번** 일어날 때이므로, 이번 실습은 **Threshold**를 씁니다.

## C3. Threshold 규칙 — 묶어서 세고 기준을 넘으면 경보

Threshold 규칙은 세 가지를 정합니다.

| 항목 | 뜻 | 이번 실습 값 |
| --- | --- | --- |
| Custom query | 셀 이벤트를 고르는 KQL | `event.dataset: "spring.application" and event.category: "authentication" and event.outcome: "failure"` |
| Group by | 무엇끼리 묶어 셀지 | `source.ip`, `user.name` |
| Threshold | 한 묶음이 몇 건 이상이면 경보인지 | `10` |

Group by에 필드를 두 개 넣으면 **두 값의 조합**마다 따로 셉니다. 8장 8절의 `multi_terms` 집계와 같은 계산입니다. 「198.51.100.23이 admin으로 59번」과 「198.51.100.23이 guest로 3번」은 다른 묶음이므로, 기준 10을 넘은 앞의 묶음만 경보가 됩니다.

Threshold 경보 하나는 이벤트 하나가 아니라 **묶음 하나**입니다. 그래서 경보에는 묶은 값과 센 수가 따로 들어갑니다.

| 경보의 필드 | 값의 예 | 뜻 |
| --- | --- | --- |
| `kibana.alert.threshold_result.terms` | `source.ip` = 198.51.100.23, `user.name` = admin | 이 경보를 만든 묶음 |
| `kibana.alert.threshold_result.count` | 59 | 묶음 안 이벤트 수 |
| `source.ip`, `user.name` | 198.51.100.23, admin | 묶은 값을 경보 문서에도 복사 |

Group by 아래의 **Count** 항목은 「묶음 안에서 서로 다른 값이 몇 개인지」를 기준으로 삼을 때 씁니다. 예를 들어 Group by `source.ip`, Count `user.name` 5개 이상이면 「한 IP가 계정 다섯 개 이상에 로그인을 시도」(여러 계정에 비밀번호 대입)를 찾습니다.

> [!TIP]
> 같은 IP·계정이 같은 조건에 계속 걸려도 경보가 쏟아지지 않도록, Threshold 규칙은 **이미 경보를 만든 이벤트를 다음 실행에서 다시 세지 않습니다.** 실습에서도 규칙이 1분마다 실행되지만, 경보는 로그를 새로 넣을 때마다 하나씩만 생깁니다. 더 긴 시간 동안 같은 묶음의 경보를 하나로 합치려면 **Suppress alerts** 설정을 씁니다. 다만 이 설정은 Platinum 이상 기능이라 Basic에서는 쓸 수 없습니다(C6).

## C4. 실행 주기와 추가 조회 시간

**Schedule rule** 단계의 두 값은 「얼마나 자주」와 「얼마만큼 되돌아볼지」입니다.

| 항목 | 뜻 | 이번 실습 값 |
| --- | --- | --- |
| Runs every | 규칙을 실행하는 간격 | 1분 |
| Additional look-back time | 지난 실행 구간보다 **더 앞까지** 조회할 시간 | 5분 |

한 번 실행할 때 조회하는 구간은 **실행 주기 + 추가 조회 시간**입니다. 이번 규칙은 매분 「지금부터 6분 전까지」를 봅니다. 규칙 설명의 「6분 안에 10번」이 여기서 나옵니다.

```mermaid
block-beta
    columns 6
    A["6분 전"] B["5분 전"] C["4분 전"] D["3분 전"] E["2분 전"] F["1분 전 → 지금"]
    G["추가 조회 시간 5분"]:5 H["실행 주기 1분"]
    style G fill:#fde7d6,stroke:#b4531a
    style H fill:#d6e8fd,stroke:#2b6cb0
```

추가 조회 시간이 필요한 까닭은 8장 C12의 **수집 지연**입니다. 사건이 일어난 시각(`@timestamp`)과 Elasticsearch에 도착한 시각 사이에는 틈이 있습니다. 「최근 1분」만 보면, 1분 넘게 늦게 도착한 이벤트는 이미 지나간 구간에 속해 영영 검사되지 않습니다. 조회 구간을 넉넉히 잡으면 늦게 온 이벤트도 다음 실행에서 잡힙니다. 겹친 구간을 다시 봐도 C3의 TIP처럼 같은 이벤트로 경보를 또 만들지는 않습니다.

> [!NOTE]
> 실행 주기를 아주 짧게 하면 Elasticsearch가 할 일이 늘어납니다. 규칙 만들기 화면의 기본값은 5분마다 실행이고, 실습에서는 결과를 빨리 보려고 1분으로 줄였습니다.

## C5. 경보 — 규칙이 만드는 문서

경보도 Elasticsearch 문서입니다. 규칙이 조건에 맞는 결과를 찾으면 경보 전용 인덱스에 문서를 씁니다. 이 인덱스는 별칭(alias, 인덱스의 다른 이름) `.alerts-security.alerts-default`로 부르고, **Security → Alerts** 화면이 이 인덱스를 보여 줍니다.

| 경보의 필드 | 뜻 |
| --- | --- |
| `@timestamp` | 경보를 만든 시각(규칙 실행 시각) |
| `kibana.alert.rule.name` | 경보를 만든 규칙 이름 |
| `kibana.alert.severity`, `kibana.alert.risk_score` | 규칙에서 정한 심각도(high)와 위험 점수(73) |
| `kibana.alert.uuid` | 경보 ID. 액션에서 `{{alert.id}}`로 보내는 값 |
| `kibana.alert.reason` | 사람이 읽는 한 줄 설명 |
| `kibana.alert.workflow_status` | 처리 상태: `open`(새 경보) → `acknowledged`(확인함) → `closed`(닫음) |

경보에는 **처리 상태**가 있다는 점이 그냥 검색 결과와 다릅니다. 관리자는 경보를 열어 근거 이벤트를 조사하고, 담당자를 정하고, 처리가 끝나면 닫습니다. 8장 C1에서 말했듯 경보는 「조건에 맞았다」는 뜻일 뿐이므로, 오탐이라고 판단해 닫는 것도 정상적인 처리입니다.

## C6. 라이선스 — Basic과 Trial

Elastic Stack은 기능마다 필요한 **구독 등급**(라이선스)이 다릅니다. 직접 설치한 Elasticsearch는 처음에 무료 **Basic** 라이선스로 시작합니다([구독 등급별 기능](https://www.elastic.co/subscriptions)).

| 기능 | Basic | Trial(30일) |
| --- | --- | --- |
| 수집·검색·Discover·Lens·대시보드 | ✅ | ✅ |
| Security 탐지 규칙·Alerts 화면 | ✅ | ✅ |
| Server log·Index 커넥터 | ✅ | ✅ |
| **Webhook 커넥터** (유료 등급 Gold 이상 기능) | ❌ | ✅ |
| Elasticsearch 내장 RRF `retriever.rrf` (17장 C6) | ❌ | ✅ |

Basic에서는 커넥터를 고르는 화면의 **Webhook** 카드가 흐리게 막혀 있고, 마우스를 올리면 `This connector requires a Gold license.`가 나옵니다. 그래서 이번 장은 **Trial** 라이선스를 켭니다. Trial은 유료 기능을 모두 써 볼 수 있는 체험 라이선스입니다([Trial 시작 API](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/start-trial.html)).

- 기간은 **30일**입니다. 켠 시각부터 셉니다.
- **같은 메이저 버전(8.x)에서 한 번만** 켤 수 있습니다. 한 번 켠 뒤에는 `GET _license/trial_status`의 `eligible_to_start_trial`이 `false`가 됩니다.
- 기간이 끝나도 **저절로 Basic이 되지 않고** 만료된 Trial(`status`가 `expired`)로 남습니다. 이때는 규칙·커넥터가 모두 멈추고 인덱스 통계(`_stats`) 요청도 막히므로 **Revert to Basic**으로 Basic으로 바꿉니다(실습 12절). 데이터·규칙·경보는 그대로 남지만 Webhook 커넥터는 다시 쓸 수 없습니다.
- 더 써야 하면 Elastic에 [Trial 연장](https://www.elastic.co/trialextension)을 신청하거나 유료 라이선스를 등록합니다.

> [!IMPORTANT]
> 30일은 **처음 켠 날부터** 흐릅니다. 9장과 10장을 이어서 하는 날에 켜고, 다 끝난 뒤 복습할 때는 Trial이 끝났을 수 있다는 점을 기억하세요. 그때 할 수 있는 방법은 실습 12절에 정리했습니다.

## C7. Kibana 암호화 키 — 저장된 비밀을 지키는 열쇠

규칙과 커넥터에는 비밀이 들어갈 수 있습니다. 커넥터의 비밀번호·API 키, 규칙이 실행할 때 쓰는 접속 열쇠 같은 것입니다. Kibana는 이런 값을 **암호화해서** 저장하고, 그 암호화에 쓰는 키가 `kibana.yml`의 `xpack.encryptedSavedObjects.encryptionKey`입니다([저장된 객체의 암호화](https://www.elastic.co/guide/en/kibana/8.19/xpack-security-secure-saved-objects.html)).

이 키가 없으면 Kibana는 비밀을 암호화할 수 없으므로 **규칙·커넥터 기능을 막습니다.** 켜질 때 실행 기록에 `Saved objects encryption key is not set.` 경고를 남기고, 규칙·커넥터 API 요청을 `missing encryption key` 오류로 거절합니다. 또 키가 바뀌면 전에 암호화한 내용을 풀 수 없습니다. 그래서 규칙·커넥터 기능은 `kibana.yml`에 **고정된 키**가 있어야 제대로 동작합니다([탐지 기능 준비 조건](https://www.elastic.co/guide/en/security/8.19/detections-permissions-section.html)).

| 설정 | 무엇을 암호화하나 |
| --- | --- |
| `xpack.encryptedSavedObjects.encryptionKey` | 규칙·커넥터에 저장된 비밀(이번 장에 꼭 필요) |
| `xpack.security.encryptionKey` | 로그인 세션 정보 |
| `xpack.reporting.encryptionKey` | 보고서(PDF·CSV 내보내기) 작업 정보 |

키는 Kibana 폴더의 `kibana-encryption-keys generate` 명령으로 만듭니다([키 만들기 명령](https://www.elastic.co/guide/en/kibana/8.19/kibana-encryption-keys.html)). 이 명령은 키를 **화면에 보여 주기만** 하므로, 사람이 `kibana.yml`에 붙여 넣고 Kibana를 다시 켜야 적용됩니다.

> [!WARNING]
> 암호화 키는 비밀번호와 같습니다. 교재 저장소·Git·채팅에 올리지 않고, 키가 보이는 화면을 캡처해 올리지도 않습니다. 또 한번 정한 키를 바꾸거나 잃어버리면 그 키로 암호화한 커넥터 비밀번호를 읽을 수 없게 되므로, `kibana.yml`을 백업할 때 함께 보관합니다.

## C8. 커넥터와 액션 — 어디로, 무엇을, 언제

경보를 밖으로 알리는 설정은 둘로 나뉩니다.

| | 커넥터 (Connector) | 액션 (Action) |
| --- | --- | --- |
| 정하는 것 | **어디로** 보낼지: 주소, 방식, 인증, 헤더 | **무엇을 언제** 보낼지: 본문(Body), 빈도 |
| 어디서 만드나 | Stack Management → Connectors | 규칙의 Rule actions 단계(Actions 탭) |
| 몇 개 | 목적지마다 하나 | 규칙마다 여러 개 붙일 수 있음 |
| 이번 실습 | `siem-local-webhook` (POST `http://127.0.0.1:8081/webhook/siem`) | 경보마다 JSON 본문 보내기 |

커넥터 하나를 여러 규칙이 함께 씁니다. 받는 주소가 바뀌면 커넥터만 고치면 되고, 규칙마다 보내는 내용은 각 규칙의 액션에서 따로 정합니다. 비밀번호 같은 비밀은 커넥터에 저장되고 C7의 키로 암호화됩니다.

커넥터 화면의 **Test** 탭은 규칙 없이 커넥터만 시험합니다. 사람이 쓴 Body를 그 자리에서 보내 보므로, 「Kibana → 수신 앱」 연결만 따로 확인할 수 있습니다([Webhook 커넥터](https://www.elastic.co/guide/en/kibana/8.19/webhook-action-type.html)).

## C9. Webhook — HTTP 요청으로 알려 주기

**Webhook**은 어떤 일이 생겼을 때 미리 정해 둔 주소로 **HTTP 요청을 보내** 알려 주는 방식입니다. 받는 쪽이 계속 「새 경보 있나요?」 하고 물어볼 필요 없이, 일이 생기면 보내는 쪽이 바로 연락합니다.

| 요청의 부분 | 이번 실습 값 |
| --- | --- |
| 방식(Method) | `POST` — 데이터를 보낼 때 쓰는 방식 |
| 주소(URL) | `http://127.0.0.1:8081/webhook/siem` |
| 헤더 | `Content-Type: application/json` — 본문이 JSON이라고 알림 |
| 본문(Body) | 경보 정보를 담은 JSON(C10) |

Kibana는 받는 쪽의 **응답 코드**로 성공과 실패를 판단합니다.

| 받는 쪽의 반응 | Kibana가 보는 결과 |
| --- | --- |
| `200` 같은 2xx 응답 | 성공 (Test 화면: `Test was successful`) |
| `422` 같은 4xx 응답 | 실패: `error calling webhook, invalid response`. 보낸 내용이 틀렸다는 뜻 |
| `503` 같은 5xx 응답 | 실패: `error calling webhook, retry later`. 받는 쪽이 잠시 탈이 났다는 뜻 |
| 앱이 꺼져 있어 접속 자체가 안 됨 | 실패: `error calling webhook, request failed: [ECONNREFUSED] …` |

규칙의 액션 전송이 실패하면 Kibana는 실패의 종류와 관계없이 **시간 간격을 두고 다시 보냅니다.** 기본으로 처음 보낸 것까지 모두 세 번 보내며, 두 번째는 약 30초 뒤, 세 번째는 그 뒤 5분 안에 보냅니다. 그래서 수신 앱이 잠깐 꺼졌던 정도라면 경보가 늦게라도 도착합니다. 하지만 4xx처럼 내용이 틀린 경우는 같은 Body를 다시 보내도 또 거절되므로 Body나 수신 앱을 고쳐야 합니다. 커넥터 **Test** 탭은 다시 보내지 않고 한 번만 보냅니다.

`127.0.0.1`은 **자기 자신의 컴퓨터**를 가리키는 주소입니다. 이 주소로 보내는 것은 Kibana와 수신 앱이 같은 컴퓨터에 있기 때문입니다. Kibana가 다른 서버나 Docker 안에 있다면 그쪽에서 수신 앱에 닿을 수 있는 주소를 써야 합니다. 수신 앱도 `127.0.0.1`에서만 요청을 받으므로 다른 컴퓨터는 이 앱에 접속할 수 없습니다. 이렇게 같은 컴퓨터 안에서만 오가므로 인증을 **None**으로 두었지만, 실제 운영에서는 인증(Basic authentication, 비밀 헤더 등)과 HTTPS를 씁니다.

## C10. Mustache 변수와 알림 빈도

액션의 Body는 글자 그대로 보내지 않습니다. `{{ }}`로 감싼 부분을 Kibana가 **보내는 순간의 실제 값으로 바꿔** 넣습니다. 이 틀 문법을 **Mustache**라고 합니다([Mustache 문법](https://mustache.github.io/mustache.5.html), [규칙 액션 변수](https://www.elastic.co/guide/en/security/8.19/rules-ui-create.html#rule-action-variables)).

| Body에 쓴 것 | 실제로 보내진 값 |
| --- | --- |
| `{{alert.id}}` | `8ce0c932…cdbf1` (경보의 `kibana.alert.uuid`) |
| `{{context.rule.id}}` | `8e61f17e-bfcd-…` (규칙 ID) |
| `{{context.rule.name}}` | `반복 로그인 실패 탐지` |
| `{{context.rule.severity}}` | `high` |
| `{{date}}` | `2026-12-11T05:15:46.659Z` (액션을 보내기로 정한 시각, UTC) |
| `{{#context.alerts}}{{source.ip}}{{/context.alerts}}` | `198.51.100.23` |
| `{{#context.alerts}}{{user.name}}{{/context.alerts}}` | `admin` |

`{{#context.alerts}} … {{/context.alerts}}`는 **반복 구간**입니다. `context.alerts`는 경보 문서의 목록이고, 구간 안의 `{{source.ip}}`는 목록에 든 경보마다 그 경보의 `source.ip`로 바뀝니다.

**Action frequency**(알림 빈도)는 액션을 언제, 몇 번 보낼지 정합니다.

| 빈도 | 보내는 방식 | `{{alert.id}}` | `context.alerts` |
| --- | --- | --- | --- |
| **For each alert** | 경보 하나마다 한 번 | 그 경보의 ID | 그 경보 하나 |
| Summary of alerts | 규칙 실행 한 번에 한 번 묶어서 | **규칙 ID** (경보 ID가 아님) | 이번 실행의 경보 여러 개 |

이번 실습은 경보마다 ID와 IP·계정이 하나씩 들어가야 하므로 **For each alert**를 씁니다. Summary of alerts로 두면 `alert_id`에 경보 ID 대신 규칙 ID가 들어가 `rule_id`와 같은 값이 되고, 여러 경보의 IP가 한 줄에 이어 붙습니다.

## C11. 경보의 약속(계약)과 검증

보내는 쪽(Kibana)과 받는 쪽(수신 앱)은 **JSON의 모양을 미리 약속**해야 합니다. 어떤 필드가 반드시 있고, 각 값이 어떤 형식인지 정한 것을 **계약**(contract)이라고 부릅니다. 이번 장의 계약은 다음과 같습니다.

| 필드 | 필수 | 규칙 | Body의 변수 |
| --- | --- | --- | --- |
| `alert_id` | ✅ | 빈 문자열 안 됨 | `{{alert.id}}` |
| `rule_id` | ✅ | 빈 문자열 안 됨 | `{{context.rule.id}}` |
| `rule_name` | ✅ | 빈 문자열 안 됨 | `{{context.rule.name}}` |
| `severity` | ✅ | `low`, `medium`, `high`, `critical` 중 하나 | `{{context.rule.severity}}` |
| `action_time` | ✅ | 빈 문자열 안 됨 | `{{date}}` |
| `source_ip`, `user_name` | | 없어도 됨 | `{{#context.alerts}}` … `{{/context.alerts}}` |

수신 앱은 이 계약을 **Pydantic 모델**로 적어 둡니다. Pydantic은 Python 클래스로 데이터의 모양을 선언하면, 들어온 데이터가 그 모양에 맞는지 자동으로 검사하는 라이브러리입니다([Pydantic 모델](https://docs.pydantic.dev/latest/concepts/models/)). **FastAPI**는 요청 본문을 받으면 이 모델로 먼저 검사하고, 맞지 않으면 함수를 실행하지도 않고 `422 Unprocessable Entity`(처리할 수 없는 내용)로 돌려보냅니다([FastAPI 요청 본문](https://fastapi.tiangolo.com/tutorial/body/)).

```text
Kibana ──POST JSON──▶ FastAPI ──▶ Pydantic 검사
                      ├──맞음──▶ 함수 실행 → 200 {"received": true, …}
                      └──틀림──▶ 422 {"detail": [어디가 왜 틀렸는지]}
```

검사를 입구에서 하면 좋은 점이 셋입니다.

- 잘못된 경보로 엉뚱한 조치를 하지 않습니다. 10장에서는 이 앱이 계정을 막으므로 특히 중요합니다.
- 422 응답의 `detail`이 어느 필드가 왜 틀렸는지 알려 주므로 원인을 빨리 찾습니다.
- Kibana도 422를 실패로 기록하므로(C9), 보내는 쪽에서도 문제를 알 수 있습니다.

약속에 없는 필드는 버리지 않고 받도록(`extra="allow"`) 했습니다. 보내는 쪽이 필드를 더 보내도 받는 쪽이 깨지지 않게 하기 위해서입니다. 반대로 필수 필드를 바꾸려면 **보내는 쪽 Body와 받는 쪽 모델을 함께** 고쳐야 합니다.

## C12. 실패 지점 나누기 — 어느 연결에서 끊겼나

경보가 앱에 오지 않을 때, 처음부터 다시 만들기보다 **어느 연결에서 끊겼는지**를 먼저 찾습니다. 8장 C11처럼 연결마다 확인할 곳이 정해져 있습니다.

```mermaid
block-beta
    columns 9
    A["로그 파일"] space B["Elasticsearch<br/>filebeat-*"] space C["탐지 규칙<br/>실행"] space D["경보 문서<br/>Alerts"] space E["Webhook 액션"]
    space:9
    space:8 F["수신 앱"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
```

> [!TIP]
> 끊긴 곳을 찾을 때는 **가운데부터** 봅니다. Alerts에 경보가 있으면 앞쪽(수집·규칙)은 정상이므로 뒤쪽(액션·수신)만 보면 됩니다. 커넥터 Test가 성공하면 「Kibana → 수신 앱」 연결도 정상이므로, 남은 것은 규칙의 액션 설정입니다.

| 끊긴 곳 | 흔적을 볼 곳 | 흔한 원인 |
| --- | --- | --- |
| 로그 → Elasticsearch | `GET filebeat-*/_count`, Filebeat 터미널 | Filebeat가 꺼짐 |
| 규칙 실행 | 규칙 화면의 **Last response**, **Execution results** 탭 | 규칙이 꺼짐(Enable 끔), 인덱스 패턴 오타 |
| 경보가 안 생김 | Alerts 화면(시간 범위), Rule preview | 최근 6분 안에 조건에 맞는 로그가 없음, KQL·Group by 오타 |
| 액션이 안 나감 | 규칙의 Actions 탭 | 액션을 안 붙였거나 저장하지 않음 |
| 보냈지만 실패 | **Connectors → Logs** 탭(Failed), Kibana 터미널 | 수신 앱이 꺼짐(ECONNREFUSED), 계약 위반(422), Trial 끝남 |
| 받았지만 이상함 | 수신 앱 터미널의 JSON | 빈도가 Summary of alerts, Body 변수 오타 |

## 핵심 정리

- 탐지 규칙은 조건을 저장해 두고 정해진 주기로 실행하는 검색이며, 조건에 맞으면 처리 상태가 있는 경보 문서를 만듭니다(C1·C5).
- Threshold 규칙은 조건에 맞는 이벤트를 Group by 필드의 조합별로 세어 기준 이상이면 경보를 만들고, 이미 경보에 쓴 이벤트는 다시 세지 않습니다(C2·C3).
- 한 번 실행에 보는 구간은 실행 주기 + 추가 조회 시간이고, 추가 조회 시간은 수집 지연을 덮기 위한 것입니다(C4).
- Webhook 커넥터는 Gold 이상 기능이라 30일 Trial이 필요하고, Trial은 메이저 버전마다 한 번뿐이며 끝나면 Basic으로 되돌립니다. 규칙·커넥터의 비밀은 `kibana.yml`의 고정 암호화 키로 지킵니다(C6·C7).
- 커넥터는 어디로, 액션은 무엇을 언제 보낼지 정하고, Body의 Mustache 변수는 보내는 순간 실제 값으로 바뀝니다. 경보마다 ID를 보내려면 For each alert를 씁니다(C8~C10).
- 보내는 쪽과 받는 쪽은 JSON 계약을 맞추고, 받는 쪽은 Pydantic으로 입구에서 검사해 어긋나면 422로 거절합니다. 문제가 생기면 연결마다 흔적을 보고 끊긴 곳을 찾습니다(C11·C12).

## 확인 질문

1. 규칙을 「5분마다 실행, 추가 조회 시간 0분」으로 바꾸면 어떤 경보가 빠질 수 있나요?
2. Group by를 `source.ip` 하나만 두면 이번 실습의 경보는 어떻게 달라질까요? 반대로 `user.name` 하나만 두면 어떤 공격을 놓칠 수 있나요?
3. 커넥터 Test는 성공하는데 실제 경보는 수신 앱에 오지 않습니다. 어디를 확인해야 하나요?
4. 수신 앱 터미널에 「SIEM 경보 수신」이 찍히지 않았는데, Connectors → Logs에는 `invalid response: [422]` 실패가 있습니다. 무엇이 문제일 가능성이 큰가요?
5. Trial이 끝난 뒤 이 장을 복습합니다. 규칙과 Alerts는 확인할 수 있을까요? 수신 앱은 어떻게 시험할 수 있나요?

<details>
<summary>확인 질문 풀이</summary>

1. 한 번에 최근 5분만 봅니다. 수집 지연으로 늦게 도착한 이벤트는 이미 지나간 구간에 들어가 검사되지 않으므로, 실패가 10건을 넘었는데도 두 구간에 나뉘어 경보가 안 날 수 있습니다(C4).
2. `source.ip` 하나면 그 IP의 모든 계정 실패를 합쳐 셉니다. 이번 데이터에서는 경보가 생기지만 어느 계정을 노렸는지가 경보에서 빠집니다. `user.name` 하나면 계정별로 셉니다. 공격자가 여러 IP를 돌아가며 써도 잡을 수 있지만, 한 IP가 계정마다 9번씩 시도하는 공격(여러 계정에 비밀번호 대입)은 놓칩니다. 이런 공격은 Group by `source.ip`, Count `user.name`으로 찾습니다(C3).
3. Test 성공은 「Kibana → 수신 앱」 연결이 정상이라는 뜻입니다. Alerts에 새 경보가 생겼는지, 규칙의 Actions 탭에 Webhook 액션이 붙어 저장됐는지, 빈도가 For each alert인지 확인합니다(C12).
4. 수신 앱이 요청을 받긴 했지만 Pydantic 검사에서 거절했습니다(422는 함수 실행 전에 돌려보내므로 「SIEM 경보 수신」이 찍히지 않습니다). Body 끝의 `}` 중복, 필드 이름 오타, `severity` 값 등을 봅니다. 수신 앱 터미널의 `POST /webhook/siem … 422` 줄로도 확인할 수 있습니다(C11).
5. **Revert to Basic**으로 Basic으로 바꾸면 탐지 규칙과 Alerts는 그대로 확인할 수 있습니다. Webhook 커넥터는 쓸 수 없으므로, 수신 앱의 `/docs` 화면이나 명령줄에서 같은 JSON을 직접 보내 시험합니다. Kibana 안에서 경보를 밖으로 내보내는 연습은 Basic에서도 되는 Index·Server log 커넥터로 할 수 있습니다(C6).

</details>
