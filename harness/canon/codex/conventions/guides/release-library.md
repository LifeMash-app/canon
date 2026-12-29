# 라이브러리 릴리스하기

**변경 기록의 `[Unreleased]` 절을 버전 절로 닫고, 병합 커밋에 태그를 만들어 릴리스합니다.** 규칙은 [버전과 변경 기록](../rules/versioning.md)에 있습니다.

## 순서

1. `CHANGELOG.md`의 `[Unreleased]` 항목을 읽고 [V-01](../rules/versioning.md)에 따라 버전 번호를 정합니다. `(호환 깨짐)` 항목이 있으면 1.0.0 전에는 MINOR, 1.0.0부터는 MAJOR를 올립니다.
2. `[Unreleased]` 아래 항목을 새 절 `## [<버전>] - <YYYY-MM-DD>`로 옮기고, 빈 `## [Unreleased]` 절을 위에 남깁니다.
3. 호환이 깨지는 항목이 있으면 그 버전 절 끝에 `### 옮기는 방법`과 바꾸기 전과 후의 코드를 둡니다.
4. 파일 끝의 비교 링크에 새 버전을 더합니다.

   ```markdown
   [Unreleased]: https://github.com/<조직>/<저장소>/compare/v<버전>...HEAD
   [<버전>]: https://github.com/<조직>/<저장소>/releases/tag/v<버전>
   ```

5. 빌드 설정의 버전 값을 바꾸고 변경 기록과 같은 PR로 올립니다.
6. PR을 병합한 뒤 병합 커밋에 태그를 만들고 push합니다.

   ```sh
   git tag v<버전> <병합 커밋>
   git push origin v<버전>
   ```

7. 패키지 레지스트리 게시 작업이 끝났는지 확인하고, 소비 프로젝트의 버전을 올리는 PR을 만듭니다.
