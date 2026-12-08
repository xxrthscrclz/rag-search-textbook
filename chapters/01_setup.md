---
chapter: 1
part: 1
pdf: 01_실습_환경_준비
title: 실습 환경 준비
subtitle: Python·Git·Elasticsearch·Kibana를 설치하고 서로 연결합니다
goals:
  - VS Code·Python·uv로 Python 파일을 실행하고 디버거로 한 줄씩 따라간다
  - Git으로 변경을 기록하고 GitHub 저장소에 올린다
  - Elasticsearch(한국어 분석기 Nori 포함)와 Kibana 8.19.21을 설치하고 서로 연결한다
  - Python 코드에서 Elasticsearch에 접속해 서버 정보를 읽는다
prereq: 없음 (첫 장)
lab: labs/01_setup
---

# 1장. 실습 환경 준비

이 교재의 실습은 모두 **내 컴퓨터 한 대** 안에서 진행합니다. 문서를 저장하고 검색하는 Elasticsearch, Elasticsearch를 화면으로 다루는 Kibana, 그리고 검색 코드를 작성할 Python이 함께 동작합니다. 이번 장에서는 이 도구들을 설치하고 서로 연결되는지 확인합니다.

```mermaid
flowchart LR
    BR["웹 브라우저"] -- "localhost:5601" --> KB["Kibana<br/>관리·조회 화면"]
    KB --> ES[("Elasticsearch<br/>문서 저장·검색")]
    VS["VS Code<br/>Python · uv"] -- "localhost:9200" --> ES
    GH["GitHub<br/>원격 저장소"] <-. "clone · push" .-> VS
```

| 도구 | 버전 | 이 교재에서 하는 일 |
| --- | --- | --- |
| **VS Code** | 최신 | 코드를 작성하고 실행·디버깅합니다. |
| **Python** | 3.12 | 검색·평가 코드를 실행합니다. |
| **uv** | 최신 | 실습에 필요한 패키지를 설치하고 Python 파일을 실행합니다. |
| **Git · GitHub** | 최신 | 교재 실습 코드를 내려받고, 내 작업을 기록·보관합니다. |
| **Elasticsearch** | 8.19.21 | 문서를 색인하고 키워드·벡터 검색을 수행합니다. |
| **Kibana** | 8.19.21 | 브라우저에서 Elasticsearch에 요청을 보내고 결과를 확인합니다. |

> [!NOTE]
> 명령어는 **Windows 명령 프롬프트(cmd)**와 **macOS 터미널** 두 가지로 함께 적었습니다. 코드 상자 오른쪽 위의 `Windows`, `macOS` 표시를 보고 자신의 운영체제에 맞는 명령만 실행하세요. VS Code 터미널이 PowerShell로 열리면 터미널 오른쪽 위의 `∨`를 눌러 **Command Prompt**를 고릅니다.

## 1. VS Code 설치

[VS Code 다운로드 페이지](https://code.visualstudio.com/Download)에서 설치 파일을 내려받습니다.

- **Windows**: 일반적인 64비트 컴퓨터라면 **User Installer x64**를 고르고, 기본 설정 그대로 설치합니다.
- **macOS**: **Mac**용 파일을 내려받아 압축을 풀고, `Visual Studio Code` 앱을 **응용 프로그램** 폴더로 옮깁니다. VS Code를 연 뒤 `Cmd`+`Shift`+`P` → `Shell Command: Install 'code' command in PATH`를 실행하면 터미널에서 `code` 명령을 쓸 수 있습니다.

설치가 끝나면 터미널을 **새로 열고** 다음 명령으로 확인합니다.

```bat
code --version
```

버전 번호가 출력되면 설치가 끝난 것입니다.

> [!TIP]
> `code`, `python`, `uv`, `git`처럼 방금 설치한 명령을 찾지 못한다는 메시지가 나오면, 대부분 **터미널을 새로 열지 않아서**입니다. 열려 있던 터미널과 VS Code를 모두 닫고 다시 열어 보세요.

## 2. Python 3.12 설치

[Python 3.12.10 다운로드 페이지](https://www.python.org/downloads/release/python-31210/)를 열고 맨 아래 **Files** 목록에서 설치 파일을 고릅니다.

| 운영체제 | 고를 파일 |
| --- | --- |
| Windows | **Windows installer (64-bit)** (`embeddable package`, `ARM64`가 아닌 것) |
| macOS | **macOS 64-bit universal2 installer** |

Windows에서 설치 파일을 실행하면 다음 화면이 나타납니다.

![Python 3.12 Windows 설치 화면](images/01/python-windows-installer.png)

1. 화면 아래의 **Add python.exe to PATH**를 체크합니다.
2. **Install Now**를 눌러 설치합니다.
3. 설치가 끝나면 **Close**를 누르고, 열려 있던 터미널과 VS Code를 모두 닫습니다.

> [!WARNING]
> **Add python.exe to PATH**를 체크하지 않으면 터미널에서 `python` 명령을 찾지 못합니다. **Install Now**를 누르기 전에 꼭 체크하세요.

새 터미널에서 설치 결과를 확인합니다. macOS에서는 `python` 대신 `python3`, `pip` 대신 `pip3`를 씁니다.

```bat Windows
python --version
pip --version
```

```bash macOS
python3 --version
pip3 --version
```

```text
Python 3.12.10
pip 25.x from ... (python 3.12)
```

### VS Code에 Python 확장 설치

VS Code 왼쪽의 **Extensions**(`Ctrl`+`Shift`+`X`, macOS는 `Cmd`+`Shift`+`X`)에서 다음 세 확장을 검색해 설치합니다. 세 확장 모두 게시자가 **Microsoft**인지 확인합니다.

- **Python**
- **Python Debugger**
- **Pylance**

## 3. uv 설치

`uv`는 Python 패키지 설치와 실행 환경 관리를 한 번에 해 주는 도구입니다. 가상환경을 직접 만들거나 켜지 않아도, `uv run`으로 실행하면 필요한 패키지가 준비된 환경에서 코드가 돌아갑니다.

```bat Windows
pip install uv
```

```bash macOS
curl -LsSf https://astral.sh/uv/install.sh | sh
```

터미널을 새로 열고 확인합니다.

```bat
uv --version
```

```text
uv 0.x.x
```

이 교재에서 자주 쓰는 `uv` 명령은 세 가지입니다. 지금 실행할 필요는 없습니다.

| 명령 | 하는 일 |
| --- | --- |
| `uv sync` | 저장소의 `pyproject.toml`에 적힌 패키지를 설치해 실행 환경을 맞춥니다. |
| `uv run 파일.py` | 그 환경에서 Python 파일을 실행합니다. |
| `uv add 패키지` | 새 패키지를 프로젝트에 추가합니다. |

## 4. Git 설치와 사용자 설정

**Git**은 내 컴퓨터에서 파일의 변경 이력을 기록하는 프로그램이고, **GitHub**은 Git 저장소를 인터넷에 보관하고 공유하는 서비스입니다.

```text
내 컴퓨터의 작업 폴더   ← Git이 변경 이력을 기록
          ↕  clone · pull · push
GitHub의 원격 저장소    ← 인터넷에 코드와 이력을 보관
```

- **Windows**: [Git for Windows](https://git-scm.com/install/windows)에서 **x64 Setup**을 내려받아 기본 설정 그대로 설치합니다.
- **macOS**: 터미널에서 `git --version`을 실행합니다. Git이 없으면 **명령어 라인 개발자 도구**를 설치하겠냐는 창이 뜨는데, **설치**를 누르면 Git이 함께 설치됩니다.

```bat
git --version
```

다음으로 커밋에 기록할 이름과 이메일을 설정합니다. 아래 값을 **자신의 GitHub 사용자 이름과 이메일**로 바꿔 실행합니다.

```bat
git config --global user.name "YOUR-GITHUB-USERNAME"
git config --global user.email "YOUR-EMAIL@example.com"
```

> [!TIP]
> 이메일을 공개하고 싶지 않다면 GitHub **Settings → Emails**에 있는 `…@users.noreply.github.com` 주소를 사용할 수 있습니다.

## 5. GitHub 저장소 만들고 첫 푸시

[GitHub 회원 가입](https://github.com/signup)을 마치고, 메일로 온 링크를 눌러 **이메일 인증까지** 완료합니다. 인증하지 않으면 저장소를 만들 수 없습니다.

### 연습 저장소 만들기

[새 저장소 만들기](https://github.com/new)에서 다음과 같이 설정하고 **Create repository**를 누릅니다.

| 항목 | 값 |
| --- | --- |
| Repository name | `es-rag-practice` |
| Visibility | **Private** |
| Add a README file | 체크 |
| Add .gitignore | `Python` |

![GitHub 저장소 이름 입력 화면](images/01/github-create-repository.png)

만든 저장소 화면에서 **Code → Local → HTTPS**를 고르고 주소를 복사합니다.

![GitHub 저장소의 HTTPS 주소](images/01/github-clone-https.png)

### 내려받기(clone)와 로그인

실습 폴더를 만들어 이동한 뒤, 복사한 주소로 저장소를 내려받습니다. 주소는 자신의 것으로 바꿉니다. 폴더가 이미 있다는 메시지가 나오면 무시하고 다음 줄을 실행합니다.

```bat Windows
mkdir C:\workspace
cd /d C:\workspace
git clone https://github.com/YOUR-GITHUB-USERNAME/es-rag-practice.git
```

```bash macOS
mkdir -p ~/workspace && cd ~/workspace
git clone https://github.com/YOUR-GITHUB-USERNAME/es-rag-practice.git
```

Private 저장소를 처음 내려받으면 로그인 창이 열립니다. **Sign in with your browser**를 고르고 브라우저에서 GitHub에 로그인한 뒤 접근을 승인합니다.

> [!WARNING]
> Git이 비밀번호를 물어도 **GitHub 계정 비밀번호는 쓸 수 없습니다.** HTTPS로 Git을 쓸 때는 브라우저 로그인(Git Credential Manager)이나, GitHub에서 발급한 Personal Access Token을 사용합니다. 이 교재는 브라우저 로그인을 권장합니다.

### 수정 → 커밋 → 푸시

```bat
cd es-rag-practice
code .
```

VS Code에서 `README.md`에 다음 한 줄을 추가하고 저장합니다.

```markdown
Elasticsearch로 RAG 검색을 실습하는 저장소입니다.
```

변경을 기록하고 GitHub에 올립니다.

```bat
git add .
git commit -m "Update README"
git push
```

| 명령 | 하는 일 |
| --- | --- |
| `git add` | 이번 기록에 넣을 변경을 고릅니다. |
| `git commit` | 고른 변경을 하나의 기록(커밋)으로 저장합니다. 아직 내 컴퓨터에만 있습니다. |
| `git push` | 커밋을 GitHub에 올립니다. |

GitHub 저장소 화면을 새로고침해 `README.md`가 바뀌었는지 확인합니다.

## 6. 교재 실습 저장소 내려받기

이 교재의 실습 코드와 데이터는 모두 교재 저장소에 들어 있습니다. 연습 저장소와 같은 폴더에 내려받고 실습 환경을 준비합니다.

```bat Windows
cd /d C:\workspace
git clone https://github.com/xxrthscrclz/rag-search-textbook.git
cd rag-search-textbook
uv sync
code .
```

```bash macOS
cd ~/workspace
git clone https://github.com/xxrthscrclz/rag-search-textbook.git
cd rag-search-textbook
uv sync
code .
```

`uv sync`는 저장소의 `pyproject.toml`을 읽어 Python 3.12 환경(`.venv` 폴더)을 만들고 필요한 패키지를 설치합니다. 마지막 `code .`은 교재 저장소를 VS Code로 엽니다. 이후 실습 명령은 모두 **`rag-search-textbook` 폴더 안에서**, 이 VS Code 창의 터미널로 실행합니다.

```text
rag-search-textbook/
├─ chapters/      교재 원고 (이 PDF의 원본)
├─ labs/          장별 실습 코드  ← 01_setup, 02_…
├─ pdf/           장별 PDF
├─ pyproject.toml 실습에 필요한 패키지 목록
└─ .env.example   Elasticsearch 접속 정보 양식
```

## 7. Python 파일 실행과 디버깅

[`labs/01_setup/hello.py`](../labs/01_setup/hello.py)를 VS Code에서 열어 봅니다.

```python
msg = "Python 개발 환경 준비 완료!"
print(msg)
```

VS Code에서 **Terminal → New Terminal**을 열고 실행합니다.

```bat
uv run labs/01_setup/hello.py
```

```text
Python 개발 환경 준비 완료!
```

### 중단점으로 멈춰서 보기

**중단점(Breakpoint)**은 프로그램을 원하는 줄에서 잠시 멈추는 표시입니다. 멈춘 상태에서 변수에 어떤 값이 들어 있는지 보고, 한 줄씩 실행할 수 있습니다. 검색 결과가 예상과 다를 때 원인을 찾는 가장 확실한 방법입니다.

1. `print(msg)` 줄 번호 왼쪽을 클릭해 빨간 점을 찍습니다. 그 줄에서 `F9`를 눌러도 됩니다.
2. `F5`를 누르고, 실행 방법을 물으면 **Python Debugger → Python File**을 고릅니다.
3. 멈춘 줄이 노란색으로 표시되면 왼쪽 **VARIABLES → Locals**에서 `msg` 값을 확인합니다.

![중단점 설정 (화면 속 코드는 예시)](images/01/vscode-breakpoint.png)

![디버그 모드에서 변수 확인 (화면 속 코드는 예시)](images/01/vscode-debug-mode.png)

| 기능 | 단축키 | 하는 일 |
| --- | --- | --- |
| Continue | `F5` | 다음 중단점까지 계속 실행 |
| Step Over | `F10` | 현재 줄을 실행하고 다음 줄로 |
| Step Into | `F11` | 현재 줄이 부르는 함수 안으로 |
| Step Out | `Shift`+`F11` | 현재 함수를 끝내고 부른 곳으로 |
| Stop | `Shift`+`F5` | 디버깅 종료 |

> [!TIP]
> 다음 장부터는 `elasticsearch` 패키지를 쓰는 코드를 디버깅합니다. VS Code가 그 패키지를 찾을 수 있도록 `Ctrl`+`Shift`+`P`(macOS는 `Cmd`+`Shift`+`P`) → **Python: Select Interpreter**에서 `.venv` 안의 Python을 골라 두세요.

## 8. Elasticsearch 설치와 첫 실행

### 내려받기와 압축 풀기

아래 페이지에서 자신의 운영체제에 맞는 파일을 내려받습니다. **Elasticsearch와 Kibana는 반드시 같은 버전**이어야 합니다.

- [Elasticsearch 8.19.21](https://www.elastic.co/downloads/past-releases/elasticsearch-8-19-21) · [Kibana 8.19.21](https://www.elastic.co/downloads/past-releases/kibana-8-19-21)

| 운영체제 | 고를 파일 | 압축을 풀 위치(예시) |
| --- | --- | --- |
| Windows | **Windows** | `C:\elk\elasticsearch-8.19.21`, `C:\elk\kibana-8.19.21` |
| macOS (M1 이후) | **macOS aarch64** | `~/elk/elasticsearch-8.19.21`, `~/elk/kibana-8.19.21` |
| macOS (Intel) | **macOS x86_64** | 위와 같음 |

> [!IMPORTANT]
> 표의 경로는 예시입니다. 다른 곳에 압축을 풀었다면 이후 명령의 경로를 자신의 실제 경로로 바꿉니다. Windows에서는 경로에 한글이나 공백이 없는 곳을 고르세요.

> [!WARNING]
> Windows 탐색기의 **압축 풀기**는 기본으로 ZIP 이름의 폴더를 하나 더 만들어 `C:\elk\elasticsearch-8.19.21-windows-x86_64\elasticsearch-8.19.21`처럼 풀립니다. 압축 풀 위치를 `C:\elk`로 고쳐서 풀거나, 풀린 뒤 안쪽 `elasticsearch-8.19.21` 폴더를 `C:\elk` 바로 아래로 옮기세요. `bin` 폴더가 `C:\elk\elasticsearch-8.19.21\bin`에 있으면 맞습니다.

> [!NOTE]
> macOS에서 실행할 때 「개발자를 확인할 수 없기 때문에 열 수 없습니다」라는 창이 뜨면, 브라우저로 받은 파일에 붙는 격리 표시를 지웁니다.
> `xattr -d -r com.apple.quarantine ~/elk`

### 한국어 분석기(Nori) 설치

이 교재는 한국어 문장을 단어 단위로 나눠 검색합니다. 이 일을 하는 **Nori** 분석기는 Elasticsearch에 기본으로 들어 있지 않아 플러그인으로 설치합니다. 플러그인은 서버를 켜기 전에 설치해야 다시 켤 필요가 없으므로 **첫 실행 전에** 설치합니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch-plugin.bat install analysis-nori
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch-plugin install analysis-nori
```

```text
-> Installed analysis-nori
-> Please restart Elasticsearch to activate any plugins installed
```

`WARNING: plugin has a policy file with no additional entitlements` 경고가 함께 나와도 괜찮습니다. 아직 서버를 켠 적이 없으므로 「restart」 안내는 무시하고 다음으로 넘어갑니다.

### 실행

터미널을 하나 열고 Elasticsearch를 실행합니다. 첫 실행은 보안 설정 때문에 1~2분 걸릴 수 있습니다.

> [!IMPORTANT]
> 실행하기 전에 디스크 여유 공간이 **10GB 이상**인지 확인하세요. Elasticsearch는 디스크 사용량이 95%를 넘으면 데이터를 읽기 전용으로 막습니다. 이 상태에서는 Kibana 로그인과 색인이 실패합니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch.bat
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch
```

> [!WARNING]
> Elasticsearch를 실행한 터미널을 닫으면 서버도 꺼집니다. 실습이 끝날 때까지 **이 터미널은 그대로 둡니다.**

### 처음 한 번만 나오는 보안 정보 보관

첫 실행이 끝나면 터미널에 다음과 같은 안내가 한 번만 출력됩니다.

```text
-> Elasticsearch security features have been automatically configured!
-> Authentication is enabled and cluster connections are encrypted.

-> Password for the elastic user (reset with `bin/elasticsearch-reset-password -u elastic`):
  <elastic 사용자 비밀번호>

-> HTTP CA certificate SHA-256 fingerprint:
  <인증서 지문>

-> Configure Kibana to use this cluster:
* Run Kibana and click the configuration link in the terminal when Kibana starts.
* Copy the following enrollment token and paste it into Kibana in your browser (valid for the next 30 minutes):
  <Kibana 등록 토큰>
```

macOS에서는 `->` 대신 ✅, ℹ️ 같은 기호로 표시되지만 내용은 같습니다. 그 아래에 다른 노드를 클러스터에 붙이는 안내(`Configure other nodes to join this cluster`)가 이어질 수 있는데, 이 교재는 노드 하나만 쓰므로 넘어갑니다.

이 중 **`elastic` 비밀번호**와 **Kibana 등록 토큰(enrollment token)**을 바로 복사해 메모장에 붙여 둡니다. 인증서 지문은 이 교재에서 쓰지 않지만 함께 보관해 두면 좋습니다.

> [!CAUTION]
> 비밀번호와 토큰은 사람마다 다르게 만들어지는 보안 정보입니다. 교재의 예시 값을 쓰지 말고, 공개 저장소나 메신저에 올리지 마세요.

비밀번호를 잊었거나 토큰의 유효 시간(30분)이 지났다면, Elasticsearch가 켜진 상태에서 **새 터미널**을 열고 Elasticsearch 폴더에서 다시 만들 수 있습니다. 비밀번호를 다시 만들 때 `Please confirm that you would like to continue [y/N]`이 나오면 `y`를 입력합니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch-reset-password.bat -u elastic
.\elasticsearch-create-enrollment-token.bat -s kibana
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch-reset-password -u elastic
./bin/elasticsearch-create-enrollment-token -s kibana
```

## 9. Kibana 실행과 연결

Elasticsearch 터미널은 그대로 두고, **터미널을 하나 더** 열어 Kibana를 실행합니다. 실습하는 동안에는 Elasticsearch용 터미널과 Kibana용 터미널이 하나씩, 모두 두 개 켜져 있어야 합니다.

```bat Windows
cd /d C:\elk\kibana-8.19.21\bin
.\kibana.bat
```

```bash macOS
cd ~/elk/kibana-8.19.21
./bin/kibana
```

### 등록 토큰 입력

Kibana가 준비되면 브라우저에서 `http://localhost:5601`을 엽니다. **Configure Elastic to get started** 화면에 앞에서 보관한 **등록 토큰** 전체를 붙여 넣고 진행합니다.

![Kibana 등록 토큰 입력 화면](images/01/kibana-enrollment-token.png)

> [!WARNING]
> 등록 토큰은 `elastic` 비밀번호가 아닙니다. 터미널에서 여러 줄로 보이더라도 **긴 문자열 전체**를 빠짐없이 복사합니다.

### 인증 코드 입력

토큰을 넣으면 Kibana 터미널에 6자리 인증 코드가 나옵니다. 브라우저의 입력 칸에 **자신의 터미널에 나온 코드**를 입력합니다.

```text
Your verification code is:  875 425
```

코드 여섯 자리를 모두 넣은 뒤 **Verify**를 누릅니다.

![Kibana 설정 진행 화면](images/01/kibana-verification-code.png)

설정이 진행되는 동안 브라우저를 닫거나 새로고침하지 않습니다. 끝나면 로그인 화면으로 바뀝니다.

## 10. 비밀번호 바꾸고 Kibana 로그인

처음 만들어진 비밀번호는 길고 외우기 어렵습니다. 실습용으로 기억하기 쉬운 비밀번호로 바꿉니다. **새 터미널**에서 Elasticsearch 폴더로 이동해 실행합니다. `-i`는 새 비밀번호를 직접 입력하겠다는 옵션입니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch-reset-password.bat -u elastic -i
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch-reset-password -u elastic -i
```

```text
This tool will reset the password of the [elastic] user.
You will be prompted to enter the password.
Please confirm that you would like to continue [y/N]y

Enter password for [elastic]: <새 비밀번호>
Re-enter password for [elastic]: <같은 비밀번호>
```

계속할지 묻는 질문에는 `y`를 입력합니다. 비밀번호를 입력하는 동안 화면에 아무것도 표시되지 않는 것이 정상입니다.

> [!IMPORTANT]
> 실습용이라도 다른 서비스에서 쓰는 비밀번호를 재사용하지 마세요. 실제 서비스를 운영할 때는 충분히 긴 비밀번호를 쓰고 안전하게 관리해야 합니다.

이제 Kibana 로그인 화면에서 **Username**에 `elastic`, **Password**에 방금 정한 비밀번호를 입력합니다.

![Kibana 로그인 화면](images/01/kibana-login.png)

처음 로그인하면 **Welcome to Elastic — Start by adding integrations** 화면이 먼저 나올 수 있습니다. 나오면 **Explore on my own**을 누릅니다. 다음과 같은 홈 화면이 나오면 Elasticsearch와 Kibana의 설치와 연결이 끝난 것입니다.

![Kibana 홈 화면](images/01/kibana-home.png)

### Kibana에서 Elasticsearch에 첫 요청 보내기

왼쪽 위 메뉴(`☰`)를 열고 맨 아래 **Management → Dev Tools**를 누릅니다.

1. 처음 열면 Console 안내 창이 뜰 수 있습니다. 뜨면 **Skip tour**를 누릅니다.
2. 왼쪽 입력 칸에는 예시 요청이 미리 들어 있습니다. 아래의 **Clear this input**을 눌러 비웁니다.
3. 다음 요청을 적고 `Ctrl`+`Enter`(macOS는 `Cmd`+`Enter`)를 누르거나, 줄 오른쪽의 ▶ 버튼을 누릅니다. 입력하는 동안 자동 완성 목록이 떠도 그대로 두고 실행하면 됩니다.

```http Kibana
GET /
```

오른쪽에 `200 - OK`와 함께 Elasticsearch 서버 정보가 나타납니다. `version.number`가 `8.19.21`인지 확인하세요.

이어서 Nori가 설치됐는지도 확인합니다. 입력 칸을 비우고 다음 요청을 실행하면 결과에 `analysis-nori`가 보여야 합니다.

```http Kibana
GET /_cat/plugins?v
``` Dev Tools는 다음 장부터 가장 자주 쓰는 화면입니다.

## 11. Python에서 Elasticsearch 접속하기

마지막으로 Python 코드에서 Elasticsearch에 접속합니다. 접속 정보는 코드에 직접 적지 않고 `.env` 파일에 따로 둡니다. 그래야 코드를 GitHub에 올려도 비밀번호가 함께 올라가지 않습니다.

### `.env` 만들기

교재 저장소 폴더에서 양식 파일을 복사합니다.

```bat Windows
copy .env.example .env
```

```bash macOS
cp .env.example .env
```

VS Code에서 `.env`를 열고 `ES_PASSWORD`에 10절에서 정한 비밀번호를 적습니다.

```text
ES_URL=https://localhost:9200
ES_USERNAME=elastic
ES_PASSWORD=여기에_비밀번호
```

> [!NOTE]
> `.env`는 저장소의 `.gitignore`에 들어 있어 `git add`를 해도 기록되지 않습니다. 양식 파일인 `.env.example`에는 비밀번호를 적지 않습니다.

### 접속 확인 코드

[`labs/01_setup/check_es.py`](../labs/01_setup/check_es.py)의 핵심 부분입니다.

```python
load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다

es = Elasticsearch(
    os.environ["ES_URL"],
    basic_auth=(os.environ["ES_USERNAME"], os.environ["ES_PASSWORD"]),
    verify_certs=False,   # 실습용 자체 서명 인증서라 검증을 끈다
    ssl_show_warn=False,  # 그에 따른 경고도 숨긴다
)

info = es.info()          # Kibana의 GET / 와 같은 요청
print("클러스터 이름:", info["cluster_name"])
print("서버 버전:", info["version"]["number"])
```

Kibana Dev Tools의 `GET /`와 Python의 `es.info()`는 **같은 요청**입니다. 이 교재에서는 Kibana에서 요청을 먼저 시험하고, 같은 요청을 Python 코드로 옮기는 순서를 반복합니다.

```bat
uv run labs/01_setup/check_es.py
```

```text
Elasticsearch 연결 성공
  클러스터 이름: elasticsearch
  서버 버전: 8.19.21
```

> [!NOTE]
> `verify_certs=False`는 HTTPS 인증서 검증을 끄는 설정입니다. 내 컴퓨터에서 실습할 때만 쓰고, 실제 서비스에서는 인증서를 검증해야 합니다.

## 정리

- 실습 환경은 **VS Code·Python(uv)**, **Elasticsearch**, **Kibana** 세 덩어리이고, 모두 내 컴퓨터에서 실행됩니다.
- Elasticsearch는 `https://localhost:9200`, Kibana는 `http://localhost:5601`에서 동작합니다. 두 터미널은 실습 내내 켜 둡니다.
- 실습 명령은 교재 저장소 폴더에서 `uv run labs/…/파일.py` 형태로 실행합니다.
- 접속 정보는 `.env`에 두고, 코드와 GitHub에는 비밀번호를 남기지 않습니다.
- 같은 요청을 **Kibana Dev Tools**에서 먼저 시험하고 **Python**으로 옮깁니다.

## 문제가 생겼을 때

| 증상 | 확인할 것 |
| --- | --- |
| `'uv'은(는) 내부 또는 외부 명령…이 아닙니다` / `command not found` | 터미널과 VS Code를 모두 닫았다가 다시 엽니다. Python 설치 때 **Add python.exe to PATH**를 체크했는지 확인합니다. |
| Kibana에서 토큰이 맞지 않다고 나온다 | 토큰 유효 시간(30분)이 지났을 수 있습니다. 8절의 명령으로 새 토큰을 만듭니다. |
| `git clone`에서 `repository not found` | 브라우저에 다른 GitHub 계정으로 로그인했을 수 있습니다. 저장소를 만든 계정으로 로그인합니다. |
| `check_es.py`에서 `연결 실패` | Elasticsearch 터미널이 켜져 있는지, `.env`의 주소가 `https://`로 시작하는지 확인합니다. |
| `check_es.py`에서 `인증 실패` | `.env`의 `ES_PASSWORD`가 10절에서 정한 비밀번호와 같은지 확인합니다. |
| 로그에 `flood stage disk watermark [95%] exceeded`, 또는 Kibana 로그인 실패 | 디스크가 거의 찼습니다. 파일을 지워 10GB 이상 비운 뒤 Elasticsearch를 다시 켭니다. 당장 비울 수 없다면 `config/elasticsearch.yml` 맨 끝에 `cluster.routing.allocation.disk.threshold_enabled: false`를 추가하고 다시 켭니다(실습용 임시 방법). |
| Kibana가 `Port 5601 is already in use`로 꺼진다 | Kibana가 이미 다른 터미널에서 실행 중입니다. 켜 둔 Kibana 터미널을 찾아 쓰거나, 그 터미널에서 `Ctrl`+`C`로 끈 뒤 다시 실행합니다. |
| `analysis-nori`가 목록에 없다 | Elasticsearch를 `Ctrl`+`C`로 끄고 8절의 Nori 설치 명령을 실행한 뒤 다시 켭니다. |
| `elasticsearch-reset-password`가 `Failed to determine the health of the cluster`로 실패하거나, Kibana가 토큰을 넣어도 연결하지 못한다 | VPN이 켜져 있으면 Elasticsearch가 VPN 주소로 접속하려다 실패할 수 있습니다. 아래 「VPN이 켜져 있을 때」를 따릅니다. |

> [!TIP]
> **VPN이 켜져 있을 때**
> 1. Elasticsearch 터미널에서 `Ctrl`+`C`로 서버를 끕니다.
> 2. Elasticsearch 폴더의 `config/elasticsearch.yml`을 열어 `http.host: 0.0.0.0` 줄을 찾아 `http.host: localhost`로 바꾸고 저장합니다.
> 3. Elasticsearch를 다시 켜고, 8절의 명령으로 **Kibana 등록 토큰을 새로** 만들어 9절부터 다시 진행합니다.
>
> 이렇게 하면 Elasticsearch가 내 컴퓨터 안에서만 접속을 받습니다. 학교나 카페 Wi-Fi에서 쉬운 비밀번호를 쓴다면 VPN이 없어도 이렇게 바꿔 두는 편이 안전합니다.

## 직접 해보기

1. `hello.py`를 고쳐 자신의 이름을 담은 변수 `name`을 만들고 `홍길동님, 환경 준비 완료!`처럼 출력해 보세요. 문자열 앞에 `f`를 붙이면 `f"{name}님, …"`처럼 변수를 끼워 넣을 수 있습니다. 디버거로 `name` 값이 어떻게 보이는지 확인합니다.
2. Kibana Dev Tools에서 `GET /_cluster/health`를 실행하고 `status` 값을 확인해 보세요.
3. `check_es.py` 끝에 코드를 더해, 2번에서 본 클러스터 상태(`status`)를 Python에서도 출력해 보세요. Python 클라이언트에서는 `es.cluster.health()`를 씁니다.

<details>
<summary>3번 풀이</summary>

```python
health = es.cluster.health()
print("클러스터 상태:", health["status"])
```

노드가 하나뿐인 실습 환경에서는 보통 `green`이나 `yellow`가 나옵니다. `yellow`는 복제본을 놓을 다른 노드가 없다는 뜻이라 실습에는 문제가 없습니다.

</details>

## 완료 확인

- [ ] `code --version`, `python --version`(macOS는 `python3`), `uv --version`, `git --version`이 모두 실행된다.
- [ ] `es-rag-practice` 저장소에 커밋을 푸시하고 GitHub 화면에서 확인했다.
- [ ] 교재 저장소를 내려받고 `uv sync`를 마쳤다.
- [ ] `hello.py`를 실행하고, 중단점에서 `msg` 값을 확인했다.
- [ ] Kibana에 `elastic` 계정으로 로그인하고 Dev Tools에서 `GET /`를 실행했다.
- [ ] `GET /_cat/plugins?v` 결과에 `analysis-nori`가 보인다.
- [ ] `check_es.py`가 `Elasticsearch 연결 성공`과 버전 `8.19.21`을 출력했다.
