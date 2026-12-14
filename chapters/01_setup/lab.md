# 1장 실습 · 실습 환경 준비

이 교재의 실습은 모두 **내 컴퓨터 한 대** 안에서 진행합니다. 문서를 저장하고 검색하는 Elasticsearch, Elasticsearch를 화면으로 다루는 Kibana, 그리고 검색 코드를 작성할 Python이 함께 동작합니다. 이번 장에서는 이 도구들을 설치하고 서로 연결되는지 확인합니다.

> 📘 개념 [C1. RAG와 검색 단계](concept.md#c1-rag와-검색-단계)

```mermaid
flowchart LR
    BR["웹 브라우저"] -- "localhost:5601" --> KB["Kibana<br/>관리·조회 화면"]
    KB --> ES[("Elasticsearch<br/>문서 저장·검색")]
    VS["VS Code<br/>Python · uv"] -- "localhost:9200" --> ES
    GH["GitHub<br/>원격 저장소"] <-. "clone · push" .-> VS
```

| 도구 | 버전 |
| --- | --- |
| **VS Code** · **uv** · **Git** | 최신 |
| **Python** | 3.12 |
| **Elasticsearch** · **Kibana** | 8.19.21 (둘은 반드시 같은 버전) |

> [!NOTE]
> 명령어는 **Windows 명령 프롬프트(cmd)**와 **macOS 터미널** 두 가지로 적었습니다. 코드 상자 오른쪽 위의 `Windows`, `macOS` 표시를 보고 자신의 운영체제에 맞는 명령만 실행하세요. 표시가 없는 명령은 두 운영체제에서 똑같습니다.
>
> Windows에서 「터미널을 연다」고 하면 시작 메뉴에서 `cmd`를 검색해 **명령 프롬프트**를 엽니다. 줄 앞이 `PS C:\…>`로 시작하면 PowerShell이라 일부 명령이 실행되지 않습니다. 이때는 「문제가 생겼을 때」의 첫 줄을 보세요. macOS에서는 `Cmd`+`Space`로 Spotlight를 열고 `터미널`을 검색해 엽니다. 「새 터미널」을 열라고 하면 Windows는 명령 프롬프트를 한 번 더 열고, macOS는 터미널 앱에서 `Cmd`+`N`을 누릅니다.
>
> 여러 줄을 한꺼번에 붙여 넣을 때, Windows에서는 「경고」나 「…줄의 텍스트를 터미널에 붙여넣으시겠습니까?」 확인 창이 뜰 수 있습니다. **붙여넣기**를 누르고, **한 줄로 붙여넣기**는 고르지 않습니다. macOS의 터미널 앱과 VS Code 터미널에서는 확인 창 없이 모든 줄이 입력되고 실행을 기다립니다. 어느 쪽이든 실행되지 않은 줄이 남아 있으면 `Enter`를 누릅니다. macOS 26.4 이후의 터미널 앱이 「멀웨어로 추정되어 붙여넣기가 차단됨」 경고를 띄우면 「문제가 생겼을 때」를 보세요.

## 1. VS Code 설치

> 📘 개념 [C2. 개발 도구의 역할 나누기](concept.md#c2-개발-도구의-역할-나누기)

[VS Code 다운로드 페이지](https://code.visualstudio.com/Download)에서 설치 파일을 내려받습니다.

- **Windows**: **User Installer**에서 일반 64비트 컴퓨터는 **x64**를, Windows ARM 컴퓨터는 **Arm64**를 골라 기본 설정 그대로 설치합니다. **설정 → 시스템 → 정보**에 「ARM 기반 프로세서」(영어 화면은 `ARM-based processor`)가 보이면 Windows ARM 컴퓨터입니다. Windows ARM 컴퓨터는 x64용 Python·Elasticsearch·Kibana를 에뮬레이션(다른 CPU용 프로그램을 변환해 실행하는 기능)으로 돌리므로 Windows 11이어야 합니다.
- **macOS**: macOS용 `.dmg` 파일을 내려받아 열고, `Visual Studio Code`를 **응용 프로그램**(Applications) 폴더로 끌어다 놓습니다. 응용 프로그램 폴더에서 VS Code를 처음 열 때 「인터넷에서 다운로드된 앱입니다. 열겠습니까?」라고 물으면 **열기**를 누릅니다. VS Code를 연 뒤 `Cmd`+`Shift`+`P`를 누르고 `shell command`를 입력해 **Shell Command: Install 'code' … in PATH** 명령을 실행하면 터미널에서 `code` 명령을 쓸 수 있습니다. 명령 이름의 끝은 VS Code 버전에 따라 `command in PATH`이거나 `and optionally 'copilot' commands in PATH`입니다. GitHub Copilot CLI도 설치할지 물으면(`Would you also like to install GitHub Copilot CLI?`) 이 교재에는 필요 없으므로 **No**를 고릅니다. 관리자 권한을 묻는 창이 뜨면 **OK**를 누르고 Mac 로그인 암호를 입력합니다.

설치가 끝나면 터미널을 **새로 열고** 다음 명령으로 확인합니다.

```bat
code --version
```

버전 번호가 출력되면 설치가 끝난 것입니다.

> [!TIP]
> `code`, `python`, `uv`, `git`처럼 방금 설치한 명령을 찾지 못한다는 메시지가 나오면, 대부분 **터미널을 새로 열지 않아서**입니다. 열려 있던 터미널과 VS Code를 모두 닫고 다시 열어 보세요.

## 2. Python 3.12 설치

> 📘 개념 [C3. 터미널과 PATH](concept.md#c3-터미널과-path)

[Python 3.12.10 다운로드 페이지](https://www.python.org/downloads/release/python-31210/)를 열고 맨 아래 **Files** 목록에서 설치 파일을 고릅니다.

| 운영체제 | 고를 파일 |
| --- | --- |
| Windows | **Windows installer (64-bit)**. 이름에 `embeddable package`나 `ARM64`가 붙은 파일이 아닙니다. Windows ARM 컴퓨터도 이 파일을 고릅니다. |
| macOS | **macOS 64-bit universal2 installer** |

Windows에서 설치 파일을 실행하면 다음 화면이 나타납니다.

![Python 3.12 Windows 설치 화면](images/python-windows-installer.png)

1. 화면 아래의 **Add python.exe to PATH**를 체크합니다.
2. **Install Now**를 눌러 설치합니다.
3. 설치가 끝나면 **Close**를 누르고, 열려 있던 터미널과 VS Code를 모두 닫습니다.

> [!WARNING]
> **Add python.exe to PATH**를 체크하지 않으면 터미널에서 `python` 명령을 찾지 못합니다. **Install Now**를 누르기 전에 꼭 체크하세요.

macOS에서는 내려받은 `.pkg` 파일을 열어 안내대로 **계속**을 누르고, 사용권 계약에서 **동의**, 마지막에 **설치**를 누른 뒤 Mac 로그인 암호를 입력합니다. 설치가 끝나면 Finder에 `Python 3.12` 폴더가 열립니다. 그 안의 `Install Certificates.command`를 두 번 눌러 실행합니다. 이 단계는 Python이 HTTPS 사이트의 인증서를 확인할 때 쓸 목록을 설치하며, 설치 프로그램의 마지막 화면에서도 권합니다. 터미널 창에 `-- update complete`가 나오면 그 창을 닫고, 설치 프로그램은 **닫기**를 눌러 닫습니다.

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

macOS에서 `python3 --version`을 실행했는데 명령어 라인 개발자 도구 설치 창이 뜨거나 3.12가 아닌 버전이 나오면, python.org 설치가 끝났는지 확인하고 새 터미널에서 다시 실행합니다. 다른 버전이 나와도 `uv sync`는 저장소의 `.python-version`(3.12)을 따르므로 실습은 진행됩니다.

### VS Code에 Python 확장 설치

VS Code 왼쪽의 **Extensions**(`Ctrl`+`Shift`+`X`, macOS는 `Cmd`+`Shift`+`X`)에서 다음 세 확장을 검색해 설치합니다. 세 확장 모두 게시자가 **Microsoft**인지 확인합니다.

- **Python**
- **Python Debugger**
- **Pylance**

## 3. uv 설치

> 📘 개념 [C4. 패키지와 가상환경 — uv](concept.md#c4-패키지와-가상환경--uv)

`uv`는 Python 패키지 설치와 실행 환경 관리를 한 번에 해 주는 도구입니다.

```bat Windows
pip install uv
```

```bash macOS
curl -LsSf https://astral.sh/uv/install.sh | sh
```

macOS 명령은 인터넷에서 받은 설치 스크립트를 바로 실행합니다. 주소가 정확히 `astral.sh`인지 확인하고, 출처를 모르는 `| sh` 명령은 실행하지 마세요. 설치 끝에 `either restart your shell or run:` 안내와 `source …` 명령이 나오면, 그 명령 대신 터미널을 새로 열면 됩니다.

터미널을 새로 열고 확인합니다.

```bat
uv --version
```

```text
uv 0.x.x
```

`uv`의 기본 명령은 다음 세 가지입니다. 이 교재의 실습은 `uv sync`와 `uv run`을 쓰고, `uv add`는 자기 프로젝트에 패키지를 더할 때 씁니다. 지금 실행할 필요는 없습니다.

| 명령 | 하는 일 |
| --- | --- |
| `uv sync` | 저장소의 `pyproject.toml`에 적힌 패키지를 설치해 실행 환경을 맞춥니다. |
| `uv run 파일.py` | 그 환경에서 Python 파일을 실행합니다. |
| `uv add 패키지` | 새 패키지를 프로젝트에 추가합니다. |

## 4. Git 설치와 사용자 설정

> 📘 개념 [C5. Git — 변경을 기록하는 방법](concept.md#c5-git--변경을-기록하는-방법)

- **Windows**: [Git for Windows](https://git-scm.com/install/windows)에서 **x64 Setup**(Windows ARM 컴퓨터는 **ARM64 Setup**)을 내려받아 기본 설정 그대로 설치합니다. GitHub 로그인을 맡는 **Git Credential Manager**도 함께 설치됩니다.
- **macOS**: 터미널에서 `git --version`을 실행합니다. Git이 없으면 **명령어 라인 개발자 도구**를 설치할지 묻는 창이 뜹니다. **설치** → 사용권 계약 **동의**를 누르면 몇 분간 내려받습니다. 「소프트웨어가 설치되었습니다」가 나오면 **완료**를 누르고 터미널에서 `git --version`을 다시 실행합니다. 창을 닫아 버렸다면 터미널에서 `xcode-select --install`을 실행해 같은 창을 다시 띄웁니다.

```bat
git --version
```

다음으로 커밋에 기록할 이름과 이메일을 설정합니다. 따옴표 안의 값을 **자신의 GitHub 사용자 이름과 이메일**로 바꿔 실행합니다.

```bat
git config --global user.name "YOUR-GITHUB-USERNAME"
git config --global user.email "YOUR-EMAIL@example.com"
```

> [!TIP]
> 커밋에 기록되는 이메일은 저장소를 보는 누구에게나 보입니다. 공개하고 싶지 않다면 GitHub **Settings → Emails**에 있는 `…@users.noreply.github.com` 주소를 쓸 수 있습니다.

## 5. GitHub 저장소 만들고 첫 푸시

> 📘 개념 [C6. GitHub 원격 저장소와 인증](concept.md#c6-github-원격-저장소와-인증)

[GitHub 회원 가입](https://github.com/signup)을 마치고, 메일로 온 링크를 눌러 **이메일 인증까지** 완료합니다. 인증하지 않으면 저장소를 만들 수 없습니다.

### 연습 저장소 만들기

[새 저장소 만들기](https://github.com/new)에서 다음과 같이 설정하고 **Create repository**를 누릅니다.

| 항목 | 값 |
| --- | --- |
| Repository name | `es-rag-practice` |
| Choose visibility | **Private** |
| Add README | **On** |
| Add .gitignore | `Python` |

![GitHub 저장소 이름 입력 화면](images/github-create-repository.png)

만든 저장소 화면에서 **Code → Local → HTTPS**를 고르고 주소를 복사합니다.

![GitHub 저장소의 HTTPS 주소](images/github-clone-https.png "45%")

두 그림의 `YOUR-NAME` 자리에는 자신의 GitHub 사용자 이름이 보입니다.

### 내려받기(clone)와 로그인

Private 저장소는 내려받을 때부터 로그인이 필요합니다. Windows는 clone할 때 브라우저로 로그인하므로 토큰 만들기를 건너뜁니다. **macOS에서는 clone하기 전에**, 로그인할 때 비밀번호 대신 넣을 **개인 액세스 토큰**을 만들어 둡니다.

1. GitHub 오른쪽 위 프로필 사진 → **Settings** → 왼쪽 맨 아래 **Developer settings**를 누릅니다.
2. **Personal access tokens → Fine-grained tokens** → **Generate new token**을 누릅니다.
3. **Token name**에 `es-rag-practice`를 적고, **Expiration**은 **30 days**를 고릅니다.
4. **Repository access**에서 **Only select repositories**를 고르고 `es-rag-practice`만 선택합니다.
5. **Permissions**에서 **Contents**를 **Read and write**로 바꿉니다. 목록에 없으면 **Add permissions**에서 **Contents**를 추가합니다.
6. 맨 아래 **Generate token**을 누르고, `github_pat_`로 시작하는 토큰을 바로 복사합니다. 이 화면을 벗어나면 다시 볼 수 없습니다.

이 토큰은 연습 저장소 하나에만 30일 동안 쓸 수 있어 새어 나가도 피해가 작습니다. 비밀번호와 같으니 채팅에 붙이거나 화면을 찍어 남에게 보이지 않습니다.

실습 폴더를 만들어 이동한 뒤, 복사한 주소로 저장소를 내려받습니다. 주소의 `YOUR-GITHUB-USERNAME` 자리에는 자신의 GitHub 사용자 이름이 들어가므로, 복사한 주소를 그대로 붙여 넣으면 됩니다. Windows에서 폴더가 이미 있다는 메시지가 나오면 무시하고 다음 줄을 실행합니다.

```bat Windows
mkdir C:\workspace
cd /d C:\workspace
git clone https://github.com/YOUR-GITHUB-USERNAME/es-rag-practice.git
```

```bash macOS
mkdir -p ~/workspace && cd ~/workspace
git clone https://github.com/YOUR-GITHUB-USERNAME/es-rag-practice.git
```

처음 내려받을 때 로그인을 묻습니다.

- **Windows**: 로그인 창이 열리면 **Sign in with your browser**를 누릅니다. 브라우저에서 GitHub에 로그인하고, 접근을 승인하는 화면이 나오면 **Authorize**로 시작하는 초록 버튼을 누릅니다. 브라우저에 인증이 끝났다는 화면이 나오면 터미널로 돌아옵니다.
- **macOS**: `Username for 'https://github.com':`에 GitHub 사용자 이름을 입력합니다. 이어서 나오는 `Password for …`에는 앞에서 복사한 토큰을 붙여 넣고 `Enter`를 누릅니다. 붙여 넣어도 화면에 아무것도 나타나지 않는 것이 정상입니다.

> [!WARNING]
> Git이 비밀번호를 물어도 **GitHub 계정 비밀번호는 쓸 수 없습니다.** Windows는 브라우저 로그인, macOS는 개인 액세스 토큰으로 로그인합니다.

`Cloning into 'es-rag-practice'...`가 나온 뒤 오류 없이 끝나면 `es-rag-practice` 폴더가 생깁니다. 한 번 로그인하면 로그인 정보가 Windows는 자격 증명 관리자에, macOS는 키체인에 저장되어 다음부터는 묻지 않습니다. macOS에서 토큰을 메모장 등에 붙여 두었다면 이제 지웁니다. 토큰이 새어 나갔다면 토큰을 만든 화면에서 **Delete**로 폐기합니다.

### 수정 → 커밋 → 푸시

> 📘 개념 [C5. Git — 변경을 기록하는 방법](concept.md#c5-git--변경을-기록하는-방법)

```bat
cd es-rag-practice
code .
```

VS Code가 이 폴더의 작성자를 신뢰하는지 물으면 **Yes, I trust the authors**(한국어: **예, 작성자를 신뢰합니다**)를 누릅니다. 아니요를 고르면 제한 모드가 되어 디버깅이 꺼집니다.

VS Code 왼쪽 탐색기에서 `README.md`를 열고, 맨 아래에 다음 한 줄을 추가한 뒤 저장합니다(`Ctrl`+`S`, macOS는 `Cmd`+`S`).

```markdown
Elasticsearch로 RAG 검색을 실습하는 저장소입니다.
```

이제 VS Code 안의 터미널(**Terminal → New Terminal**)을 씁니다. Windows에서는 이 터미널이 처음에 PowerShell로 열리므로, 교재의 Windows 명령에 맞게 명령 프롬프트로 바꿔 둡니다. `Ctrl`+`Shift`+`P` → **Terminal: Select Default Profile**(한국어: **터미널: 기본 프로필 선택**) → **Command Prompt**를 고릅니다. 그다음 열려 있던 터미널을 휴지통 아이콘(**Kill Terminal**)으로 닫고 새로 엽니다. 이 설정은 다른 폴더를 연 VS Code 창에도 그대로 적용됩니다.

VS Code 터미널에서 변경을 기록하고 GitHub에 올립니다.

```bat
git add .
git commit -m "Update README"
git push
```

Windows에서 `LF will be replaced by CRLF` 경고가 나와도 정상입니다. 줄바꿈 표시 방식을 운영체제에 맞춘다는 안내입니다.

| 명령 | 하는 일 |
| --- | --- |
| `git add` | 이번 기록에 넣을 변경을 고릅니다. |
| `git commit` | 고른 변경을 하나의 기록(커밋)으로 저장합니다. 아직 내 컴퓨터에만 있습니다. |
| `git push` | 커밋을 GitHub에 올립니다. |

GitHub 저장소 화면을 새로고침해 `README.md`가 바뀌었는지 확인합니다.

## 6. 교재 저장소 내려받기

> 📘 개념 [C4. 패키지와 가상환경 — uv](concept.md#c4-패키지와-가상환경--uv)

이 교재의 실습 코드와 데이터 파일은 교재 저장소에 들어 있습니다. 연습 저장소와 같은 `workspace` 폴더에 내려받고 실습 환경을 준비합니다. 교재 저장소는 공개 저장소라 로그인 없이 내려받을 수 있습니다.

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

`uv sync`는 저장소의 `pyproject.toml`을 읽어 Python 3.12 환경(`.venv` 폴더)을 만들고 필요한 패키지를 설치합니다. `Installed … packages` 줄과 `+ elasticsearch==8.19.…` 같은 설치 목록이 나오면 성공입니다. 마지막 `code .`은 교재 저장소를 VS Code 새 창으로 엽니다. 작성자를 신뢰하는지 물으면 5절처럼 **Yes, I trust the authors**를 누릅니다. 이후 `uv run`·`git` 같은 실습 명령은 **`rag-search-textbook` 폴더 안에서**, 이 VS Code 창의 터미널로 실행합니다.

```text
rag-search-textbook/
├─ chapters/        교재 원고 (PDF의 원본)
│  └─ 01_setup/ …     장마다 concept.md(개념) · lab.md(실습)
├─ labs/            장별 실습 코드
│  └─ 01_setup/       hello.py · check_es.py
├─ data/            3부(11장~) 실습 데이터
├─ pdf/             장별 PDF (개념정리 · 실습 · 실습과_개념정리)
├─ pyproject.toml   실습에 필요한 패키지 목록
├─ uv.lock          설치할 패키지의 정확한 버전 (uv가 관리)
├─ .python-version  쓸 Python 버전
└─ .env.example     Elasticsearch 접속 정보 양식
```

다음은 `uv sync`가 읽는 패키지 목록 파일입니다. `dependencies`는 기본으로 설치되는 패키지(Elasticsearch 클라이언트, `.env` 읽기, 9·10장 웹 앱용 FastAPI·uvicorn·httpx)이고, 1장은 앞의 두 개만 씁니다. `[project.optional-dependencies]`는 필요한 장에서만 따로 설치하는 묶음입니다. 15장부터 쓰는 AI 모델 패키지(`models`)는 크기가 커서 1장에서는 설치하지 않고, 15장에서 18장용 `ui`와 함께 `uv sync --all-extras`로 설치합니다. Intel 맥과 macOS 13 이하의 맥에는 모델 패키지가 설치되지 않으므로 15장의 모델 실습은 출력 예시로 읽고, 16장부터 미리 계산한 벡터로 실습합니다. Windows ARM 컴퓨터도 모델 계산이 매우 느리거나 실패하면 같은 방법으로 진행합니다(15장 실습 1절 「모델을 돌릴 수 없는 컴퓨터」). 1장은 어느 컴퓨터든 똑같이 진행합니다.

```toml file=pyproject.toml
[project]
name = "rag-search-labs"
version = "0.1.0"
description = "Elasticsearch로 배우는 RAG 검색 — 실습 코드"
requires-python = ">=3.12"
dependencies = [
    "elasticsearch>=8.19,<8.20",
    "python-dotenv>=1.0",
    "fastapi>=0.115,<1",
    "uvicorn>=0.30,<1",
    "httpx>=0.27,<1",
]

[project.optional-dependencies]
# 15장부터: 임베딩·리랭커 모델을 내 컴퓨터에서 돌린다 (uv sync --all-extras 로 함께 설치)
models = [
    "sentence-transformers>=5.1,<6",
]
# 18장 검색 화면
ui = [
    "streamlit>=1.40,<2",
]
```

## 7. Python 파일 실행과 디버깅

> 📘 개념 [C7. 디버거와 중단점](concept.md#c7-디버거와-중단점)

VS Code 왼쪽 탐색기에서 [`labs/01_setup/hello.py`](../../labs/01_setup/hello.py)를 엽니다.

```python file=labs/01_setup/hello.py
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

1. `Ctrl`+`Shift`+`P`(macOS는 `Cmd`+`Shift`+`P`) → **Python: Select Interpreter**에서 `.venv` 안의 Python(`('.venv': venv)` 표시)을 고릅니다. 다음 장부터 `elasticsearch` 패키지를 쓰는 코드를 디버깅하려면 이 선택이 꼭 필요합니다.
2. `print(msg)` 줄 번호 왼쪽을 클릭해 빨간 점을 찍습니다. 그 줄에서 `F9`를 눌러도 됩니다. 노트북에서 `F5`·`F9`·`F10`이 화면 밝기나 소리를 바꾼다면 `Fn` 키를 함께 누릅니다.
3. `F5`를 누르고, 실행 방법을 물으면 **Python Debugger → Python File**을 고릅니다.
4. 멈춘 줄이 노란색으로 표시되면 왼쪽 **VARIABLES → Locals**에서 `msg` 값을 확인합니다.
5. `F10`(Step Over)을 눌러 `print` 줄을 실행하고, 아래 **DEBUG CONSOLE** 또는 터미널에 문장이 출력되는지 확인합니다. `print`가 마지막 줄이므로 프로그램이 끝나고 디버깅도 멈춥니다.

| 기능 | 단축키 | 하는 일 |
| --- | --- | --- |
| Continue | `F5` | 다음 중단점까지 계속 실행 |
| Step Over | `F10` | 현재 줄을 실행하고 다음 줄로 |
| Step Into | `F11` | 현재 줄이 부르는 함수 안으로 |
| Step Out | `Shift`+`F11` | 현재 함수를 끝내고 부른 곳으로 |
| Stop | `Shift`+`F5` | 디버깅 종료 |

![중단점 설정 (화면 속 코드는 예시)](images/vscode-breakpoint.png "55%")

![디버그 모드에서 변수 확인 (화면 속 코드는 예시)](images/vscode-debug-mode.png "80%")

macOS에서는 `Fn`+`F11`이 데스크탑을 표시하는 단축키라 Step Into가 되지 않을 수 있습니다. 이때는 디버깅 중 화면 위쪽에 나타나는 도구 모음에서 Step Into 버튼을 누릅니다.

## 8. Elasticsearch 설치와 첫 실행

> 📘 개념 [C8. Elasticsearch — 문서를 저장하고 찾는 서버](concept.md#c8-elasticsearch--문서를-저장하고-찾는-서버)

### 내려받기와 압축 풀기

**Elasticsearch와 Kibana는 반드시 같은 버전**(8.19.21)이어야 합니다. 둘 다 아래 표의 위치에 풉니다.

| 운영체제 | 내려받을 파일 | 압축을 풀 위치 |
| --- | --- | --- |
| Windows | **Windows**<br>(`…-windows-x86_64.zip`) | `C:\elk\elasticsearch-8.19.21`<br>`C:\elk\kibana-8.19.21` |
| macOS (Apple Silicon, M1 이후) | **macOS aarch64**<br>(`…-darwin-aarch64.tar.gz`) | `~/elk/elasticsearch-8.19.21`<br>`~/elk/kibana-8.19.21` |
| macOS (Intel) | **macOS x86_64**<br>(`…-darwin-x86_64.tar.gz`) | 위와 같음 |

> [!IMPORTANT]
> 다른 곳에 풀었다면 이후 명령의 경로를 자신의 실제 경로로 바꿉니다. Windows에서는 경로에 한글이나 공백이 없는 곳을 고르세요.

#### Windows

브라우저에서 [Elasticsearch 8.19.21](https://www.elastic.co/downloads/past-releases/elasticsearch-8-19-21)과 [Kibana 8.19.21](https://www.elastic.co/downloads/past-releases/kibana-8-19-21) 페이지를 열어 **Windows** 파일을 내려받은 뒤, 명령 프롬프트에서 풉니다. Windows 10 이후에는 `tar` 명령이 들어 있어 zip 파일도 풀 수 있습니다.

```bat Windows
mkdir C:\elk
tar -xf "%USERPROFILE%\Downloads\elasticsearch-8.19.21-windows-x86_64.zip" -C C:\elk
tar -xf "%USERPROFILE%\Downloads\kibana-8.19.21-windows-x86_64.zip" -C C:\elk
```

Kibana는 파일과 폴더가 11만 개가 넘어 푸는 데 10분 넘게 걸릴 수 있습니다. 그동안 화면에 아무것도 나오지 않는 것이 정상이니, 다음 입력 줄(`C:\…>`)이 다시 나타날 때까지 창을 닫지 마세요. 다 풀린 뒤 `C:\elk\elasticsearch-8.19.21\bin`, `C:\elk\kibana-8.19.21\bin` 폴더가 있으면 맞습니다.

`Failed to open`이 나오면 파일 이름이나 위치가 다른 것입니다. 같은 파일을 두 번 받으면 `… (1).zip`처럼 이름이 바뀝니다. 이때는 파일 탐색기에서 zip을 오른쪽 클릭 → **경로로 복사**(`Ctrl`+`Shift`+`C`)를 누릅니다(Windows 10은 `Shift`를 누른 채 오른쪽 클릭). 명령의 `"%USERPROFILE%\Downloads\….zip"` 부분을 지우고 그 자리에 붙여 넣습니다. 따옴표도 함께 복사됩니다.

> [!WARNING]
> 탐색기의 **압축 풀기**는 쓰지 마세요. 다운로드 폴더에 풀면 Kibana의 파일 경로가 Windows 경로 길이 제한(260자)을 넘어 일부 파일이 풀리지 않습니다. 또 ZIP 이름의 폴더가 하나 더 생겨 이후 명령의 경로와 달라집니다.

#### macOS

먼저 내 Mac의 종류를 확인합니다. `arm64`가 나오면 Apple Silicon, `x86_64`가 나오면 Intel 맥입니다.

```bash macOS
uname -m
```

macOS는 **브라우저 대신 터미널에서** 내려받습니다. Safari는 받은 압축 파일을 자동으로 풀어 버려 아래 `tar` 명령이 파일을 찾지 못하기 때문입니다. Apple Silicon 맥은 그대로, Intel 맥은 명령 네 곳의 `aarch64`를 `x86_64`로 바꿔 실행합니다.

```bash macOS
mkdir -p ~/elk && cd ~/elk
curl -LO https://artifacts.elastic.co/downloads/elasticsearch/elasticsearch-8.19.21-darwin-aarch64.tar.gz
curl -LO https://artifacts.elastic.co/downloads/kibana/kibana-8.19.21-darwin-aarch64.tar.gz
tar -xzf elasticsearch-8.19.21-darwin-aarch64.tar.gz
tar -xzf kibana-8.19.21-darwin-aarch64.tar.gz
xattr -d -r com.apple.quarantine ~/elk
```

내려받는 데 몇 분 걸리고, 진행률이 표시됩니다. 마지막 줄(`xattr …`)은 「인터넷에서 받은 파일」 표시를 지우는 명령으로, 아무것도 출력하지 않습니다. 터미널(`curl`)로 받은 파일에는 보통 이 표시가 붙지 않지만, 혹시 남아 있을 때를 대비해 실행합니다. `ls ~/elk`를 실행해 `elasticsearch-8.19.21`과 `kibana-8.19.21` 폴더가 보이면 맞습니다.

> [!NOTE]
> `xattr` 명령은 macOS의 보안 검사(Gatekeeper)를 건너뛰게 하므로, 공식 사이트에서 받은 이 `~/elk` 폴더에만 쓰고 다른 프로그램에는 쓰지 마세요. 브라우저로 이미 받아 풀었다면 이 명령만은 꼭 실행합니다. 이 표시가 남아 있으면 실행 중에 「'controller'을(를) 열지 않음」 같은 창이 떠 Elasticsearch가 멈출 수 있습니다. 창이 떴다면 **휴지통으로 이동**이 아니라 **완료**(또는 **취소**)를 누릅니다. 그다음 `Ctrl`+`C`로 끄고 `xattr` 명령을 실행한 뒤 다시 켭니다.

### 한국어 분석기(Nori) 설치

> 📘 개념 [C9. 분석기와 플러그인 — Nori](concept.md#c9-분석기와-플러그인--nori)

한국어 분석기 **Nori**는 플러그인으로 설치합니다. 플러그인은 서버가 켜질 때 읽히므로, 다시 켜지 않아도 되도록 **첫 실행 전에** 설치합니다.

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

### 메모리가 8GB인 컴퓨터라면 (선택)

Elasticsearch는 켜질 때 컴퓨터의 메모리 크기를 보고, 자신이 쓸 메모리(JVM 힙)를 스스로 정합니다. 메모리가 8GB인 컴퓨터에서는 Kibana와 15장부터 쓰는 AI 모델까지 함께 띄우면 메모리가 모자랄 수 있으므로, 처음 실행하기 전에 힙을 **2GB**로 정해 둡니다. 힙 2GB로도 이 교재의 모든 실습을 할 수 있습니다. 메모리가 16GB 이상이면 건너뜁니다. 메모리 크기는 Windows **설정 → 시스템 → 정보**, macOS **Apple 메뉴 → 이 Mac에 관하여**에서 봅니다.

VS Code로 `config` 폴더 안 `jvm.options.d` 폴더에 `heap.options` 파일을 만듭니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21
code config\jvm.options.d\heap.options
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
code config/jvm.options.d/heap.options
```

열린 빈 파일에 다음 두 줄을 적고 저장합니다. 첫 줄은 시작 크기, 둘째 줄은 최대 크기이며 둘을 같게 둡니다.

```text
-Xms2g
-Xmx2g
```

### 실행

> 📘 개념 [C14. 디스크 워터마크](concept.md#c14-디스크-워터마크)

> [!IMPORTANT]
> 실행하기 전에 디스크 사용률이 **85% 아래**인지 확인하세요(256GB 디스크라면 약 40GB 이상 여유). Windows는 파일 탐색기 **내 PC**의 C: 드라이브, macOS는 **시스템 설정 → 일반 → 저장 공간**에서 봅니다. 1TB 이하 디스크에서 Elasticsearch는 남은 GB가 아니라 사용률로 판단합니다. 90%를 넘으면 새 인덱스를 만들지 못하고, 95%를 넘으면 인덱스를 읽기 전용으로 막습니다. 이 상태에서는 Kibana 로그인과 색인이 실패합니다.

터미널을 하나 열고 Elasticsearch를 실행합니다. 첫 실행은 보안 설정 때문에 1~2분 걸릴 수 있습니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch.bat
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch
```

> [!WARNING]
> Elasticsearch를 실행한 터미널을 닫으면 서버도 꺼집니다. 실습이 끝날 때까지 **이 터미널은 그대로 둡니다.** 끌 때는 그 터미널에서 `Ctrl`+`C`를 누릅니다(macOS도 `Cmd`가 아니라 `Ctrl`입니다). Windows에서 `일괄 작업을 끝내시겠습니까 (Y/N)?`가 나오면 `Y`를 입력하고 `Enter`를 누릅니다.

Windows에서는 처음 켤 때 **Windows 보안 경고**(OpenJDK Platform binary) 창이 뜰 수 있습니다. 다른 컴퓨터에서 들어오는 접속을 막도록 **취소**를 누릅니다. 실습은 내 컴퓨터 안에서만 하므로 문제가 없습니다.

### 처음 한 번만 나오는 보안 정보 보관

> 📘 개념 [C10. Elasticsearch 8의 기본 보안](concept.md#c10-elasticsearch-8의-기본-보안)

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

이 중 **`elastic` 비밀번호**를 바로 복사해 메모장에 잠시 붙여 둡니다. 비밀번호는 마우스로 드래그해 선택한 **상태에서** 복사합니다(Windows는 `Ctrl`+`C` 또는 오른쪽 클릭, macOS는 `Cmd`+`C`). Windows에서 선택이 풀린 채로 `Ctrl`+`C`를 누르면 Elasticsearch가 꺼지니 주의하세요. 창 제목에 「선택」이 보이면 `Esc`를 눌러 선택을 풀어야 서버가 계속 진행됩니다. **Kibana 등록 토큰(enrollment token)**은 아래에서 접속 주소를 바꾼 뒤 새로 만들므로 이번 것은 쓰지 않습니다. 인증서 지문도 이 교재에서는 쓰지 않습니다.

> [!CAUTION]
> 비밀번호와 토큰은 사람마다 다르게 만들어지는 보안 정보입니다. 교재의 예시 값을 쓰지 말고, 공개 저장소·메신저·AI 채팅에 붙이거나 화면을 찍어 올리지 마세요. 터미널 출력을 붙여 질문할 때도 이 값들은 지웁니다. 메모장의 값은 10절에서 비밀번호를 바꾼 뒤 지웁니다.

### 내 컴퓨터에서만 접속받게 바꾸기

> 📘 개념 [C16. 주소와 포트 — localhost와 VPN](concept.md#c16-주소와-포트--localhost와-vpn)

지금 Elasticsearch는 같은 Wi-Fi에 있는 **다른 컴퓨터의 접속도** 받는 상태입니다. 학교나 카페 Wi-Fi에서는 위험하고, VPN이 켜져 있으면 다음 단계의 도구가 실패하기도 합니다. Kibana를 연결하기 전에 **내 컴퓨터에서만** 접속을 받도록 바꿉니다.

1. Elasticsearch 터미널에서 `Ctrl`+`C`로 서버를 끕니다(Windows에서 `(Y/N)?`가 나오면 `Y`).
2. 설정 파일을 VS Code로 엽니다.

```bat Windows
code C:\elk\elasticsearch-8.19.21\config\elasticsearch.yml
```

```bash macOS
code ~/elk/elasticsearch-8.19.21/config/elasticsearch.yml
```

3. 파일 아래쪽에서 `http.host: 0.0.0.0` 줄을 찾아 다음처럼 바꾸고 저장합니다.

```yaml
http.host: localhost
```

4. 같은 터미널에서 Elasticsearch를 다시 켭니다(앞의 실행 명령과 같습니다). 이번에는 보안 안내 없이 켜집니다. 로그에 `started`가 들어간 줄이 나오고 출력이 잦아들면 다 켜진 것입니다.
5. **새 터미널**을 열고 Kibana 등록 토큰을 **새로** 만듭니다. 첫 실행 때 나온 토큰은 주소가 바뀌어 쓸 수 없습니다. 출력된 긴 문자열 전체를 복사해 둡니다.

```bat Windows
cd /d C:\elk\elasticsearch-8.19.21\bin
.\elasticsearch-create-enrollment-token.bat -s kibana
```

```bash macOS
cd ~/elk/elasticsearch-8.19.21
./bin/elasticsearch-create-enrollment-token -s kibana
```

나중에 비밀번호를 잊었거나 토큰의 유효 시간(30분)이 지났다면 다음 명령으로 다시 만듭니다. Elasticsearch가 켜진 상태에서 새 터미널을 열고, 첫 줄로 폴더를 옮긴 뒤 필요한 줄만 실행합니다. 비밀번호는 `elasticsearch-reset-password` 줄, 토큰은 `elasticsearch-create-enrollment-token` 줄입니다. 비밀번호를 다시 만들 때 `Please confirm that you would like to continue [y/N]`이 나오면 `y`를 입력합니다. 새 비밀번호는 `New value:` 뒤에 나옵니다.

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

> 📘 개념 [C11. Kibana와 등록 과정](concept.md#c11-kibana와-등록-과정)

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

Kibana는 켜지는 데 1~3분 걸립니다. Kibana 터미널에 `Kibana has not been configured`와 함께 `http://localhost:5601/?code=…` 주소가 나오면 준비된 것입니다. 그 전에는 브라우저에서 접속되지 않는 것이 정상입니다. 브라우저에서 `http://localhost:5601`을 엽니다. **Configure Elastic to get started** 화면에 8절 끝에서 **새로 만든 등록 토큰** 전체를 붙여 넣고 **Configure Elastic**을 누릅니다.

![Kibana 등록 토큰 입력 화면](images/kibana-enrollment-token.png "70%")

> [!WARNING]
> 등록 토큰은 `elastic` 비밀번호가 아닙니다. 터미널에서 여러 줄로 보이더라도 **긴 문자열 전체**를 빠짐없이 복사합니다.

### 인증 코드 입력

**Configure Elastic**을 누르면 **Verification required** 창이 열려 인증 코드를 묻습니다. 이때 Kibana 터미널에 나온 6자리 코드를 확인합니다.

```text
Your verification code is:  875 425
```

브라우저의 입력 칸에 **자신의 터미널에 나온 코드** 여섯 자리를 모두 넣은 뒤 **Verify**를 누릅니다. 터미널의 `?code=…` 주소를 눌러 열었다면 코드가 주소에 들어 있어 이 창 없이 바로 설정이 진행됩니다.

![Kibana 설정 진행 화면](images/kibana-verification-code.png "60%")

**Starting Elastic** 단계에서 Kibana가 마저 켜지느라 1~3분 걸립니다. 그동안 브라우저를 닫거나 새로고침하지 않습니다. 끝나면 로그인 화면으로 바뀝니다.

## 10. 비밀번호 바꾸고 Kibana 로그인

> 📘 개념 [C10. Elasticsearch 8의 기본 보안](concept.md#c10-elasticsearch-8의-기본-보안)

처음 만들어진 비밀번호는 길고 외우기 어렵습니다. 다른 곳에 쓰지 않는, 남이 추측하기 어려운 비밀번호(8자 이상)로 바꿉니다. **새 터미널**에서 Elasticsearch 폴더로 이동해 실행합니다. `-i`는 새 비밀번호를 직접 입력하겠다는 옵션입니다.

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
Password for the [elastic] user successfully reset.
```

계속할지 묻는 질문에는 `y`를 입력합니다. 비밀번호를 입력하는 동안 화면에 아무것도 표시되지 않는 것이 정상입니다. `successfully reset`이 나오면 처음 만들어진 비밀번호는 더 쓰이지 않으므로, 8절에서 메모장에 붙여 둔 값을 지웁니다.

> [!IMPORTANT]
> 실습용이라도 다른 서비스에서 쓰는 비밀번호를 재사용하지 마세요. Elasticsearch는 6자 이상이면 받지만 8자 이상을 권합니다. 공백과 따옴표는 11절의 `.env`에서 잘못 읽힐 수 있으니 넣지 않습니다. `elastic`은 모든 권한을 가진 관리자 계정입니다.

이제 Kibana 로그인 화면에서 **Username**에 `elastic`, **Password**에 방금 정한 비밀번호를 입력합니다.

![Kibana 로그인 화면](images/kibana-login.png "40%")

처음 로그인하면 **Welcome to Elastic — Start by adding integrations** 화면이 먼저 나올 수 있습니다. 나오면 **Explore on my own**을 누릅니다. 다음과 같은 홈 화면이 나오면 Elasticsearch와 Kibana의 설치와 연결이 끝난 것입니다.

![Kibana 홈 화면](images/kibana-home.png "85%")

### Kibana에서 Elasticsearch에 첫 요청 보내기

> 📘 개념 [C12. 요청과 응답 — Dev Tools](concept.md#c12-요청과-응답--dev-tools)

왼쪽 위 메뉴(`☰`)를 열고 맨 아래 **Management → Dev Tools**를 누릅니다.

1. 처음 열면 Console 안내 창이 뜰 수 있습니다. 뜨면 **Skip tour**를 누릅니다.
2. 왼쪽 입력 칸에는 예시 요청이 미리 들어 있습니다. 입력 칸 아래의 **Clear this input**을 눌러 비웁니다.
3. 다음 요청을 적고 `Ctrl`+`Enter`(macOS는 `Cmd`+`Enter`)를 누르거나, 줄 오른쪽의 ▶ 버튼을 누릅니다. 입력하는 동안 자동 완성 목록이 떠도 그대로 두고 실행하면 됩니다.

```http Kibana
GET /
```

오른쪽 응답 칸에 Elasticsearch 서버 정보가 나타나고, 칸 오른쪽 아래에 `200 - OK`가 표시됩니다. `version.number`가 `8.19.21`인지 확인하세요.

이어서 Nori가 설치됐는지도 확인합니다. 입력 칸을 비우고 다음 요청을 실행하면 결과에 `analysis-nori`가 보여야 합니다.

```http Kibana
GET /_cat/plugins?v
```

```text
name        component     version
my-computer analysis-nori 8.19.21
```

`name` 칸에는 자신의 컴퓨터 이름(노드 이름)이 나옵니다. Dev Tools는 다음 장부터 가장 자주 쓰는 화면입니다.

> [!NOTE]
> 직접 설치한 Elasticsearch는 무료 **Basic** 라이선스로 시작하고, 이 교재의 실습은 대부분 Basic에서 됩니다. 9장에서는 Webhook 전송에 필요한 30일 체험판(**Trial**)을 켜는데, Trial은 같은 메이저 버전(8.x)에서 **한 번만** 켤 수 있습니다. 9장 전에는 Kibana 화면의 **Start trial** 같은 버튼을 누르지 마세요.

## 11. Python에서 Elasticsearch 접속하기

> 📘 개념 [C13. 코드에서 접속하기 — 클라이언트와 .env](concept.md#c13-코드에서-접속하기--클라이언트와-env)

마지막으로 Python 코드에서 Elasticsearch에 접속합니다. 접속 정보는 코드에 직접 적지 않고 `.env` 파일에 따로 둡니다.

### `.env` 만들기

다음은 교재 저장소 폴더에 들어 있는 양식 파일입니다.

```dotenv file=.env.example
# 이 파일을 .env 로 복사한 뒤 비밀번호를 적으세요. (.env 는 Git에 기록되지 않습니다)
ES_URL=https://localhost:9200
ES_USERNAME=elastic
ES_PASSWORD=
```

6절에서 연 교재 저장소 VS Code 창의 터미널에서 이 양식을 `.env`로 복사합니다. 이 장의 남은 명령도 모두 이 터미널에서 실행합니다.

```bat Windows
copy .env.example .env
```

```bash macOS
cp .env.example .env
```

VS Code에서 `.env`를 열고 `ES_PASSWORD=` 뒤에 10절에서 정한 비밀번호를 적은 뒤 저장합니다. 따옴표는 붙이지 않습니다.

```dotenv
ES_URL=https://localhost:9200
ES_USERNAME=elastic
ES_PASSWORD=여기에_비밀번호
```

`.env`는 저장소의 `.gitignore`에 들어 있어 `git add`를 해도 기록되지 않습니다. 같은 터미널에서 확인합니다.

```bat
git status
```

```text
On branch main
Your branch is up to date with 'origin/main'.

nothing to commit, working tree clean
```

출력에 `.env`가 보이지 않으면 Git이 이 파일을 무시하고 있는 것입니다. 양식 파일인 `.env.example`에는 비밀번호를 적지 않습니다.

### 접속 확인 코드

[`labs/01_setup/check_es.py`](../../labs/01_setup/check_es.py) 전체입니다. `.env`가 없거나, 비밀번호가 틀리거나, 서버가 꺼져 있을 때 각각 무엇을 확인할지 알려 주도록 만들었습니다.

```python file=labs/01_setup/check_es.py
"""1장 실습: Python에서 Elasticsearch에 접속해 서버 정보를 읽는다.

교재 저장소 폴더에서 실행:
    uv run labs/01_setup/check_es.py
"""

import os
import sys
from urllib.parse import urlparse

from dotenv import load_dotenv
from elasticsearch import AuthenticationException, Elasticsearch
from elasticsearch import ConnectionError as ESConnectionError

load_dotenv()  # .env 파일의 값을 환경 변수로 읽어 온다

if not os.environ.get("ES_PASSWORD"):
    sys.exit(".env 파일이 없거나 ES_PASSWORD가 비어 있습니다. 교재 1장 11절을 보고 .env를 만드세요.")

# 아래에서 인증서 검증을 끄므로, 내 컴퓨터(localhost)의 Elasticsearch에만 접속한다
if urlparse(os.environ["ES_URL"]).hostname not in ("localhost", "127.0.0.1"):
    sys.exit("이 실습 코드는 인증서 검증을 끄므로 내 컴퓨터(localhost)에만 접속합니다. .env의 ES_URL을 확인하세요.")

es = Elasticsearch(
    os.environ["ES_URL"],
    basic_auth=(os.environ["ES_USERNAME"], os.environ["ES_PASSWORD"]),
    verify_certs=False,   # 실습용: 내 컴퓨터의 자체 서명 인증서라 검증을 끈다
    ssl_show_warn=False,  # 그에 따른 경고도 숨긴다
)

try:
    info = es.info()      # Kibana Dev Tools의 GET / 와 같은 요청
except AuthenticationException:
    sys.exit("인증 실패: .env의 ES_USERNAME, ES_PASSWORD를 확인하세요.")
except ESConnectionError:
    sys.exit(f"연결 실패: Elasticsearch가 켜져 있는지, 주소({os.environ['ES_URL']})가 맞는지 확인하세요.")

print("Elasticsearch 연결 성공")
print("  클러스터 이름:", info["cluster_name"])
print("  서버 버전:", info["version"]["number"])

es.close()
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

## 직접 해보기

> 📘 개념 [C12. 요청과 응답 — Dev Tools](concept.md#c12-요청과-응답--dev-tools) · [C13. 코드에서 접속하기 — 클라이언트와 .env](concept.md#c13-코드에서-접속하기--클라이언트와-env) · [C15. 샤드와 클러스터 상태](concept.md#c15-샤드와-클러스터-상태)

1. `hello.py`를 고쳐 자신의 이름을 담은 변수 `name`을 만들고 `홍길동님, 환경 준비 완료!`처럼 출력해 보세요. 문자열 앞에 `f`를 붙이면 `f"{name}님, …"`처럼 변수를 끼워 넣을 수 있습니다. 디버거로 `name` 값이 어떻게 보이는지 확인합니다.
2. Kibana Dev Tools에서 `GET /_cluster/health`를 실행하고 `status` 값을 확인해 보세요.
3. `check_es.py`의 `es.close()` 바로 위에 코드를 더해, 2번에서 본 클러스터 상태(`status`)를 Python에서도 출력해 보세요. Python 클라이언트에서는 `es.cluster.health()`를 씁니다.

<details>
<summary>1번 풀이</summary>

```python
name = "홍길동"
print(f"{name}님, 환경 준비 완료!")
```

```text
홍길동님, 환경 준비 완료!
```

`print` 줄에 중단점을 찍고 `F5`로 멈추면 **VARIABLES → Locals**에 `name`이 `'홍길동'`으로 보입니다.

</details>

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
- [ ] `config/elasticsearch.yml`의 `http.host`가 `localhost`이다.
- [ ] Kibana에 `elastic` 계정으로 로그인하고 Dev Tools에서 `GET /`를 실행했다.
- [ ] `GET /_cat/plugins?v` 결과에 `analysis-nori`가 보인다.
- [ ] 교재 저장소에서 `git status`를 실행하면 `.env`가 보이지 않는다.
- [ ] `check_es.py`가 `Elasticsearch 연결 성공`과 버전 `8.19.21`을 출력했다.

## 정리

- 실습 환경은 **VS Code·Python(uv)**, **Elasticsearch**, **Kibana** 세 덩어리이고, 모두 내 컴퓨터에서 실행됩니다.
- Elasticsearch는 `https://localhost:9200`, Kibana는 `http://localhost:5601`에서 동작합니다. 두 터미널은 실습 내내 켜 두고, 실습을 마치면 각 터미널에서 `Ctrl`+`C`로 끕니다.
- 다음 장부터는 실습 전에 8절의 실행 명령으로 Elasticsearch를, 9절의 명령으로 Kibana를 각각 다른 터미널에서 켭니다. 두 번째부터는 보안 안내나 등록 과정 없이 바로 켜집니다.
- 실습 명령은 교재 저장소 폴더에서 `uv run labs/…/파일.py` 형태로 실행합니다.
- 접속 정보는 `.env`에 두고, 코드와 GitHub에는 비밀번호를 남기지 않습니다.
- 같은 요청을 **Kibana Dev Tools**에서 먼저 시험하고 **Python**으로 옮깁니다.

## 문제가 생겼을 때

> 📘 개념 [C3. 터미널과 PATH](concept.md#c3-터미널과-path) · [C14. 디스크 워터마크](concept.md#c14-디스크-워터마크) · [C16. 주소와 포트 — localhost와 VPN](concept.md#c16-주소와-포트--localhost와-vpn)

| 증상 | 확인할 것 |
| --- | --- |
| Windows에서 `cd /d`가 오류를 내거나, 줄 앞이 `PS C:\…>`로 시작한다 | PowerShell 창입니다. 시작 메뉴에서 `cmd`를 검색해 **명령 프롬프트**를 엽니다. Windows 11의 **Windows 터미널** 창에서는 탭 옆 `∨` → **명령 프롬프트**로 새 탭을 엽니다. **설정**(`Ctrl`+`,`) → **시작** → **기본 프로필**을 **명령 프롬프트**로 바꾸고 **저장**을 누르면 `+`로도 열립니다. VS Code 터미널은 5절처럼 기본 프로필을 **Command Prompt**로 바꾸고 터미널을 새로 엽니다. |
| macOS 터미널에 「멀웨어로 추정되어 붙여넣기가 차단됨」(Possible malware, Paste blocked) 경고가 뜬다 | 터미널을 자주 쓰지 않는 Mac에서 웹 페이지 등의 명령을 복사해 붙여 넣으면 macOS가 띄우는 경고입니다. Mac은 손상되지 않았습니다. 붙여 넣으려는 명령이 교재에 적힌 그대로인지 확인한 뒤 **그래도 붙여넣기**(Paste Anyway)를 누릅니다. 출처를 모르는 명령이면 누르지 않습니다. |
| `'uv'은(는) 내부 또는 외부 명령…이 아닙니다` / `Python was not found` / `command not found` | 터미널과 VS Code를 모두 닫았다가 다시 엽니다. Windows는 Python 설치 때 **Add python.exe to PATH**를 체크했는지 확인합니다. 체크하지 않았다면 Python 설치 파일을 다시 실행해 **Modify** → **Next** → **Add Python to environment variables**를 체크하고 **Install**을 누릅니다. macOS에서 `code`만 찾지 못하면 1절의 **Shell Command: Install 'code' … in PATH**를 실행합니다. |
| `pip install uv` 끝에 `… which is not on PATH` 경고 | uv가 PATH 밖에 설치됐습니다. `python -m uv --version`으로 버전이 나오면, 이후 `uv` 대신 `python -m uv`를 써도 됩니다. |
| Kibana에 `Couldn't configure Elastic`이나 `Enter a valid enrollment token.`이 나온다 | 토큰 유효 시간(30분)이 지났거나 토큰을 일부만 복사했습니다. 8절의 명령으로 새 토큰을 만들어 끝까지 복사합니다. |
| 브라우저에 `Kibana server is not ready yet`이 나온다 | Kibana가 아직 켜지는 중이거나 Elasticsearch에 닿지 못한 상태입니다. 1~3분 기다린 뒤 새로고침합니다. 계속 나오면 Elasticsearch 터미널이 켜져 있는지 확인합니다. |
| `git clone`에서 `repository not found` | 주소의 사용자 이름이 맞는지 봅니다. Windows는 다른 GitHub 계정으로 로그인했을 수 있습니다. **제어판 → 자격 증명 관리자 → Windows 자격 증명**에서 `git:https://github.com` 항목을 제거하고, 저장소를 만든 계정으로 다시 로그인합니다. macOS는 토큰의 **Repository access**에 `es-rag-practice`를 골랐는지 확인합니다. |
| macOS `git clone`·`git push`에서 `Authentication failed` | `Password`에 GitHub 비밀번호를 넣었을 수 있습니다. 5절의 개인 액세스 토큰을 넣습니다. 토큰을 만들 때 `es-rag-practice` 저장소와 **Contents: Read and write**를 골랐는지도 확인합니다. 토큰을 만든 지 30일이 지났다면 기간이 끝난 것이니 같은 방법으로 새로 만들고, 명령을 다시 실행해 `Password`에 넣습니다. |
| `git commit`에서 `nothing to commit, working tree clean` | `README.md`를 저장하지 않았습니다. VS Code 탭 이름 옆에 ●가 있으면 저장 전입니다. 저장한 뒤 `git add .`부터 다시 실행합니다. |
| `git commit`에서 `Author identity unknown`이 나오거나, macOS에서 커밋은 됐지만 `Your name and email address were configured automatically`가 나온다 | 4절의 `git config --global` 두 줄(이름·이메일)을 실행하지 않았습니다. 실행한 뒤 다시 커밋합니다. macOS에서 이미 만든 커밋에는 Mac 사용자 이름과 컴퓨터 이름이 기록되지만, 연습 저장소라 그대로 두어도 됩니다. 다음 커밋부터 설정한 이름이 기록됩니다. |
| `uv run`에서 `Failed to spawn: labs/…` | 교재 저장소 폴더 밖에서 실행했습니다. 터미널 줄 앞의 경로가 `rag-search-textbook`으로 끝나는지 보고, 아니면 6절처럼 그 폴더로 이동합니다. |
| `ModuleNotFoundError: No module named 'dotenv'` | `python`으로 바로 실행했거나, 디버거가 `.venv`가 아닌 Python을 쓰고 있습니다. 터미널에서는 `uv run …`으로 실행하고, `F5`로 실행할 때는 7절처럼 **Python: Select Interpreter**에서 `.venv`의 Python을 고릅니다. |
| `check_es.py`에서 `.env 파일이 없거나…` | 교재 저장소 폴더에 `.env`가 있는지, `ES_PASSWORD=` 뒤에 비밀번호를 적고 저장했는지 확인합니다. Windows는 `dir .env*`를 실행해 파일이 `.env.txt`로 저장되지 않았는지 봅니다. 그렇게 저장됐다면 `ren .env.txt .env`로 이름을 바꿉니다. |
| `check_es.py`에서 `내 컴퓨터(localhost)에만 접속합니다` | `.env`의 `ES_URL`이 `https://localhost:9200`인지 확인합니다. |
| `check_es.py`에서 `연결 실패` | Elasticsearch 터미널이 켜져 있는지, `.env`의 주소가 `https://`로 시작하는지 확인합니다. |
| `check_es.py`에서 `인증 실패` | `.env`의 `ES_PASSWORD`가 10절에서 정한 비밀번호와 같은지 확인합니다. 8절 끝의 명령으로 비밀번호를 다시 만들었다면 `.env`도 새 비밀번호로 고칩니다. |
| 로그에 `flood stage disk watermark [95%] exceeded`, 또는 Kibana 로그인 실패 | 디스크가 거의 찼습니다. 사용률이 85% 아래로 내려가도록 파일을 지운 뒤 Elasticsearch를 다시 켭니다. 당장 비울 수 없다면 `config/elasticsearch.yml` 맨 끝에 `cluster.routing.allocation.disk.threshold_enabled: false`를 추가하고 다시 켭니다. 이 설정은 디스크가 100%까지 차도 막지 않아 컴퓨터 전체가 불안정해질 수 있습니다. 공간을 비운 뒤에는 이 줄을 지우고 다시 켭니다. |
| Kibana가 `Port 5601 is already in use`로 꺼진다 | Kibana가 이미 다른 터미널에서 실행 중입니다. 켜 둔 Kibana 터미널을 찾아 쓰거나, 그 터미널에서 `Ctrl`+`C`로 끈 뒤 다시 실행합니다. |
| `analysis-nori`가 목록에 없다 | Elasticsearch를 `Ctrl`+`C`로 끄고 8절의 Nori 설치 명령을 실행한 뒤 다시 켭니다. |
| `elasticsearch-reset-password`가 `Failed to determine the health of the cluster`로 실패하거나, Kibana가 토큰을 넣어도 연결하지 못한다 | VPN이 켜져 있으면 이 도구나 Kibana가 VPN 주소로 접속하려다 실패합니다. 8절 「내 컴퓨터에서만 접속받게 바꾸기」를 했는지, `config/elasticsearch.yml`의 `http.host`가 `localhost`인지 확인합니다. 바꾼 뒤에는 등록 토큰을 새로 만듭니다. |
