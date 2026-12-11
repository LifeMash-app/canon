# iOS SwiftUI 리팩터링 진행 지침

**각 대상 `Route`에서 시작해 하위 뷰 생성 관계를 따라 깊이 우선(DFS)으로 `View` 타입을 하나씩 점검하고, 수정한 뷰가 있으면 부모 호출부부터 다시 확인합니다.** 호출 그래프 시각화가 필요하면 [UI DFS 분석 도구](../../tools/ui-dfs/README.md)로 인터랙티브 리포트를 생성합니다.

![SwiftUI 4단계 DFS 뷰 점검 루프 애니메이션](images/swiftui-dfs-refactoring-loop.gif)

단계별 일시정지나 수동 이동이 필요하면 원본 [swiftui-dfs-refactoring-loop.html](images/swiftui-dfs-refactoring-loop.html)을 브라우저에서 열어 확인할 수 있습니다.

## 1. 점검 단위와 시작점

**점검 단위는 `View` 프로토콜을 따르는 타입 하나이며, 시작점은 모델과 서비스를 읽어 `Screen`에 값과 클로저를 넘기는 `Route` 뷰입니다.**

| 구분 | SwiftUI에서 읽는 대상 |
| --- | --- |
| 점검 단위 | `View` 프로토콜을 따르는 타입 하나 |
| 시그니처 | 저장 프로퍼티, 프로퍼티 래퍼, `init` |
| 본문 | `body`, `@ViewBuilder` 프로퍼티, `some View` 반환 보조 함수 |
| 자식 뷰 | 본문과 `sheet`, `fullScreenCover`, `navigationDestination`, `overlay` 클로저에서 생성하는 다른 `View` 타입 |

- **`Route`와 `Screen`의 역할을 구분함**<br>`Route`는 `ObservableObject` 모델과 서비스를 읽어 `Screen`에 불변 값과 동작 클로저를 전달하며(`NavigationStack` 경로 값 타입과 별개), `Screen`은 전달받은 값을 표시하고 사용자 동작을 클로저로 알립니다.
- **별도 `Route`가 없으면 상위 조립 뷰 호출부에서 시작함**<br>점검을 시작하려고 빈 `Route` 타입을 먼저 만들지 않으며, `Screen`이 `ObservableObject` 모델을 직접 받으면 `Route`와 `Screen` 분리를 체크리스트 항목으로 추가합니다.

```swift
// Route: 모델과 서비스를 소유하고 Screen에 값과 동작 클로저만 전달
struct ProfileRoute: View {
    @StateObject private var viewModel: ProfileViewModel

    var body: some View {
        ProfileScreen(
            name: viewModel.name,
            isEditing: viewModel.isEditing,
            onSave: viewModel.save,
            badge: { StatusBadge(status: viewModel.status) }
        )
    }
}

// Screen: 단일 뷰 내부 상태는 @State private로 두고, 슬롯은 제네릭 @ViewBuilder로 받음
struct ProfileScreen<Badge: View>: View {
    let name: String
    let isEditing: Bool
    let onSave: () -> Void
    @ViewBuilder let badge: () -> Badge
    @State private var draftName = ""

    var body: some View {
        VStack {
            badge()
            TextField("Name", text: $draftName)
                .opacity(isEditing ? 1 : 0)
                .allowsHitTesting(isEditing)
                .accessibilityHidden(!isEditing)
        }
    }
}
```

## 2. 뷰별 전용 체크리스트 작성

**뷰를 방문할 때마다 시그니처, 전체 본문, 실제 호출부에서 상태, 효과, 슬롯, 분기, 하위 뷰를 추출해 그 뷰 전용 체크리스트를 만듭니다.**

| 점검 관점 | 확인할 항목 |
| --- | --- |
| 상태 소유권 | `@State`, `@StateObject`, `@FocusState`의 읽기 및 수정 위치와 가장 가까운 공통 상위 뷰 |
| 상태와 이벤트 전달 | `Route` 모델 연결, 하위 뷰 값 수신, `@Binding` 쓰기, 동작 클로저 전달 |
| 슬롯 구성 | 호출부마다 달라지는 영역과 `@ViewBuilder` 인자의 호출부 가독성(`AnyView` 미사용) |
| 조건 분기 | 화면 구성 선택 분기(상위 소유)와 단일 뷰 내부 표현 분기(해당 뷰 소유) 구분 |
| SwiftUI 작성 규칙 | 시그니처, `init` 인자 레이블, `task`와 `onChange`와 `onAppear` 효과, `.id(_:)` 사용 |

- **한 뷰 안에서만 읽고 수정하는 상태는 `@State private`로 둠**<br>다른 뷰와 공유할 필요가 없는 상태를 상위로 올리지 않습니다.
- **상태를 유지한 채 뷰를 감출 때는 `if` 분기 대신 표시 수정자를 씀**<br>`if` 분기에서 제거되거나 `.id(_:)` 값이 바뀐 뷰는 `@State`와 `@StateObject` 인스턴스가 해제되므로, 상태를 유지해야 하면 `opacity(0)`, `allowsHitTesting(false)`, `accessibilityHidden(true)`로 감춥니다.
- **모든 항목에 판정 근거를 기록하고 재방문 시 갱신함**<br>각 체크리스트 항목에 판정 결과와 코드 위치를 적고, 적용 대상이 없으면 확인 범위와 이유를 남기며, 같은 뷰를 다시 방문하면 최신 코드 기준으로 체크리스트를 갱신합니다.

## 3. DFS 순회와 수정 후 재점검

**현재 뷰가 기준을 충족하면 자식으로 내려가고, 수정했으면 영향받은 항목을 다시 열어 부모 호출부부터 재점검합니다.**

1. **자식 뷰 깊이 우선 순회**<br>직접 생성하는 자식 뷰를 하나씩 점검하고, 자식을 모두 확인하면 부모로 올라가 다음 형제로 이동합니다.
2. **수정 시 부모 호출부와 새 상태 소유자 재점검**<br>현재 뷰나 호출부를 수정했으면 부모로 돌아가 바뀐 `init` 인자, 슬롯, 상태 소유권을 확인합니다. 상태를 더 상위로 올렸으면 새 소유자까지 확인하고, 시작점에서 수정했으면 그 `Route`부터 다시 점검합니다.
3. **영향 범위 기반 항목 재개방**<br>바뀐 상태를 읽거나 쓰는 곳, 슬롯을 제공하거나 배치하는 곳, 클로저를 전달하거나 처리하는 곳을 따라 재점검 범위를 정합니다. `if` 분기나 `.id(_:)`를 바꿨으면 하위 `@State`와 `@StateObject`가 재생성되는 시점까지 확인하고 영향받은 항목을 다시 열어 해당 경로로 내려갑니다.
4. **공유 뷰의 본문과 호출부 분리 점검**<br>여러 경로가 공유하는 뷰는 본문 검증 결과를 재사용하되, 상태와 클로저와 슬롯 구성은 실제 호출부마다 확인하고 공유 뷰의 계약이 바뀌면 모든 호출부를 다시 점검합니다.

```text
각 대상 Route에서 시작한다
    현재 뷰와 실제 호출부에서 전용 체크리스트를 작성하고 확인한다
    수정이 필요하면
        현재 뷰와 영향을 받는 호출부를 수정한다
        영향받은 점검 항목을 다시 연다
        부모로 돌아간다. 부모가 없으면 현재 Route를 다시 점검한다
    기준을 충족하면
        점검이 남은 자식으로 내려간다
        자식을 모두 확인했으면 부모로 올라가 다음 형제로 이동한다
```

## 4. 완료 판정과 실기기 검증

**뷰를 한 번 방문한 기록과 마지막 수정 기준 검증을 마친 기록을 구분하고, 진입점마다 시뮬레이터나 기기에서 실제 화면 동작을 확인합니다.**

- **마지막 수정 이후 재점검 완료 시점에만 경로를 완료로 표시함**<br>전용 체크리스트와 마지막 수정의 영향을 받은 호출부 및 하위 경로의 재점검을 모두 마친 뒤 완료로 판정합니다.
- **실제 호출 진입점마다 초기 상태, 사용자 동작, 복귀 동작을 검증함**<br>여러 경로가 공통 뷰를 사용하도록 바꿨다면 각 진입점에서 의도한 UI가 표시되는지 시뮬레이터나 기기에서 확인합니다([P-05](../../principles/README.md)).

## 공식 근거

| 자료 | 따르는 기준 |
| --- | --- |
| Apple [State](https://developer.apple.com/documentation/swiftui/state), [StateObject](https://developer.apple.com/documentation/swiftui/stateobject), [ObservedObject](https://developer.apple.com/documentation/swiftui/observedobject) 문서 | `private` 선언, 소유와 전달, `@Binding`, `StateObject(wrappedValue:)`와 `.id(_:)` |
| [Demystify SwiftUI](https://developer.apple.com/videos/play/wwdc2021/10022/) (WWDC21) | 분기와 뷰 identity, `AnyView` 대신 제네릭 `@ViewBuilder` |
| [Demystify SwiftUI performance](https://developer.apple.com/videos/play/wwdc2023/10160/) (WWDC23) | 필요한 값만 전달해 의존성 축소 |
| [Swift API Design Guidelines](https://www.swift.org/documentation/api-design-guidelines/) | `init` 인자 레이블 |
