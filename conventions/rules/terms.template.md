# 코드 용어 사전 템플릿

**서버, Android, iOS, 웹 코드는 도메인 개념을 프로젝트의 용어 사전에 등록한 단어로 부릅니다.** 이 파일은 프로젝트별 `terms.md`를 만들 때 복사해 쓰는 템플릿이며, 실제 프로젝트에서는 [N-02](naming.md)에 따라 금지 열의 단어를 코드에 쓰지 않습니다.

## 용어 예시

| 단어 | 개념 | 하위 형태 | 쓰이는 곳 | 금지 |
| --- | --- | --- | --- | --- |
| `AccountId` | 로그인한 계정의 식별자 값 | 없음 | backend, mobile, web | UserId, MemberId |
| `SessionState` | 기기의 현재 로그인 수명 상태 | `SignedOut`, `ReauthenticationRequired`, `Authenticated` | mobile, web | AuthState, LoginStatus |
| `OperationReceipt` | `Idempotency-Key`로 실행한 변경 작업의 조회 영수증 | 없음 | backend, mobile | JobReceipt, MutationReceipt |
| `OperationOutcome` | 서버 변경 작업의 확정 또는 불명 결과 | `Applied`, `NotApplied`, `Unknown`, `ResultExpired` | backend, mobile | MutationOutcome |

## 작성 기준

- **코드 식별자에 쓰는 단어만 둠**<br>기획서나 화면 문구의 별칭은 개념 열의 괄호에 짧게 적고, 표의 첫 열은 실제 코드 식별자를 씁니다.
- **하위 형태에는 sealed 타입이나 동반 상태 enum 값을 적음**<br>표에 적은 상태 이름과 코드 정의를 일치시킵니다.
- **이름을 바꾼 식별자는 금지 열에 `(옛 이름)`을 붙여 남김**<br>옛 이름이 코드에 다시 들어오지 않게 검색할 때 씁니다.
- **프로젝트 `targets.json`의 `termsDoc`으로 연결함**<br>`sync_agents.py`에 프로젝트의 `terms.md` 경로를 지정하면 각 저장소 `AGENTS.md`의 `N-02` 링크가 프로젝트 용어 사전을 가리킵니다.

## 열

| 열 | 값 |
| --- | --- |
| 단어 | 코드 식별자에 쓰는 형태 |
| 개념 | 단어가 가리키는 대상 |
| 하위 형태 | sealed 타입이나 동반 상태 enum의 값 |
| 쓰이는 곳 | 저장소와 모듈 |
| 금지 | 같은 개념에 쓰지 않는 단어 |

## 관련 문서

- [이름 규칙](naming.md)
- [용어 등록하기](../guides/add-term.md)
