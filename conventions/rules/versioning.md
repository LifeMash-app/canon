# 버전과 변경 기록

**다른 저장소가 버전을 지정해 받는 라이브러리는 시맨틱 버전과 Keep a Changelog 형식으로 변경을 알립니다.**

## 규칙

| ID | 규칙 | 적용 | 검사 |
| --- | --- | --- | --- |
| V-01 | 버전은 시맨틱 버전입니다. | 라이브러리 | 리뷰 |
| V-02 | 게시한 버전과 `v<버전>` 태그는 옮기거나 덮어쓰지 않습니다. | 라이브러리 | 리뷰 |
| V-03 | `CHANGELOG.md`는 Keep a Changelog 1.1.0 형식으로 씁니다. | 라이브러리 | 리뷰 |
| V-04 | 호환이 깨지는 항목은 `(호환 깨짐)`으로 시작해 분류의 맨 위에 둡니다. | 라이브러리 | 리뷰 |
| V-05 | 호환이 깨지는 버전 절 끝에는 바꾸기 전과 후의 코드를 둡니다. | 라이브러리 | 리뷰 |
| V-06 | 공개 API를 바꾸는 PR은 같은 PR에서 `[Unreleased]`에 항목을 더합니다. | 라이브러리 | 리뷰 |

## 세부

- **V-01 올리는 자리**

  | 변경 | 1.0.0 이후 | 1.0.0 전 |
  | --- | --- | --- |
  | 공개 API 삭제, 시그니처 변경 | MAJOR | MINOR |
  | 공개 API 추가 | MINOR | PATCH |
  | 동작만 수정 | PATCH | PATCH |

- **V-03 버전 절**<br>배포 전 변경은 `## [Unreleased]`에 모으고, 배포할 때 제목을 `## [<버전>] - <YYYY-MM-DD>`로 바꿉니다.
- **V-03 분류**<br>`추가`, `변경`, `폐기 예정`, `제거`, `수정`, `보안` 중 항목이 있는 것만 씁니다.
- **V-05 절 이름은 `옮기는 방법`**<br>소비 프로젝트가 고칠 코드를 그대로 옮길 수 있게 전과 후를 나란히 둡니다.

## 예시

```markdown
## [Unreleased]

## [0.2.0] - 2026-12-10

### 변경

- (호환 깨짐) `flatMapLatestUnbuffered`의 이름을 `switchUnbuffered`로 바꿉니다.

### 옮기는 방법

    // 전
    upstream.flatMapLatestUnbuffered { load(it) }
    // 후
    upstream.switchUnbuffered { load(it) }
```

## 예외

- **앱과 서버**<br>다른 저장소가 버전을 지정해 받지 않으므로 각 저장소의 릴리스 절차를 따르며, 공개 HTTP API의 버전 진화와 폐기는 [HTTP API 진화와 폐기 기준](../../guides/backend/200-api-evolution.md)을 따릅니다.

## 관련 문서

- [라이브러리 릴리스하기](../guides/release-library.md)
- [HTTP API 진화와 폐기 기준](../../guides/backend/200-api-evolution.md)
