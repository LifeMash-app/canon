# Compose Modifier 사용과 레이아웃 책임

**재사용 UI의 최상위 크기와 외부 여백은 호출자가 정하고, 컴포넌트는 내부 배치와 디자인 규칙을 정합니다.** 판단 기준은 함수 안에서 `fillMaxWidth()`를 쓰는지 여부가 아니라 그 크기를 누가 결정해야 하는지입니다. 이 문서는 공식 Compose API 가이드의 Modifier 전달 규약, 크기 책임, 체인 순서, 함수 호출 표기 기준을 정리합니다.

## 함수 호출 표기

**컴포저블 함수를 호출할 때 괄호 안 인자는 모두 이름 있는 인자로 넘기고, 여러 인자는 각각 별도 줄에 씁니다.** 인자가 하나일 때는 식의 길이와 주변 문맥에 따라 한 줄과 여러 줄 중 읽기 쉬운 형식을 고릅니다. 여러 줄로 쓸 때는 여는 괄호 다음 줄부터 인자를 적고, 마지막 인자 뒤에도 쉼표를 붙인 뒤 닫는 괄호를 별도 줄에 둡니다.

```kotlin
Text(text = name)

Text(
    text = profile.description.ifBlank { profile.name },
)

UserProfile(
    name = name,
    description = description,
    modifier = Modifier.fillMaxWidth(),
)
```

- **위치 인자와 한 줄 다중 인자를 쓰지 않음**<br>`Text(name)`처럼 위치 인자를 쓰거나 여러 인자를 한 줄에 이어 적지 않으며, `onClick` 같은 콜백도 괄호 안에서 넘길 때는 이름을 명시합니다.
- **일반 함수 호출로 범위를 넓히지 않음**<br>이 표기 규칙은 컴포저블 호출에만 적용하고 `Modifier.padding(16.dp)` 같은 일반 함수 호출에는 적용하지 않습니다.
- **컴파일러 예외 두 가지는 그대로 유지함**<br>Kotlin이 이름 있는 인자를 지원하지 않는 함수 타입 슬롯(`content(...)`)은 위치 인자를 쓰고, Compose 컴파일러가 특별히 처리하는 `key`는 중간 표현(IR) 변환 오류를 피하기 위해 `key(month) { ... }` 형태를 유지합니다.

## 1. Modifier 전달 규약과 책임 분리

**UI 노드를 만드는 컴포저블은 `modifier: Modifier = Modifier`를 첫 번째 선택 인자로 받아 최상위 노드에 한 번만 적용하고, 호출자 체인 뒤에 내부 규칙을 이어 붙입니다.**

![Compose Modifier 소유권과 체인 전달 구조](images/compose-modifier-ownership.png)

- **첫 번째 선택 인자로 `modifier`를 둠**<br>필수 데이터와 콜백을 먼저 두고, 그다음 첫 번째 선택 인자로 `modifier: Modifier = Modifier`를 선언합니다.
- **전달받은 `modifier`는 최상위 노드에 한 번만 적용함**<br>최상위에 적용해야 호출자가 지정한 크기, 외부 여백, 접근성 의미 정보(`semantics`), 테스트 식별자(`testTag`)가 컴포넌트 바깥 경계에 연결됩니다.
- **호출자 체인 순서를 유지하고 자식에 중복 적용하지 않음**<br>내부 규칙은 `modifier.then(internalModifier)`처럼 뒤에 붙이거나 내부 자식 노드에 따로 적용하며, 전달값을 새 `Modifier`로 교체하거나 여러 자식에 반복 적용하지 않습니다.
- **UI 노드를 만들지 않는 함수에는 `modifier`를 추가하지 않음**<br>`Theme`이나 `CompositionLocalProvider`처럼 레이아웃 노드를 생성하지 않는 함수에는 의미 없는 `modifier` 인자를 두지 않습니다.

```kotlin
@Composable
fun ProfileCard(
    name: String,
    description: String,
    modifier: Modifier = Modifier,
) {
    // 외부 크기, 여백, testTag는 호출자가 넘긴 modifier로 결정
    Card(
        modifier = modifier,
    ) {
        // 내부 패딩과 자식 간격은 컴포넌트가 결정
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = name,
            )
            Text(
                text = description,
            )
        }
    }
}
```

호출부는 사용 위치에 따라 크기를 선택해 넘깁니다.

```kotlin
ProfileCard(
    name = name,
    description = description,
    modifier = Modifier.fillMaxWidth(),
)

ProfileCard(
    name = name,
    description = description,
    modifier = Modifier.width(200.dp),
)
```

내부 콘텐츠를 카드 너비 전체로 펼쳐야 하면 내부 `Column`에 `Modifier.fillMaxWidth().padding(16.dp)`를 쓸 수 있습니다. 다만 자식이 최대 너비를 요구하면 콘텐츠 폭에 맞춰 측정되는 `Card`도 함께 넓어지므로, 콘텐츠 폭으로 써야 하는 위치가 있다면 내부 채우기를 넣지 않습니다.

## 2. 최상위 크기와 부모 측정 제약

**`fillMaxWidth()`는 화면 전체 너비를 뜻하지 않고 부모가 전달한 측정 제약의 유한한 최대 너비를 채우므로, 공통 컴포넌트 루트에 기본으로 넣지 않습니다.**

```kotlin
// 피해야 하는 형태: 공통 컴포넌트 루트에 채우기를 고정함
Column(
    modifier = modifier.fillMaxWidth(),
) {
    Text(
        text = name,
    )
    Text(
        text = description,
    )
}
```

- **부모 최대 너비 제약에 따라 결과가 달라짐**<br>부모가 320.dp까지 허용하면 화면이 더 넓어도 320.dp까지만 채우며, 부모가 이미 정확한 너비를 요구하면 채우기를 빼도 루트 크기가 줄지 않을 수 있습니다.
- **앞선 고정 크기 제약이 우선 적용됨**<br>호출자가 앞에 `width(200.dp)`를 붙였다면 뒤의 `fillMaxWidth()`도 200.dp 제약 안에서 동작합니다.
- **무한 최대 너비나 세로 스크롤에서는 채우기가 기대대로 동작하지 않음**<br>수평 스크롤처럼 최대 너비가 무한한 축에서는 `fillMaxWidth()`가 유한 너비를 만들지 않고, 세로 스크롤 영역에서 `fillMaxSize()`가 남는 화면 높이를 자동 계산해 주지 않으므로 스크롤 축의 크기 정책은 부모와 함께 설계합니다.
- **불필요한 내부 채우기를 `wrapContentWidth()`로 상쇄하지 않음**<br>호출자가 `wrapContentWidth()`를 붙여 내부 `fillMaxWidth()`를 취소하려 하기보다 공통 컴포넌트에서 불필요한 루트 채우기를 제거합니다.

## 3. 컴포넌트 자체 크기 계약 예외

**전체 너비 배너처럼 채우기가 필수 디자인 계약인 컴포넌트만 루트에서 `fillMaxWidth()`를 쓰며, 함수 이름이나 KDoc에 그 조건을 명시합니다.**

```kotlin
/** 부모가 제공하는 유한한 최대 너비를 채우는 배너를 표시합니다. */
@Composable
fun FullWidthBanner(
    message: String,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.primaryContainer,
        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
    ) {
        Text(
            text = message,
            modifier = Modifier.padding(16.dp),
        )
    }
}
```

- **화면 전용 함수라도 이름만 보고 채우기를 넣지 않음**<br>`SomeScreenContent()`처럼 특정 화면 전용 함수는 화면 영역을 채울 수 있지만, 실제 부모가 제공하는 영역과 스크롤과 시스템 여백(`insets`) 처리를 확인한 뒤 결정하며 공통 컴포넌트로 추출할 때 크기 계약을 다시 검토합니다.
- **아이콘 크기, 종횡비, 최소 터치 영역은 디자인 시스템 계약을 따름**<br>크기 충돌을 해결하려고 `requiredSize()`로 부모 제약을 벗어나거나 호출자와 컴포넌트 양쪽에 `width()`를 반복 추가하지 않습니다.

## 4. Modifier 순서와 제약 전파

**Modifier는 CSS처럼 마지막 선언이 앞 값을 덮어쓰지 않고, 바깥에서 안쪽으로 제약을 전달한 뒤 안쪽에서 바깥으로 측정 크기를 돌려주는 순차 체인으로 동작합니다.**

![Modifier 순서에 따른 크기 제약, 터치 영역, 배경 페인트 변화](images/compose-modifier-order.png)

- **크기 제약 순서(`width`와 `fillMaxWidth`)**<br>부모가 `0..320.dp`를 허용할 때 `Modifier.width(200.dp).fillMaxWidth()`는 앞에서 200.dp로 고정되어 200.dp가 되지만, `Modifier.fillMaxWidth().width(200.dp)`는 먼저 320.dp로 고정되어 뒤의 `width(200.dp)`가 너비를 줄이지 못합니다.
- **클릭 영역 순서(`clickable`과 `padding`)**<br>`Modifier.clickable(onClick = onClick).padding(16.dp)`는 16.dp 패딩까지 클릭 영역에 포함하고, `Modifier.padding(16.dp).clickable(onClick = onClick)`는 패딩 안쪽만 클릭 영역으로 둡니다. 실제 터치 판정에는 최소 터치 영역 보정과 주변 요소도 영향을 주므로 기기에서 함께 확인합니다.
- **배경과 리플 클리핑 순서(`background` → `clip` → `clickable`)**<br>리플은 테마 기본값으로 켜 두고, 불투명 배경 뒤에 형태 클리핑과 클릭을 붙여 리플이 배경 위에 그려지면서 모서리 밖으로 삐져나오지 않게 합니다. 어두운 배경 버튼은 `LocalContentColor`를 밝은 전경색으로 맞춰 밝은 리플 대비를 확보합니다.
- **터치 피드백 3분류와 명시 선택**<br>화면과 컴포넌트 코드에서 날것의 `clickable`, `selectable`, `toggleable`을 직접 호출하지 않고, 디자인 시스템의 터치 확장 함수에 기본값 없는 피드백 인자를 넘겨 세 갈래 중 하나를 명시합니다. 면이 있는 버튼, 칩, 카드, 원형 아이콘과 풀폭 리스트 행은 형태 클리핑된 리플(`Ripple`, `Row`)을 씁니다. 좋아요와 댓글, 연결 핀처럼 아이콘 자체가 상태를 표현하는 액션은 리플 대신 아이콘 눌림과 채움 모션(`PressMotion` 또는 전용 애니메이션)을 씁니다. 본문 텍스트, 인라인 숫자와 핸들, 원형 아바타 트레이, 배경 딤, 자체 슬라이딩 인디케이터가 있는 탭 바는 무피드백(`None`)으로 둡니다.
- **배경 페인트 순서(`background`와 `padding`)**<br>`Modifier.background(color).padding(16.dp)`는 패딩 영역까지 배경을 칠하고, `Modifier.padding(16.dp).background(color)`는 바깥 16.dp를 비워 두고 안쪽만 칠합니다. `padding()` 자체에 외부 여백과 내부 여백 구분이 따로 있지 않고, 다른 Modifier와의 상대 순서로 역할이 결정됩니다.
- **내부 체인 결합 시 호출자 체인을 앞에 유지함**<br>`modifier.padding(...)`이나 `modifier.then(internalModifier)`로 호출자 체인을 앞에 두고, `Modifier.padding(...).then(modifier)`처럼 순서를 뒤집지 않습니다.

## 5. 책임 판단표

**아래 표의 기본 책임을 기준으로 크기와 여백과 배치 Modifier를 호출자와 컴포넌트에 나눕니다.**

| 설정 | 기본 책임 | 판단 기준 |
| --- | --- | --- |
| 루트 `fillMaxWidth()`, `fillMaxSize()` | 호출자 | 사용 위치에서 차지할 영역 선택 |
| 루트 `width()`, `height()` | 호출자 | 특정 화면 위치의 고정 크기 지정 |
| 컴포넌트 사이 여백 | 호출자 | 부모의 `Arrangement`나 호출자 `padding()` 사용 |
| 내부 콘텐츠 패딩 | 컴포넌트 | 테두리, 배경과 콘텐츠 사이 디자인 규칙 |
| 내부 `Arrangement`, `Alignment` | 컴포넌트 | 컴포넌트 내부 자식 배치 규칙 |
| 부모 기준 `align()`, `weight()` | 호출자 | `RowScope`, `ColumnScope`, `BoxScope` 직접 자식에 지정 |
| 내부 자식 `fillMaxWidth()` | 컴포넌트 | 루트 측정 크기 확장 여부 확인 |
| 최소 크기, 종횡비, 터치 영역 | 컴포넌트 계약 | 디자인 시스템과 플랫폼 접근성 규칙 |
| 전체 너비 필수 UI | 컴포넌트 계약 | 이름과 KDoc에 필수 계약 명시 |

`weight()` 같은 부모 데이터 Modifier는 전달된 루트가 그 부모가 측정하는 직접 자식일 때만 적용되므로, 중간에 래퍼 컴포저블을 추가하면 이 관계가 유지되는지 확인합니다.

## 6. 작성과 리뷰 절차

**컴포저블을 작성하거나 리뷰할 때는 아래 여섯 단계 순서로 크기 계약, 체인 순서, 실제 화면 동작을 확인합니다.**

1. **컴포넌트 범위와 크기 계약 결정**<br>공통 UI인지 화면 전용 UI인지, 채우기가 필수 계약인지 호출자 선택인지 먼저 정하고 [함수 호출 표기](#함수-호출-표기) 규칙을 맞춥니다.
2. **루트 `modifier` 전달 확인**<br>첫 번째 선택 인자인 `modifier`를 최상위 노드에 한 번만 적용했는지와 루트 채우기에 근거가 있는지 확인합니다.
3. **내부 패딩과 자식 확장 영향 확인**<br>내부 패딩과 간격을 컴포넌트가 관리하되, 자식의 `fillMaxWidth()`가 콘텐츠 폭 루트를 의도치 않게 넓히지 않는지 확인합니다.
4. **Modifier 순서와 부모 제약 확인**<br>4절 그림 기준으로 너비, 클릭 영역, 배경, `semantics` 경계가 의도와 일치하는지 확인합니다.
5. **다중 폭 Preview 비교**<br>공통 UI를 변경하면 콘텐츠 폭, 전체 폭, 제한된 폭의 Preview를 비교하고 작은 화면에서 긴 문구와 줄바꿈을 확인합니다.
6. **기기 실동작 확인**<br>클릭 영역, 접근성 리더, 스크롤, 소프트 키보드(`IME`)가 관련되면 Preview만으로 끝내지 않고 실제 기기나 에뮬레이터에서 동작을 확인합니다.

## 공식 근거

- **기본 Modifier 인자, 루트 전달, 호출자 체인과 내부 체인의 순서**<br>[Compose API Guidelines: Elements accept and respect a Modifier parameter](https://android.googlesource.com/platform/frameworks/support/+/androidx-main/compose/docs/compose-api-guidelines.md#elements-accept-and-respect-a-modifier-parameter)
- **Modifier 인자 순서와 루트 적용**<br>[Compose Component API Guidelines](https://android.googlesource.com/platform/frameworks/support/+/androidx-main/compose/docs/compose-component-api-guidelines.md)
- **체인 순서, padding과 clickable, 부모 데이터와 scope**<br>[Compose modifiers](https://developer.android.com/develop/ui/compose/modifiers)
- **부모 제약과 size, fill, wrap 계열 조합의 측정 과정**<br>[Constraints and modifier order](https://developer.android.com/develop/ui/compose/layouts/constraints-modifiers)
