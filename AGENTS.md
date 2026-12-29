# Canon 작업 지침

**Canon은 제품과 저장소에 무관한 범용 엔지니어링 규범과 도구를 관리합니다.** 특정 제품 이름, 내부 URL, 사내 작업 보드 ID, 개별 서비스의 도메인 용어를 이 저장소에 넣지 않습니다.

## 변경과 검증

- 문서를 고친 뒤 `python3 tools/conventions/build.py --check`로 표기 규칙(`W-04`, `W-05`, `W-07`)과 내부 링크, 규칙 ID, 라우팅 스키마를 확인합니다.
- `python3 tools/conventions/sync_agents.py --self --check`로 이 파일의 생성 구간이 최신 상태인지 확인합니다.
- 문서나 `plugin/` 원본을 고쳤으면 `python3 tools/plugin/generate_harness_trees.py`로 `harness/canon/` 배포 트리를 재생성하고 `python3 tools/plugin/generate_harness_trees.py --check`로 일치 여부를 확인합니다. `harness/canon/` 아래 파일은 직접 수정하지 않습니다.
- 도구 스크립트나 다이어그램, 플러그인을 고쳤으면 `python3 tools/diagrams/render.py --check-pairs`와 `python3 -m unittest discover -s tools/conventions`, `python3 -m unittest discover -s tools/diagrams`, `python3 -m unittest discover -s tools/ui-dfs`, `python3 -m unittest discover -s tools/plugin`, `python3 -m unittest discover -s plugin/hooks/tests` 통과를 확인하고, 로컬에 `agy`가 있으면 `agy plugin validate --strict harness/canon/antigravity`도 실행합니다.

<!-- principles:start -->
<!-- sync_agents.py가 principles와 routing.json에서 만듭니다. 이 구간을 직접 고치지 않습니다. -->
## 공통 설계 원칙

- 원칙의 원본과 적용 기준은 [Canon 공통 설계 원칙](principles/README.md)에 있고, 3계층 문서 구조와 전체 목록은 [Canon 문서 아키텍처](README.md)에 있습니다.

- **P-01** 같은 상태를 두 곳에 복사해 수동 동기화하지 않고 하나의 원본 상태에서 화면과 파생 값을 계산합니다.
- **P-02** 수명, 취소, 정리, 타이밍을 수동 플래그나 임의 지연 대신 스코프와 연산자 같은 구조로 표현합니다.
- **P-03** 방어 분기나 우회로 증상을 가리지 않고 시스템이 처음 잘못된 결정을 내린 지점을 고칩니다.
- **P-04** 새 요구나 제약을 덧대기 전에 죽은 경로와 불필요한 계층을 먼저 제거하고 첫 원리에서 다시 설계합니다.
- **P-05** 작업을 검증 가능한 작은 단위로 나누고 컴파일이나 추측 대신 실제 실행 표면에서 실패와 통과를 증명합니다.
- **P-06** 해결된 부분과 남은 제약, 직접 검증한 범위와 미검증 범위를 숨기지 않고 구분해 보고합니다.

### 작업별 필독 문서

| 작업 상황 | 관련 원칙 | 읽을 문서 |
| --- | --- | --- |
| 새 기능의 상태와 흐름을 설계하거나 복잡한 기존 코드를 리팩터링할 때 | P-01, P-03, P-04 | [단순화와 상태 설계 지침](guides/design/000-simplification-and-state.md) |
| 상태 소유권, 비동기 흐름, 코루틴 수명, 실행 경계를 설계하거나 수정할 때 | P-01, P-02, P-03 | [백엔드 아키텍처와 실행 경계](guides/backend/000-architecture.md), [모바일 선언적 상태 흐름과 실행 경계](guides/mobile/000-state-and-effects.md), [이펙티브 코루틴 플로우](guides/kotlin/000-effective-coroutines-flow.md) |
| Kotlin 백엔드 기능 패키지를 추가하거나 서버 코드, 트랜잭션, 통합 테스트를 작성할 때 | P-03, P-04, P-05 | [백엔드 아키텍처와 실행 경계](guides/backend/000-architecture.md), [백엔드 개발 컨벤션](guides/backend/100-conventions.md), [Kotlin 정적 분석 기준](guides/kotlin/100-static-analysis.md) |
| HTTP API 경로와 계약을 변경하거나 기존 경로 폐기, 호환 심 제거, 최소 앱 버전 전환을 계획할 때 | P-02, P-04, P-06 | [HTTP API 진화와 폐기 기준](guides/backend/200-api-evolution.md), [백엔드 개발 컨벤션](guides/backend/100-conventions.md) |
| Kotlin 함수 길이, 반환 타입, detekt 설정을 점검하거나 정적 검사 위반을 고칠 때 | P-04, P-05 | [Kotlin 정적 분석 기준](guides/kotlin/100-static-analysis.md) |
| Compose나 SwiftUI 화면을 리팩터링하거나 모바일 출시 빌드를 점검할 때 | P-01, P-04, P-05, P-06 | [Compose Modifier 사용과 레이아웃 책임](guides/mobile/100-compose-modifiers.md), [Android Compose 리팩터링 진행 지침](guides/mobile/110-compose-refactoring.md), [iOS SwiftUI 리팩터링 진행 지침](guides/mobile/120-swiftui-refactoring.md), [모바일 출시 안전 체크리스트](guides/mobile/200-release-safety-checklist.md) |
<!-- principles:end -->

<!-- conventions:start -->
<!-- sync_agents.py가 conventions/rules에서 만듭니다. 이 구간을 직접 고치지 않습니다. -->
## 개발 컨벤션

- 규칙의 원본과 절차는 [Canon 개발 컨벤션](conventions/README.md)에 있고, 리뷰에서는 규칙을 ID로 가리킵니다.

### [문서 문체](conventions/rules/writing.md)

- **W-01** 비유, 의인화, 질문형 제목 대신 실제 동작과 값을 씁니다.
- **W-02** 한 생각은 연결 어미로 이어 한 문장에 쓰고, 생각이 바뀌는 곳에서 문장을 나눕니다.
- **W-03** 결론을 첫 문장에 쓰고 한 사실은 한 곳에만 씁니다.
- **W-04** 엠대시와 가운뎃점을 쓰지 않습니다.
- **W-05** 표 칸에는 단어, 숫자, 짧은 구만 넣습니다.
- **W-06** 목록 항목은 결정을 말하는 굵은 이름 뒤 다음 줄에 설명을 씁니다.
- **W-07** 저장소 문서와 이슈에는 형광펜을 쓰지 않습니다.
- **W-08** 한 낱말은 한 개념에만 쓰고, 널리 쓰는 외래어와 코드 이름은 그대로 씁니다.
<!-- conventions:end -->
