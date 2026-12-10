# 규칙 바꾸기

**규칙은 `conventions/` 원본에서만 고치고, HTML과 각 저장소의 `AGENTS.md`는 스크립트로 다시 만듭니다.**

## 순서

1. 바꿀 규칙의 문서를 `conventions/rules/`에서 고칩니다.
   - 새 규칙은 그 문서에서 가장 큰 번호의 다음 ID를 받습니다.
   - 없애는 규칙은 행을 지우고, 그 ID는 다시 쓰지 않습니다.
   - 적용 열은 [README의 규칙 ID](../README.md) 절에 있는 값만 씁니다.
2. 규칙을 정한 이유를 같은 이름의 `conventions/rationale/` 문서에 ID별 절로 씁니다.
3. 작업 순서가 바뀌면 `conventions/guides/`의 문서를 고칩니다. 새 문서를 만들면 `conventions/README.md`의 표에 행을 더합니다.
4. 형식 검사와 HTML 빌드를 실행해 내용과 링크를 확인합니다.

   ```sh
   python3 tools/conventions/build.py --check
   python3 tools/conventions/build.py
   ```

5. 프로젝트의 `targets.json`과 `routing.json`을 지정해 각 저장소의 `AGENTS.md`를 다시 만듭니다. 스크립트는 대상 저장소의 작업 트리 파일을 바로 고치므로, 각 저장소를 작업 브랜치로 바꾼 뒤 실행합니다.

   ```sh
   python3 tools/conventions/sync_agents.py \
     --workspace <작업 공간 경로> \
     --targets <프로젝트 targets.json> \
     --routing <프로젝트 routing.json>
   python3 tools/conventions/sync_agents.py \
     --workspace <작업 공간 경로> \
     --targets <프로젝트 targets.json> \
     --routing <프로젝트 routing.json> \
     --check
   ```

6. 규범 저장소 PR을 먼저 병합하고, `AGENTS.md`가 바뀐 각 코드 저장소마다 PR을 올립니다.

## 새 저장소나 적용 범위를 더할 때

1. 프로젝트의 `targets.json`에 그 저장소의 `AGENTS.md` 경로, 받을 적용 범위(`scopes`), 라우팅 범위(`routingScopes`)를 더합니다.
2. 새 적용 값이면 `conventions/README.md`의 규칙 ID 절과 `tools/conventions/canon.py`의 `SCOPES`에 더합니다.
3. 위 순서의 4단계부터 진행합니다.
