# Canon

**Canon은 언어와 제품에 무관한 엔지니어링 설계 공리, 개발 컨벤션, 플랫폼별 실전 가이드와 검증 도구를 모아 둔 오픈소스 엔지니어링 핸드북입니다.** 모든 저장소의 `AGENTS.md`에는 상시 공리(`L0`)와 조건부 라우팅 표(`L1`)만 싣고, 작업 시점에 맞는 활성 규범(`L2`)과 결정 근거(`L3`)는 필요할 때 링크로 찾아 읽습니다.

## 4계층 문서 구조

![Canon 4계층 문서 아키텍처](images/canon-four-tier-architecture.png)

| 계층 | 이름 | 소비 시점 | 소유 위치 |
| --- | --- | --- | --- |
| L0 | 상시 공리 | 모든 작업 시작 시 항상 읽음 | [공통 설계 원칙](principles/README.md) |
| L1 | 조건부 라우팅 표 | 작업 조건이 정해졌을 때 필요한 문서만 고름 | [문서 라우팅 인덱스](routing.json) |
| L2 | 활성 규범 | 라우팅 조건에 맞을 때 전체를 읽음 | `conventions/rules/`, `guides/`와 각 프로젝트 `docs/` |
| L3 | 결정 기록과 근거 | 왜 이 구조인지 확인하거나 구조를 바꿀 때 읽음 | `conventions/rationale/`와 각 프로젝트 `ADR-*.md` |

## 저장소 구성

| 경로 | 다루는 것 |
| --- | --- |
| [principles/README.md](principles/README.md) | 모든 프로젝트에 공통인 설계 공리 `P-01`~`P-06` (`L0`) |
| [routing.json](routing.json) | 작업 상황별 필독 문서와 범위 매핑 (`L1`) |
| [conventions/README.md](conventions/README.md) | 이름, 테스트, 결정 기록, 문체, 정적 검사, 버전 규칙과 근거 (`L2`, `L3`) |
| [guides/backend/architecture.md](guides/backend/architecture.md) | 모듈러 모놀리스, 순수 도메인 경계, 트랜잭션, 확장, 무중단 DB 변경 (`L2`) |
| [guides/backend/conventions.md](guides/backend/conventions.md) | Spring Boot와 PostgreSQL 백엔드 코드 배치, HTTP, SQL, 보안, 테스트 기준 (`L2`) |
| [guides/mobile/state-and-effects.md](guides/mobile/state-and-effects.md) | 선언적 상태 흐름, 실행 경계, 장기 런타임, 동시 요청 정책 (`L2`) |
| [guides/mobile/compose-modifiers.md](guides/mobile/compose-modifiers.md) | Compose Modifier 전달 규약, 크기 책임, 호출 표기 (`L2`) |
| [guides/mobile/compose-refactoring.md](guides/mobile/compose-refactoring.md) | Android Compose DFS 리팩터링 진행 지침 (`L2`) |
| [guides/mobile/swiftui-refactoring.md](guides/mobile/swiftui-refactoring.md) | iOS SwiftUI DFS 리팩터링 진행 지침 (`L2`) |
| [guides/mobile/release-safety-checklist.md](guides/mobile/release-safety-checklist.md) | 모바일 출시 안전 핵심 체크리스트 (`L2`) |
| [guides/kotlin/effective-coroutines-flow.md](guides/kotlin/effective-coroutines-flow.md) | 코루틴과 Flow의 수명, 취소, 오류 전파, 동시성 규범 (`L2`) |
| [tools/conventions/](tools/conventions/) | 규칙 검증, 단일 HTML 빌드, `AGENTS.md` 자동 동기화 스크립트 |
| [tools/ui-dfs/README.md](tools/ui-dfs/README.md) | Compose와 SwiftUI 호출 그래프 정적 분석과 인터랙티브 DFS HTML 리포트 생성기 |

## 프로젝트에 적용하는 방법

**Canon은 제품 중립적인 범용 코어로 유지하고, 프로젝트 고유의 도메인 용어, API 계약, 아키텍처 결정은 각 프로젝트 저장소의 오버레이로 둡니다.**

![범용 코어(Canon)와 프로젝트 오버레이 동기화 구조](images/canon-overlay-flow.png)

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
