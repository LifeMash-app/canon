# Compose Modifier 사용과 레이아웃 책임

## 기본 원칙

**재사용 UI의 최상위 크기와 외부 여백은 기본적으로 호출자가 정하고, 컴포넌트는 내부 배치와 디자인 규칙을 정합니다.** 판단 기준은 `fillMaxWidth()`를 함수 안에서 쓰는지가 아니라 그 크기를 누가 정해야 하는지입니다. 이 문서는 공식 Compose API 가이드의 Modifier 전달 규약과 크기 책임 기준을 구분해 정리합니다. 공식 가이드는 내부 `fillMaxWidth()`를 모두 금지하지는 않습니다.

## 함수 호출 표기

**컴포저블 함수를 호출할 때 괄호 안에 전달하는 모든 인자는 이름을 명시하고, 여러 인자는 각각 별도 줄에 작성합니다.** 인자가 하나라면 표현식의 길이와 복잡도, 주변 코드의 흐름을 고려해 한 줄 또는 여러 줄 중 읽기 쉬운 형식을 선택합니다. 여러 줄로 작성할 때는 여는 괄호 다음 줄부터 인자를 적고, 마지막 인자 뒤에도 쉼표를 붙인 뒤 닫는 괄호를 별도 줄에 둡니다.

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

`Text(name)`처럼 위치 인자를 사용하지 않습니다. `Text(text = name)`처럼 이름 있는 인자 하나를 한 줄로 적는 것은 허용하지만, 여러 인자를 같은 줄에 모아 쓰지 않습니다. `onClick` 같은 콜백도 괄호 안에서 전달할 때는 이름을 명시합니다. 이 규칙은 컴포저블 호출에 적용하며, `Modifier.padding(16.dp)` 같은 일반 함수 호출로 범위를 넓히지 않습니다.

Kotlin이 이름 있는 인자를 지원하지 않는 함수 타입의 슬롯 호출(`content(...)`)은 위치 인자를 사용합니다. Compose 컴파일러가 특별히 처리하는 `key`도 `key(month) { ... }` 형태를 유지합니다. 일부 Compose 컴파일러 도구 체인에서 `key(keys = arrayOf(month))`는 IR 변환 오류를 일으키므로 표기 규칙을 맞추기 위해 배열 전달로 바꾸지 않으며, 이 예외를 일반 컴포저블 호출로 확대하지 않습니다.

## 1. Modifier를 받는 함수의 계약

UI 노드를 만드는 컴포저블은 다음 규약을 따릅니다.

- `modifier: Modifier = Modifier`를 첫 번째 선택 인자로 둡니다. 필수 데이터와 콜백은 그 앞에 둡니다.
- 전달받은 Modifier는 최상위 UI 노드에 한 번 적용합니다.
- 내부 규칙은 전달받은 체인 뒤에 추가하거나 내부 자식에 적용합니다. 전달값을 새 `Modifier`로 바꾸어 버리지 않습니다.
- `Theme`이나 `CompositionLocalProvider`처럼 자체 UI 노드를 만들지 않는 함수에는 의미 없는 Modifier를 추가하지 않습니다.
- 자식별 설정은 의미 있는 API로 제공합니다. 같은 Modifier를 여러 자식에 반복 적용하지 않습니다.

```kotlin
@Composable
fun UserProfile(
    name: String,
    description: String,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier,
    ) {
        Text(
            text = name,
        )
        Text(
            text = description,
        )
    }
}
```

다음은 각각 다른 호출 환경의 예입니다. 예제의 이름과 설명은 호출자가 제공하는 데이터이며, 실제 앱의 고정 UI 문구는 문자열 리소스를 사용합니다. 예제는 필요한 Compose import를 생략한 설명용 코드이고 수치도 책임 구분을 설명하기 위한 값입니다.

```kotlin
UserProfile(
    name = name,
    description = description,
    modifier = Modifier.fillMaxWidth(),
)

UserProfile(
    name = name,
    description = description,
    modifier = Modifier.wrapContentWidth(),
)

UserProfile(
    name = name,
    description = description,
    modifier = Modifier.width(200.dp),
)
```

기본 `Column`은 부모 제약 안에서 콘텐츠에 필요한 크기를 측정합니다. `wrapContentWidth()`는 항상 필요한 설정이 아니며, 부모가 최소 너비를 주는 경우 자식 측정의 최소 너비 제약을 완화하려는 의도로 사용합니다. 부모가 허용하는 최종 배치 영역까지 무조건 콘텐츠 크기로 줄인다는 뜻은 아닙니다.

Modifier를 최상위에 적용해야 호출자가 지정한 크기, 여백, semantics, testTag와 부모 레이아웃용 정보가 같은 컴포넌트 경계에 연결됩니다. 다만 접근성 병합과 클릭 처리는 별도 동작 계약이라, 루트 Modifier만으로 모든 접근성 요구를 채우지는 못합니다.

## 2. 최상위 크기는 호출자가 결정합니다

다음과 같이 일반적인 프로필 컴포넌트의 루트에 채우기를 넣으면 기본 동작이 바뀝니다.

```kotlin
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

부모가 유한한 최대 너비를 주면 컴포넌트가 그 너비를 채워서, 화면, 다이얼로그, 작은 카드에서 같은 함수를 쓸 때 콘텐츠 폭에 맞추기 어려워집니다. 그래서 공통 컴포넌트의 기본 루트에서는 이 선택을 호출자에게 맡깁니다.

**`fillMaxWidth()`는 화면 너비를 뜻하지 않으며, Modifier가 받는 부모의 측정 제약에서 유한한 최대 너비를 사용합니다.**

- 부모가 320.dp까지 허용하면 그 범위가 기준이라, 화면이 더 넓어도 화면 전체를 채우지 않습니다.
- 앞선 `width(200.dp)`가 고정 제약을 만들었다면 뒤의 `fillMaxWidth()`도 그 제약 안에서 동작하므로, 내부 채우기가 호출자 너비를 항상 무시하지는 않습니다.
- 부모가 이미 정확한 너비를 요구하면 채우기를 제거해도 루트 크기가 줄지 않을 수 있습니다.
- 수평 스크롤처럼 최대 너비가 무한한 조건에서 `fillMaxWidth()`는 유한한 채우기 너비를 만들지 않습니다. 스크롤 축의 크기 정책은 부모와 함께 설계합니다.

`fillMaxSize()`도 같은 이유로 공통 UI에 기본으로 넣지 않고, 세로 스크롤 영역에서 남는 화면 높이를 자동으로 계산해 준다고 가정하지 않습니다.

## 3. 내부 배치는 컴포넌트가 결정합니다

```kotlin
@Composable
fun ProfileCard(
    name: String,
    description: String,
    modifier: Modifier = Modifier,
) {
    Card(
        modifier = modifier,
    ) {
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

`Card`의 외부 크기와 여백은 전달된 Modifier가 담당하고, 내부 패딩과 자식 사이 간격은 컴포넌트가 담당합니다. 전체 너비 카드가 필요한 화면에서는 `ProfileCard`의 `modifier` 인자에 `Modifier.fillMaxWidth()`를 전달합니다.

내부 콘텐츠를 가능한 너비로 펼쳐야 하는 설계라면 내부 Column에 다음 체인을 사용할 수도 있습니다.

```kotlin
modifier = Modifier
    .fillMaxWidth()
    .padding(16.dp)
```

다만 자식이 최대 너비를 요구하면 콘텐츠에 맞춰 측정되는 Card도 넓어질 수 있어서, 내부에 썼다고 외부 크기와 무관하지는 않습니다. 카드가 콘텐츠 폭을 유지해야 한다면 위의 기본 예처럼 내부 채우기도 생략하고, 채우기와 콘텐츠 폭 사용 사례를 함께 확인합니다.

## 4. 컴포넌트 자체의 크기 계약이 있는 예외

전체 너비 배너처럼 채우기가 명시적인 디자인 계약이면 루트에서 쓸 수 있으며, 이때 이름이나 KDoc에 조건을 적어 단순한 기본값과 필수 계약을 구별합니다.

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

여기서도 호출자가 앞에서 좁힌 너비 제약은 적용되므로, 부모와 무관하게 화면 전체 너비를 강제하는 API는 아닙니다. 여러 환경에서 크기를 선택해야 한다면 범용 Banner를 제공하고 화면에서 채우기를 결정하는 편이 낫습니다.

특정 화면 전용 `SomeScreenContent()`에서 화면 영역을 채우는 것도 괜찮지만, 함수 이름이 Screen이라는 이유만으로 채우기를 넣지 않고 실제 부모가 주는 콘텐츠 영역과 스크롤, insets 처리를 확인합니다. 화면 전용 함수를 공통 컴포넌트로 추출할 때 크기 계약도 재검토합니다.

아이콘 크기, 종횡비, 최소 터치 영역도 내부 책임이 될 수 있으며, 실제 값은 프로젝트의 디자인 시스템과 Material 컴포넌트 계약을 따릅니다. `requiredSize()`로 부모 제약을 벗어나게 만드는 방법은 일반적인 크기 충돌 해결책으로 사용하지 않습니다.

## 5. Modifier 순서가 동작을 결정합니다

**Modifier는 CSS처럼 마지막 선언이 이전 값을 덮어쓰는 설정이 아니라서, 체인 순서와 부모 제약을 함께 읽어야 합니다.** 레이아웃 제약은 바깥쪽 Modifier에서 안쪽으로 전달되고 측정 크기는 반대 방향으로 돌아옵니다.

```kotlin
Modifier.width(200.dp).fillMaxWidth()
Modifier.fillMaxWidth().width(200.dp)
```

부모가 0..320.dp의 너비를 허용한다고 가정하면, 첫 번째는 앞에서 너비를 200.dp로 고정해 200.dp가 되고 두 번째는 먼저 320.dp로 고정해서 뒤의 `width(200.dp)`가 이를 줄이지 못합니다. 부모 제약이 달라지면 결과도 달라집니다.

```kotlin
Modifier.clickable(onClick = onClick).padding(16.dp)
Modifier.padding(16.dp).clickable(onClick = onClick)
```

첫 번째는 패딩 영역까지 클릭 Modifier의 경계에 포함하고, 두 번째는 바깥 패딩을 뺀 안쪽에 클릭 Modifier를 둡니다. 실제 터치 판정에는 최소 터치 영역 보정과 주변 요소도 영향을 줄 수 있으므로, 체인 설명만으로 기기 검증을 대신하지 않습니다.

```kotlin
Modifier.background(color).padding(16.dp)
Modifier.padding(16.dp).background(color)
```

첫 번째 배경은 패딩 영역도 칠하고, 두 번째는 패딩 안쪽을 칠합니다. `padding()` 자체에 외부 여백과 내부 여백이라는 별도 종류가 있는 것이 아니라, 루트와 자식 중 어느 경계에서 다른 Modifier와 어떤 순서로 적용하는지로 역할이 정해집니다.

내부 체인을 추가할 때는 `modifier.padding(...)` 또는 `modifier.then(internalModifier)`처럼 호출자 체인을 앞에 유지합니다. `Modifier.padding(...).then(modifier)`로 일괄 뒤집거나 같은 체인을 루트와 자식에 중복 적용하지 않습니다.

## 6. 책임 판단표

| 설정 | 기본 책임 | 판단 기준 |
| --- | --- | --- |
| 루트 `fillMaxWidth()`, `fillMaxSize()` | 호출자 | 화면에서 차지할 영역을 선택합니다. |
| 루트 `width()`, `height()` | 호출자 | 특정 사용 위치의 크기를 정합니다. |
| 컴포넌트 사이 여백 | 호출자 | 부모의 `Arrangement`나 호출자 `padding()`을 사용합니다. |
| 내부 콘텐츠 패딩 | 컴포넌트 | 테두리, 배경과 콘텐츠 사이 디자인 규칙입니다. |
| 내부 `Arrangement`, `Alignment` | 컴포넌트 | 자체 자식 배치를 정합니다. |
| 부모 기준 `align()`, `weight()` | 호출자 | 올바른 `RowScope`, `ColumnScope`, `BoxScope`에서 지정합니다. |
| 내부 자식 `fillMaxWidth()` | 컴포넌트 | 루트의 측정 크기에도 미치는 영향을 확인합니다. |
| 최소 크기, 종횡비, 터치 영역 | 컴포넌트 계약 | 디자인 시스템과 플랫폼 규칙을 따릅니다. |
| 전체 너비가 필수인 명시적 UI | 컴포넌트 계약 | 사용 조건을 문서화하고 예외를 의도적으로 선택합니다. |

`Arrangement`와 `Alignment`는 Modifier가 아닌 레이아웃 인자로도 쓰이므로, 내부 정렬과 부모가 자식을 배치하는 정렬을 구분합니다. `weight()` 같은 부모 데이터 Modifier는 전달된 루트가 그 부모가 측정하는 직접 자식일 때만 효과가 있어서, 중간에 wrapper를 추가하면 이 관계가 유지되는지 확인합니다.

## 7. 작성과 리뷰 절차

1. 공통 UI인지 화면 전용 UI인지, 크기가 필수 계약인지 사용 위치의 선택인지 먼저 정합니다. 컴포저블 호출의 괄호 안 인자에 이름을 붙이고 여러 인자를 각각 별도 줄에 썼는지, 단일 인자는 한 줄과 여러 줄 중 문맥에서 읽기 쉬운 형식을 골랐는지 확인합니다.
2. 첫 번째 선택 인자인 `modifier`를 최상위에 한 번 적용하고, 루트 채우기와 고정 크기에 근거가 있는지 확인합니다.
3. 내부 패딩, 간격, 정렬은 내부에서 관리하되, 자식의 채우기가 루트 크기를 넓히지 않는지 확인합니다.
4. 부모 제약과 Modifier 순서를 읽어 너비, 클릭, 배경, semantics의 경계가 의도와 맞는지 확인합니다.
5. 공통 UI를 바꿀 때는 콘텐츠 폭, 전체 폭, 제한된 폭의 Preview를 비교하고, 기본 화면과 작은 화면에서 긴 문구와 줄바꿈을 확인합니다.
6. 실제 클릭 영역, 접근성 리더, 스크롤, IME가 관련되면 Preview만으로 끝내지 않고 기기에서 해당 동작을 확인합니다.

`wrapContentWidth()`를 호출자가 붙여 내부 `fillMaxWidth()`를 취소하려 하기보다, 범용 UI에서 불필요한 내부 채우기를 제거하는 것이 우선입니다. 크기 충돌을 해결하려고 호출자와 컴포넌트 양쪽에 `width()`, `requiredSize()`를 계속 덧붙이지 않습니다.

## 공식 근거

- **기본 Modifier 인자, 루트 전달, 호출자 체인과 내부 체인의 순서**<br>[Compose API Guidelines: Elements accept and respect a Modifier parameter](https://android.googlesource.com/platform/frameworks/support/+/androidx-main/compose/docs/compose-api-guidelines.md#elements-accept-and-respect-a-modifier-parameter)
- **Modifier 인자 순서와 루트 적용**<br>[Compose Component API Guidelines](https://android.googlesource.com/platform/frameworks/support/+/androidx-main/compose/docs/compose-component-api-guidelines.md)
- **체인 순서, padding과 clickable, 부모 데이터와 scope**<br>[Compose modifiers](https://developer.android.com/develop/ui/compose/modifiers)
- **부모 제약과 size, fill, wrap 계열 조합의 측정 과정**<br>[Constraints and modifier order](https://developer.android.com/develop/ui/compose/layouts/constraints-modifiers)
