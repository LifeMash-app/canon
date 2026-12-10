# 테스트 작성

**테스트는 바뀌면 안 되는 결과를 검증하고, 이름만 읽어도 어떤 동작이 깨졌는지 알 수 있게 씁니다.**

## 규칙

| ID | 규칙 | 적용 | 검사 |
| --- | --- | --- | --- |
| T-01 | 구현을 그대로 복제하지 않고 바뀌면 안 되는 결과를 검증합니다. | 코드 | 리뷰 |
| T-02 | 테스트 이름은 검증하는 동작을 한글 문장으로 씁니다. | 코드 | 리뷰 |
| T-03 | 이름이 영어인 기존 테스트는 그 테스트를 고칠 때 한글 문장으로 바꿉니다. | 코드 | 리뷰 |
| T-04 | 본문은 준비, 실행, 검증 단계로 나누고 단계마다 한 줄 주석을 둡니다. | 코드 | 리뷰 |
| T-05 | 중간 값에 이름을 붙이고 단언문 안에서 계산하지 않습니다. | 코드 | 리뷰 |

## 세부

- **T-01 검증할 결과**<br>동작, 권한 누출, 중복 저장, 경합, 실패 응답처럼 구현이 바뀌어도 유지해야 하는 결과입니다.
- **T-02 도구별로 이름을 쓰는 곳**

  | 도구 | 쓰는 곳 |
  | --- | --- |
  | Kotlin JUnit | 백틱 함수 이름 |
  | XCTest | `test_` 뒤에 밑줄로 이은 한글 문장 |
  | Vitest, Playwright | `it`, `test`의 첫 인자 문자열 |

- **T-04 주석 형식**<br>`// 준비:`, `// 실행:`, `// 검증:` 뒤에 그 단계에서 하는 일을 씁니다.

## 예시

| ID | ○ | ✗ |
| --- | --- | --- |
| T-02 | ``fun `다른 회원의 일정을 수정하면 404를 반환한다`()`` | `fun updateOtherMembersEventReturns404()` |
| T-02 | `test_같은_날짜를_다시_누르면_작성_화면을_연다()` | `testTapSameDateTwice()` |
| T-02 | `it("빈 소개를 지우면 기존 사진을 유지한다")` | `it("clears bio")` |
| T-05 | `assertEquals(expectedTotal, total)` | `assertEquals(a.size + b.size - 1, total)` |

```kotlin
@Test
fun `다른 회원의 일정을 수정하면 404를 반환한다`() {
    // 준비: 회원 A가 만든 일정 하나와 회원 B의 토큰
    val eventOfA = createEvent(owner = memberA)

    // 실행: 회원 B가 그 일정을 수정한다
    val response = updateEvent(eventOfA.id, token = tokenOfB)

    // 검증: 존재를 드러내지 않고 404로 응답한다
    assertEquals(HttpStatus.NOT_FOUND, response.status)
}
```

## 예외

- **백틱 이름은 N-01의 예외**<br>detekt에서는 `@Test`가 붙은 함수를 `FunctionNaming` 검사에서 제외하거나 테스트 소스에 별도 규칙을 둡니다.

## 관련 문서

- [테스트 작성의 근거](../rationale/testing.md)
- [백엔드 개발 컨벤션](../../guides/backend/conventions.md)
