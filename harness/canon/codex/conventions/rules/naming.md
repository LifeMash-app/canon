# 이름 규칙

**도메인 개념은 용어 사전의 단어로 쓰고, 이름만 읽어도 분류와 하는 일을 바로 알 수 있게 짓습니다.** 모든 언어의 타입, 함수, 변수와 서버 API 필드에 같이 적용합니다.

## 규칙

| ID | 규칙 | 적용 | 검사 |
| --- | --- | --- | --- |
| N-01 | 함수와 변수는 lowerCamelCase, 타입은 UpperCamelCase, 상수는 UPPER_SNAKE_CASE로 씁니다. | 코드 | linter, 리뷰 |
| N-02 | 도메인 개념은 [코드 용어 사전](terms.template.md)에 등록한 단어로 씁니다. | 코드 | 리뷰 |
| N-03 | 사전에 없는 개념은 사전에 먼저 등록한 뒤 코드에 씁니다. | 코드 | 리뷰 |
| N-04 | 타입 이름은 분류 단어를 앞에 둡니다. | 코드 | 리뷰 |
| N-05 | 한 폴더의 타입은 같은 분류 단어 하나로 시작합니다. | 코드 | 리뷰 |
| N-06 | 패키지나 폴더 이름, 화면 묶음 접두사, 플랫폼 핵심 용어와 겹치는 단어는 타입 이름에 쓰지 않습니다. | 코드 | 리뷰 |
| N-07 | 하는 일을 말하지 않는 이름(`Utils`, `Manager` 등)을 쓰지 않습니다. | 코드 | 리뷰 |
| N-08 | 함수 이름은 하는 일을 말하는 동사구로 씁니다. | 코드 | 리뷰 |
| N-09 | 같은 모듈에 이름이 같고 하는 일이 다른 함수를 두지 않습니다. | 코드 | 리뷰 |
| N-10 | 같은 일은 서버, 모바일, 웹 등 모든 플랫폼에서 같은 동사로 씁니다. | 코드 | 리뷰 |
| N-11 | 변수와 매개변수 이름은 타입이 가리키는 대상과 그 소유자를 말합니다. | 코드 | 리뷰 |
| N-12 | 시각과 버전은 `updatedAt`, `revision`처럼 이름으로 구분합니다. | 코드 | 리뷰 |
| N-13 | 상태는 현재 행위 단계로, 결과는 직관적인 성공과 실패 어휘로 짓습니다. | 코드 | 리뷰 |

## 세부

- **N-01 선언형 UI 컴포넌트 함수는 대문자로 시작하는 명사구**<br>React 함수 컴포넌트나 Jetpack Compose의 `@Composable` 함수처럼 UI 요소를 나타내는 함수는 타입과 같은 표기를 씁니다(`CalendarMonthScreen`).
- **N-02 금지 열의 단어는 쓰지 않음**<br>타입, 함수, 변수, API 필드 이름 모두에 적용합니다. 각 프로젝트는 [코드 용어 사전 템플릿](terms.template.md)을 복사해 자기 저장소의 `terms.md`를 관리합니다.
- **N-05 분류 단어를 두 개 이어 붙이지 않음**<br>분류가 둘 필요하면 둘째 분류는 폴더로 옮깁니다.
- **N-06 다른 모듈이 import하는 공개 계약은 기능 이름을 앞에 둠**<br>import한 쪽에서 어느 기능의 계약인지 이름으로 구분해야 하기 때문입니다.
- **N-06 플랫폼 핵심 용어와 화면 묶음 접두사를 피하고 API 어휘에 맞춤**<br>`Lifecycle`, `Context`, `Scope`처럼 플랫폼 핵심 개념과 겹치거나 특정 화면 이름에서 기계적으로 복사한 접두사를 피하고, API 계약과 제품 용어에 자리 잡은 어휘(`/me/login-methods`에 대응하는 `LoginMethod`, `LoginProvider`)를 그대로 씁니다.
- **N-07 금지하는 이름**<br>`Utils`, `Common`, `Helper`, `Manager`, `Handler`, `Runner`, `Processor`, `Wrapper`, `Base`, `Result`
- **N-08 실행용 콜드 스트림과 상태 관찰 스트림을 동사로 구분함**<br>수집 자체가 실행과 부수효과를 일으키는 콜드 스트림은 구체 행위 동사(`withdraw()`, `syncCalendar()`)로 짓고, 이미 흐르는 상태를 구독만 하는 스트림은 `observe*`(`observeEvents()`)나 명사 프로퍼티(`state`, `session`)로 짓습니다. `run*`이나 `execute*` 같은 추상 실행 동사로 본질을 흐리지 않습니다.
- **N-13 실패 사유를 상태 이름으로 늘리거나 애매한 부정 결과를 두지 않음**<br>상태는 지금 가능한 행위 단계(`Idle`, `Submitting`, `Done`)만 말하고 사유는 시작 상태의 데이터로 담습니다. 결과는 `Completed`와 `Failed`처럼 직관적인 이분법으로 짓고, `NotCompleted` 같은 애매한 부정 표현이나 일대일 미러 래퍼 이름을 두지 않습니다.

## 예시

| ID | ○ | ✗ |
| --- | --- | --- |
| N-04 | `RepeatDaily`, `RepeatWeekly` | `DailyRepeat`, `WeeklyRepeat` |
| N-05 | `device/ImportReader`, `reminder/DeliverySchedule` | `ReminderDeliverySchedule` |
| N-06 | `calendar/domain/Repeat`, `LoginProvider` | `calendar/domain/CalendarRepeat`, `OnboardingType`, `LifecycleProvider` |
| N-07 | `EventSorter` | `EventUtils`, `CalendarManager`, `WithdrawalRunner` |
| N-08 | `observeEvents()`, `withdraw()`, `openSession(token)` | `events()`, `observeWithdrawal()`, `runWithdrawal()` |
| N-09 | `saveDraft`, `commitDraft` | 두 파일의 `save` |
| N-10 | 모든 플랫폼에서 `loadMonth()` | `fetchMonth()`와 `loadMonth()` 혼용 |
| N-11 | `eventSchedule`, `ownerTimeZone` | `item`, `zone` |
| N-12 | `updatedAt: Instant`, `revision: Long` | `version: Instant` |
| N-13 | `Idle`, `Submitting`, `Done`, `Completed`, `Failed` | `FailedAfterPrepare`, `NotCompleted` |

## 예외

- **외부가 정한 이름은 그대로 씀**<br>외부 API, 플랫폼 SDK, 생성 코드가 정한 이름은 바꾸지 않습니다.
- **두 패키지에 걸친 코드**<br>둘이 모두 쓰면 상위 패키지로 옮기고, 둘을 잇는 코드는 바깥 패키지에 두고, 책임이 둘이면 파일을 나눕니다.

## 관련 문서

- [용어 등록하기](../guides/add-term.md)
