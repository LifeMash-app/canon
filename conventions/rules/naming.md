# 이름 규칙

**도메인 개념은 용어 사전의 단어로 쓰고, 이름만 읽어도 분류와 하는 일이 드러나게 짓습니다.** Kotlin, Swift, TypeScript의 타입, 함수, 변수와 서버 API 필드에 같이 적용합니다.

## 규칙

| ID | 규칙 | 적용 | 검사 |
| --- | --- | --- | --- |
| N-01 | 함수와 변수는 lowerCamelCase, 타입은 UpperCamelCase, 상수는 UPPER_SNAKE_CASE로 씁니다. | 코드 | detekt, 리뷰 |
| N-02 | 도메인 개념은 [코드 용어 사전](terms.template.md)에 등록한 단어로 씁니다. | 코드 | 리뷰 |
| N-03 | 사전에 없는 개념은 사전에 먼저 등록한 뒤 코드에 씁니다. | 코드 | 리뷰 |
| N-04 | 타입 이름은 분류 단어를 앞에 둡니다. | 코드 | 리뷰 |
| N-05 | 한 폴더의 타입은 같은 분류 단어 하나로 시작합니다. | 코드 | 리뷰 |
| N-06 | 패키지나 폴더 이름에 있는 단어는 타입 이름에서 뺍니다. | 코드 | 리뷰 |
| N-07 | 하는 일을 말하지 않는 이름(`Utils`, `Manager` 등)을 쓰지 않습니다. | 코드 | 리뷰 |
| N-08 | 함수 이름은 하는 일을 말하는 동사구로 씁니다. | 코드 | 리뷰 |
| N-09 | 같은 모듈에 이름이 같고 하는 일이 다른 함수를 두지 않습니다. | 코드 | 리뷰 |
| N-10 | 같은 일은 Kotlin, Swift, TypeScript에서 같은 동사로 씁니다. | 코드 | 리뷰 |
| N-11 | 변수와 매개변수 이름은 타입이 가리키는 대상과 그 소유자를 말합니다. | 코드 | 리뷰 |
| N-12 | 시각과 버전은 `updatedAt`, `revision`처럼 이름으로 구분합니다. | 코드 | 리뷰 |

## 세부

- **N-01 `@Composable` 함수는 대문자로 시작하는 명사구**<br>UI 요소를 나타내는 함수라서 타입과 같은 표기를 씁니다(`CalendarMonthScreen`).
- **N-02 금지 열의 단어는 쓰지 않음**<br>타입, 함수, 변수, API 필드 이름 모두에 적용합니다. 각 프로젝트는 [코드 용어 사전 템플릿](terms.template.md)을 복사해 자기 저장소의 `terms.md`를 관리합니다.
- **N-05 분류 단어를 두 개 이어 붙이지 않음**<br>분류가 둘 필요하면 둘째 분류는 폴더로 옮깁니다.
- **N-06 다른 모듈이 import하는 공개 계약은 기능 이름을 앞에 둠**<br>import한 쪽에서 어느 기능의 계약인지 이름으로 구분해야 하기 때문입니다.
- **N-07 금지하는 이름**<br>`Utils`, `Common`, `Helper`, `Manager`, `Base`, `Result`
- **N-08 Flow와 Promise를 반환하는 함수도 동사구**<br>수집하거나 기다릴 때 실행된다는 점은 반환 타입이 나타냅니다.

## 예시

| ID | ○ | ✗ |
| --- | --- | --- |
| N-04 | `RepeatDaily`, `RepeatWeekly` | `DailyRepeat`, `WeeklyRepeat` |
| N-05 | `device/ImportReader`, `reminder/DeliverySchedule` | `ReminderDeliverySchedule` |
| N-06 | `calendar/domain/Repeat` | `calendar/domain/CalendarRepeat` |
| N-07 | `EventSorter` | `EventUtils`, `CalendarManager` |
| N-08 | `observeEvents()`, `openSession(token)` | `events()`, `session(token)` |
| N-09 | `saveDraft`, `commitDraft` | 두 파일의 `save` |
| N-10 | 세 플랫폼 모두 `loadMonth()` | `fetchMonth()`와 `loadMonth()` |
| N-11 | `eventSchedule`, `ownerTimeZone` | `item`, `zone` |
| N-12 | `updatedAt: Instant`, `revision: Long` | `version: Instant` |

## 예외

- **외부가 정한 이름은 그대로 씀**<br>외부 API, 플랫폼 SDK, 생성 코드가 정한 이름은 바꾸지 않습니다.
- **두 패키지에 걸친 코드**<br>둘이 모두 쓰면 상위 패키지로 옮기고, 둘을 잇는 코드는 바깥 패키지에 두고, 책임이 둘이면 파일을 나눕니다.

## 관련 문서

- [이름 규칙의 근거](../rationale/naming.md)
- [용어 등록하기](../guides/add-term.md)
