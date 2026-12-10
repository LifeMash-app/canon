# Kotlin 정적 분석 기준

**Kotlin 저장소에서는 포맷(ktlint)과 함수 길이, 매개변수 수, 식 본문 반환 타입을 detekt로 자동 검사합니다.** 이 문서는 [공통 포맷과 정적 검사 규칙](../../conventions/rules/static-analysis.md)(`S-01`, `S-02`, `S-07`)을 Kotlin(서버, Android, KMP) 프로젝트에 구체화한 스택 가이드입니다.

## 핵심 규칙

- **함수 길이 기준을 유지함**<br>빈 줄과 주석을 제외하고 어노테이션 줄을 포함해 서버 함수는 90줄, 모바일 일반 함수는 60줄, `@Composable` 함수는 120줄을 넘지 않습니다. 테스트 소스는 제외하고 `@Preview` 함수와 debug 고정 데이터는 포함합니다.
- **매개변수 수를 제한함**<br>일반 함수는 8개 이하로 제한합니다. 생성자는 서버 8개, 모바일(상태 데이터 클래스 포함) 10개 이하로 두고, `@Composable` 함수는 매개변수 수를 세지 않습니다.
- **식 본문(`=`) 함수에는 반환 타입을 적음**<br>함수 선언만 읽어도 반환 타입을 알 수 있게 명시하며, 추론 타입보다 넓은 상위 타입으로 바꾸지 않습니다(`ExpressionBodyReturnType`).
- **`Unit`을 반환하는 함수는 블록 본문(`{ }`)으로 씀**<br>값을 반환하는 식 본문 함수와 구분하고, 블록 본문 함수에는 `: Unit`을 적지 않습니다(`ExpressionBodyUnit`, `OptionalUnit`). 테스트의 `= runTest { }`도 `{ runTest { } }` 블록 본문으로 씁니다.
- **신규 `Mutex` 도입과 `suspend` 문맥 `runCatching`을 정적 검사로 차단함**<br>예외가 정당한 좁은 경계만 명시적으로 허용합니다([이펙티브 코루틴 플로우](000-effective-coroutines-flow.md#항목-7-동시-입력은-하나의-이벤트-흐름으로-합치고-mutex-대신-동시성-의도를-구조로-표현합니다)).

![Kotlin Return-Type Signature Matrix](images/kotlin-return-type-matrix.png)

## 권장 detekt 기준값

![detekt Size Thresholds and Baseline Ratchet](images/kotlin-detekt-thresholds.png)

| 항목 | backend | mobile |
| --- | --- | --- |
| EditorConfig 스타일 | `ktlint_official` | `android_studio` (detekt의 ktlint 규칙) |
| `MaxLineLength` | 꺼짐 | 160자 |
| `LongMethod` | 90줄 | 60줄 |
| `ComposableLongMethod` | 없음 | 120줄 |
| `ExpressionBodyReturnType`, `ExpressionBodyUnit` | 켜짐 | 켜짐 |
| `LongParameterList` 함수 | 8개 | 8개 |
| `LongParameterList` 생성자 | 8개 | 10개 |
| `ComplexCondition` | 6 | 5 |
| `CyclomaticComplexMethod` | 26 | 50 |
| `TooManyFunctions` 클래스 | 40 | 100 |
| `ReturnCount` | 꺼짐 | 꺼짐 |
| `MagicNumber` | 켜짐 | 꺼짐 |
| `TooGenericExceptionCaught` | 켜짐 | 켜짐 |

각 저장소의 `config/detekt/detekt.yml` 옆에 `README.md`를 두어 설정 출처와 기본값에서 바꾼 이유를 남깁니다. `@Composable` 함수가 길이 기준을 넘을 때 상태를 깨뜨리지 않고 분리하는 절차는 [Android Compose 리팩터링 진행 지침](../mobile/110-compose-refactoring.md#4-길이-기준을-넘는-컴포저블-분리)을 따릅니다.
