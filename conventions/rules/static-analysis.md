# 포맷과 정적 검사

**포맷과 함수 크기는 도구가 검사하고, 리뷰는 동작을 봅니다.**

## 규칙

| ID | 규칙 | 적용 | 검사 |
| --- | --- | --- | --- |
| S-01 | 포맷은 EditorConfig와 formatter가 정하고 리뷰에서 다투지 않습니다. | 코드 | ktlint, SwiftLint |
| S-02 | 검사 설정에서 기본값과 다르게 둔 규칙에는 이유를 한 줄 주석으로 남깁니다. | 코드 | 리뷰 |
| S-03 | mobile의 일반 함수는 60줄, `@Composable` 함수는 120줄을 넘지 않습니다. | mobile | detekt |
| S-04 | backend의 함수는 90줄을 넘지 않습니다. | backend | detekt |
| S-05 | 함수의 매개변수는 8개를 넘지 않습니다. | backend, mobile | detekt |
| S-06 | 길이 기준을 넘는 함수를 나눌 때 상태와 효과는 원래 함수에 둡니다. | mobile | 리뷰 |
| S-07 | baseline에는 규칙을 켜거나 기준을 바꿀 때 있던 위반만 기록합니다. | backend, mobile | 리뷰 |
| S-08 | 식 본문(`=`) 함수에는 반환 타입을 적습니다. | backend, mobile | detekt |
| S-09 | Unit을 반환하는 함수는 식 본문 대신 블록 본문(`{ }`)으로 씁니다. | backend, mobile | detekt |

## 세부

- **S-03 줄 수는 빈 줄과 주석을 빼고 셈**<br>어노테이션 줄은 세고, 테스트 소스는 검사하지 않습니다. `@Preview` 함수와 debug 소스의 고정 데이터도 검사합니다.
- **S-05 생성자는 mobile 10개, backend 8개**<br>mobile의 `@Composable` 함수는 매개변수 수를 세지 않습니다.
- **S-06 원래 함수에 두는 것**<br>`remember`, `rememberSaveable`, `LaunchedEffect`, `DisposableEffect`의 키와 위치입니다. 나눈 함수에는 값과 콜백을 넘깁니다.
- **S-07 baseline은 줄이기만 함**<br>새 위반을 숨기려고 baseline을 다시 만들지 않고, 고친 위반은 baseline에서 지웁니다.
- **S-08, S-09를 함께 지키면 모든 함수가 반환 타입을 드러냄**<br>블록 본문 함수는 Unit이 아니면 컴파일러가 반환 타입을 요구하므로, 반환 타입이 없는 함수는 Unit 블록 본문 함수뿐입니다. 블록 본문 함수에 `: Unit`은 적지 않습니다(detekt `OptionalUnit`).
- **S-08, S-09는 테스트 소스에도 적용함**<br>`= runTest { }` 테스트는 `{ runTest { } }` 블록 본문으로 씁니다.
- **S-08 적는 타입은 추론 타입과 같게 함**<br>더 넓은 상위 타입으로 바꾸면 호출하는 쪽의 타입과 DI 컨테이너 빈 타입이 바뀝니다.
- **생성 파일만 검사에서 뺌**<br>코드 생성기가 만든 파일은 제외하되, 공유 모듈과 디자인 시스템 모듈의 직접 작성한 코드는 검사에 포함합니다.

## 권장 기준값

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

각 저장소의 `config/detekt/detekt.yml` 옆에 `README.md`를 두어 설정 출처와 기본값에서 바꾼 이유를 기록합니다.

## 관련 문서

- [포맷과 정적 검사의 근거](../rationale/static-analysis.md)
- [긴 함수 나누기](../guides/split-long-function.md)
