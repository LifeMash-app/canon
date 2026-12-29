# Canon

**Canon은 언어와 제품에 무관한 엔지니어링 설계 공리, 개발 컨벤션, 플랫폼별 실전 가이드와 검증 도구를 모아 둔 오픈소스 엔지니어링 핸드북입니다.** 모든 저장소의 `AGENTS.md`에는 상시 공리(`L0`)와 조건부 라우팅 표(`L1`)만 싣고, 작업 시점에 맞는 활성 규범과 가이드(`L2`)는 필요할 때 링크로 찾아 읽습니다.

## 3계층 문서 구조

![Canon 3-Tier Engineering Document Model](images/canon-three-tier-architecture.png)

| 계층 | 이름 | 소비 시점 | 소유 위치 |
| --- | --- | --- | --- |
| L0 | 상시 공리 | 모든 작업 시작 시 항상 읽음 | [공통 설계 원칙](principles/README.md) |
| L1 | 조건부 라우팅 표 | 작업 조건이 정해졌을 때 필요한 문서만 고름 | [문서 라우팅 인덱스](routing.json) |
| L2 | 활성 규범과 가이드 | 라우팅 조건에 맞을 때 전체를 읽음 | `conventions/`, `guides/`와 각 프로젝트 `docs/` |

## 저장소 구조

Canon은 범용 규범 문서와 설정 주입형 CLI 도구를 한 저장소에서 관리합니다. 루트의 `routing.json`이 작업 조건과 가이드 매핑을 선언하고, 각 디렉터리가 역할별 원본을 소유합니다.

```text
canon/
├── .github/
│   └── workflows/
│       └── validate.yml              # PR과 main 푸시 시 문서, 링크, 동기화, 테스트 자동 검증
├── principles/
│   └── README.md                     # L0 상시 설계 공리 (P-01~P-06)
├── conventions/
│   ├── README.md                     # 언어 무관 공통 규칙 ID 체계 (N, T, W, S, V)와 인덱스
│   ├── rules/                        # 이름, 테스트, 문체, 공통 정적 검사, 버전 규칙과 용어 템플릿
│   └── guides/                       # 용어 등록, 규칙 변경, 릴리스 절차
├── guides/                           # 스택별 확장 가이드 (새 언어와 플랫폼 추가 시 이 아래에 확장)
│   ├── design/                       # 요구사항 감량, 상태 최소화, 추상화 감량, 복잡도 해체 프로토콜
│   ├── backend/                      # 모듈러 모놀리스 아키텍처, 실행 경계, Kotlin과 PostgreSQL 컨벤션, HTTP API 진화
│   ├── mobile/                       # 선언적 상태 흐름, Compose/SwiftUI 리팩터링, 출시 안전 체크리스트
│   └── kotlin/                       # 이펙티브 코루틴 플로우, Kotlin 정적 분석 기준과 다이어그램
├── tools/
│   ├── conventions/                  # 문서 검사(build.py)와 AGENTS.md 동기화(sync_agents.py)
│   ├── diagrams/                     # 다이어그램 HTML 원본 렌더링(render.py)과 1:1 짝 검사
│   ├── plugin/                       # 하네스별 플러그인 트리 생성과 드리프트 검사(generate_harness_trees.py)
│   └── ui-dfs/                       # Compose/SwiftUI 정적 호출 그래프 DFS 리포트 생성기
├── plugin/                           # /canon 스킬, 대화 모드 훅, 공통 매니페스트 템플릿, 로고 원본
├── harness/
│   └── canon/                        # Antigravity, Codex, Claude Code용 생성 플러그인 트리
├── .agents/plugins/marketplace.json  # Codex 로컬 마켓플레이스 매니페스트
├── .claude-plugin/marketplace.json   # Claude Code 마켓플레이스 매니페스트
├── images/                           # 루트 아키텍처 다이어그램 원본(.html)과 렌더링 이미지(.png)
├── routing.json                      # L1 기본 조건부 라우팅 인덱스
├── AGENTS.md                         # Canon 자체 작업 지침
├── README.md
└── LICENSE
```

## 문서와 도구 목록

| 경로 | 다루는 것 |
| --- | --- |
| [principles/README.md](principles/README.md) | 모든 프로젝트에 공통인 설계 공리 `P-01`~`P-06` (`L0`) |
| [routing.json](routing.json) | 작업 상황별 필독 문서와 범위 매핑 (`L1`) |
| [conventions/README.md](conventions/README.md) | 이름, 테스트, 문체, 정적 검사, 버전 규칙과 절차 (`L2`) |
| [guides/design/000-simplification-and-state.md](guides/design/000-simplification-and-state.md) | 요구사항 감량, 상태 최소화, 추상화 감량, 복잡도 해체 프로토콜 (`L2`) |
| [guides/backend/000-architecture.md](guides/backend/000-architecture.md) | 모듈러 모놀리스, 순수 도메인 경계, 트랜잭션, 확장, 무중단 DB 변경 (`L2`) |
| [guides/backend/100-conventions.md](guides/backend/100-conventions.md) | Kotlin과 PostgreSQL 백엔드 코드 배치, HTTP, SQL, 보안, 테스트 기준 (`L2`) |
| [guides/backend/200-api-evolution.md](guides/backend/200-api-evolution.md) | HTTP API 추가 중심 진화, Expand-Contract 분리, Deprecation과 Sunset, 426 전환 (`L2`) |
| [guides/mobile/000-state-and-effects.md](guides/mobile/000-state-and-effects.md) | 선언적 상태 흐름, 실행 경계, 장기 런타임, 동시 요청 정책 (`L2`) |
| [guides/mobile/100-compose-modifiers.md](guides/mobile/100-compose-modifiers.md) | Compose Modifier 전달 규약, 크기 책임, 호출 표기 (`L2`) |
| [guides/mobile/110-compose-refactoring.md](guides/mobile/110-compose-refactoring.md) | Android Compose DFS 리팩터링 진행 지침 (`L2`) |
| [guides/mobile/120-swiftui-refactoring.md](guides/mobile/120-swiftui-refactoring.md) | iOS SwiftUI DFS 리팩터링 진행 지침 (`L2`) |
| [guides/mobile/200-release-safety-checklist.md](guides/mobile/200-release-safety-checklist.md) | 모바일 출시 안전 핵심 체크리스트 (`L2`) |
| [guides/kotlin/000-effective-coroutines-flow.md](guides/kotlin/000-effective-coroutines-flow.md) | 코루틴과 Flow의 수명, 취소, 오류 전파, 동시성 규범 (`L2`) |
| [guides/kotlin/100-static-analysis.md](guides/kotlin/100-static-analysis.md) | Kotlin 함수 길이, 매개변수, 식 본문 반환 타입과 detekt 기준 (`L2`) |
| [tools/conventions/](tools/conventions/) | 규칙 검증, 단일 HTML 빌드, `AGENTS.md` 자동 동기화 스크립트 |
| [tools/diagrams/README.md](tools/diagrams/README.md) | 다이어그램 HTML 원본 렌더링과 HTML/PNG 1:1 짝 검사 도구 |
| [tools/plugin/generate_harness_trees.py](https://github.com/LifeMash-app/canon/blob/main/tools/plugin/generate_harness_trees.py) | Antigravity, Codex, Claude Code용 플러그인 트리 생성과 검증 스크립트 |
| [tools/ui-dfs/README.md](tools/ui-dfs/README.md) | Compose와 SwiftUI 호출 그래프 정적 분석과 인터랙티브 DFS HTML 리포트 생성기 |

## 프로젝트에 적용하는 방법

**Canon은 제품 중립적인 범용 코어로 유지하고, 프로젝트 고유의 도메인 용어, API 계약, 구현 문서는 각 프로젝트 저장소의 오버레이로 둡니다.**

![Generic Core and Project Overlay Pipeline](images/canon-overlay-flow.png)

1. 작업 공간에 `canon/` 저장소를 형제 폴더나 Git submodule로 배치합니다.
2. 프로젝트 저장소에는 도메인 용어 사전([템플릿](conventions/rules/terms.template.md)), 프로젝트 전용 `routing.json`, 동기화 대상 목록([예시](tools/conventions/targets.example.json))을 둡니다.
3. `sync_agents.py`에 프로젝트의 `targets.json`과 `routing.json`을 넘겨 각 저장소의 `AGENTS.md`에 `L0` 공리, `L1` 라우팅 표, 해당 저장소 범위에 맞는 컨벤션 규칙을 자동 반영합니다.

```sh
python3 canon/tools/conventions/build.py --check
python3 canon/tools/conventions/sync_agents.py \
  --workspace . \
  --targets path/to/targets.json \
  --routing path/to/routing.json
```

Compose와 SwiftUI 리팩터링 분석 도구는 프로젝트별 진입점과 소스 디렉터리를 JSON 설정([예시](tools/ui-dfs/config.example.json))으로 넘겨 실행합니다.

```sh
python3 canon/tools/ui-dfs/inspect-ui-dfs.py \
  --repo path/to/mobile \
  --config path/to/ui-dfs.json \
  --output build/ui-dfs.html
```

## 에이전트 플러그인으로 설치하고 사용하기

**git worktree나 외부 저장소에서도 경로가 깨지지 않도록 Antigravity, Codex, Claude Code용 `/canon` 플러그인 트리를 함께 배포합니다.** 모든 배포 트리는 단일 원본에서 [generate_harness_trees.py](https://github.com/LifeMash-app/canon/blob/main/tools/plugin/generate_harness_trees.py)가 생성합니다.

### Antigravity

로컬 저장소에서 생성 트리를 검증한 뒤 전역 플러그인으로 설치합니다. 설치하면 `rules/AGENTS.md`를 통해 `L0` 상시 공리(`P-01`~`P-06`)가 자동 적용되고 `/canon` 스킬과 대화 모드 훅이 함께 로드됩니다.

```sh
agy plugin validate --strict ./harness/canon/antigravity
agy plugin install ./harness/canon/antigravity
```

특정 작업 공간에서만 사용하려면 작업 공간 루트의 `.agents/plugins.json`에 아래 항목을 등록합니다.

```json
{
  "entries": [
    {
      "path": "canon/harness/canon",
      "include_only": ["antigravity"]
    }
  ]
}
```

### Codex

```sh
codex plugin marketplace add LifeMash-app/canon
codex plugin add canon@lifemash-canon
```

설치한 뒤 `$canon:canon`으로 작업에 맞는 `L0` 공리와 `L2` 가이드를 불러옵니다.

### Claude Code

```text
/plugin install canon --marketplace LifeMash-app/canon
```

설치한 뒤 `/canon`으로 작업에 맞는 원칙과 가이드를 불러옵니다.

### 워크스페이스 오버레이와 대화 모드 유지

`/canon` 스킬은 플러그인 내부의 `routing.json`과 함께 현재 작업 공간의 `docs/routing.json`과 `docs/terms.md`가 있으면 합쳐서 읽습니다. Antigravity와 Codex에서는 첫 줄 명령으로 한 세션 동안 Canon 모드를 유지하거나 끌 수 있습니다.

| 동작 | 한국어 입력 | 영어 및 슬래시 입력 |
| --- | --- | --- |
| 켜기 | `canon 모드 켜줘` | `canon mode on`, `/canon on` |
| 끄기 | `canon 모드 꺼줘` | `canon mode off`, `/canon off` |
| 상태 확인 | `canon 모드 상태` | `canon mode status`, `/canon status` |

플러그인 버전을 올릴 때는 [plugin.template.json](https://github.com/LifeMash-app/canon/blob/main/plugin/plugin.template.json)의 `version`을 수정한 뒤 `python3 tools/plugin/generate_harness_trees.py`를 실행해 세 배포 트리를 함께 갱신합니다.

## 자동 검증과 PR 기준

[Validate Canon](https://github.com/LifeMash-app/canon/blob/main/.github/workflows/validate.yml) 워크플로는 모든 PR과 `main` 푸시에서 아래 다섯 가지 조건이 모두 참일 때만 통과합니다.

- **문서 형식과 표기 규칙 통과**<br>`build.py --check`가 모든 `principles/`, `conventions/`, `guides/`, `README.md` 문서에서 엠대시, 가운뎃점, `<mark>` 금지(`W-04`, `W-07`)와 표 칸 단문 규칙(`W-05`)을 검사합니다.
- **링크와 라우팅 정합성 통과**<br>`conventions/README.md`에 빠진 문서가 없고, 모든 내부 상대 링크가 실제 파일을 가리키며, `routing.json`의 원칙 ID와 경로와 범위 스키마가 유효해야 합니다.
- **생성 구간 동기화 일치**<br>`sync_agents.py --self --check`를 실행했을 때 `AGENTS.md`의 `principles`와 `conventions` 생성 구간에 차이가 없어야 합니다.
- **다이어그램 원본 짝과 도구 단위 테스트 통과**<br>`tools/diagrams/render.py --check-pairs`로 모든 다이어그램 PNG와 원본 HTML의 1:1 대응을 확인하고, `tools/conventions`, `tools/diagrams`, `tools/ui-dfs`의 모든 단위 테스트가 통과해야 합니다.
- **플러그인 배포 트리 동기화와 훅 테스트 통과**<br>`tools/plugin/generate_harness_trees.py --check`로 세 배포 트리에 드리프트가 없음을 확인하고, `tools/plugin`과 `plugin/hooks/tests` 단위 테스트가 모두 통과해야 합니다.

제품 고유 명칭, 내부 URL, 작업 보드 ID, 개별 서비스의 도메인 용어가 섞이지 않았는지와 내용의 타당성은 사람이 PR 리뷰에서 확인합니다. PR을 올리기 전에 로컬에서 아래 명령으로 같은 검사를 미리 실행할 수 있습니다.

```sh
python3 tools/conventions/build.py --check
python3 tools/conventions/sync_agents.py --self --check
python3 tools/diagrams/render.py --check-pairs
python3 tools/plugin/generate_harness_trees.py --check
python3 -m unittest discover -s tools/conventions -v
python3 -m unittest discover -s tools/diagrams -v
python3 -m unittest discover -s tools/ui-dfs -v
python3 -m unittest discover -s tools/plugin -v
python3 -m unittest discover -s plugin/hooks/tests -v
```

변경한 내용을 수정 없이 파일에 반영하지 않고 차이만 확인하려면 `--check` 플래그를 유지합니다.

## 라이선스

[MIT](LICENSE)
