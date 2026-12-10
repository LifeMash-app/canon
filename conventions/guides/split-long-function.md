# 긴 함수 나누기

**길이 기준([S-03](../rules/static-analysis.md))을 넘는 함수는 상태를 원래 자리에 둔 채 화면 부분이나 하는 일 단위로 나눕니다.**

## 순서

1. 나눌 함수의 상태와 부수 효과를 표시합니다. `remember`, `rememberSaveable`, `LaunchedEffect`, `DisposableEffect`의 키와 위치, Flow 연산 순서, 예외 처리를 확인합니다.
2. 화면 부분이나 하는 일 하나를 단위로 나눌 곳을 정합니다. 이름은 그 부분이나 일을 말합니다([N-08](../rules/naming.md)).
3. 상태와 부수 효과는 원래 함수에 두고, 나눈 함수에는 값과 콜백을 넘깁니다([S-06](../rules/static-analysis.md)).
4. 새 컴포저블은 `modifier: Modifier = Modifier`를 첫 번째 선택 인자로 받고 최상위 노드에 한 번 적용합니다. 호출 인자는 이름 있는 인자로 줄마다 씁니다.
5. baseline에 있던 함수면 detekt baseline 파일에서 그 `<ID>` 줄을 지웁니다.
6. 정적 검사와 단위 테스트, 빌드를 실행합니다.

   ```sh
   ./gradlew detekt
   ./gradlew :<모듈>:compileDebugKotlin :<모듈>:testDebugUnitTest
   ./gradlew :app:assembleDebug
   ```

   detekt 결과에 `LongMethod`, `ComposableLongMethod`가 없어야 합니다.
7. 화면 컴포저블을 나눴으면 기기에서 그 화면을 열고 나누기 전과 같은지 확인합니다. Preview와 빌드 통과는 화면 확인을 대신하지 않습니다.

## 확인할 것

- 나눈 함수도 길이 기준 안에 있는지
- 새 일반 함수의 매개변수가 8개 이하인지([S-05](../rules/static-analysis.md))
- 공개 함수의 시그니처가 바뀌지 않았는지
- ViewModel을 하위 컴포저블에 넘기지 않았는지(compose-rules `ViewModelInjection`)
