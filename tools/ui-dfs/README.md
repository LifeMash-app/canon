# UI DFS 분석 도구

**Compose와 SwiftUI 소스의 호출 그래프를 정적 분석해, 리팩터링 점검 순서(DFS 진입과 복귀, 공유 노드, 순환, 미해결 호출)를 인터랙티브 HTML 한 장으로 내보냅니다.** [Android Compose 리팩터링 진행 지침](../../guides/mobile/110-compose-refactoring.md)과 [iOS SwiftUI 리팩터링 진행 지침](../../guides/mobile/120-swiftui-refactoring.md)과 함께 사용합니다.

## 요구 사항

- 공통: Python 3.11 이상
- Android(Compose): JDK 21과 Gradle 캐시의 `kotlin-compiler-embeddable` JAR(또는 `--kotlin-classpath` 직접 지정)
- iOS(SwiftUI): `python3 -m pip install -r tools/ui-dfs/requirements.txt`

## 설정 파일

프로젝트 저장소에 JSON 설정 파일을 두고 분석 대상 디렉터리와 진입점(`roots`)을 지정합니다. 전체 예시는 [config.example.json](config.example.json)에 있습니다.

```json
{
  "android": {
    "directories": ["app-android", "core", "feature"],
    "sourceMarkers": ["/src/main/kotlin/"],
    "roots": ["HomeRoute", "DetailRoute"],
    "bridgeFunctions": []
  },
  "ios": {
    "directories": ["app-ios/MyApp", "app-ios/MyWidget"],
    "roots": ["MyApp", "HomeScreen"]
  }
}
```

| 필드 | 설명 |
| --- | --- |
| `android.directories` | Compose Kotlin 소스를 탐색할 저장소 기준 디렉터리 목록 |
| `android.sourceMarkers` | 소스 파일 경로에 포함되어야 하는 경로 조각 목록 |
| `android.roots` | Android DFS 시작점 컴포저블 또는 함수 이름 목록 |
| `android.bridgeFunctions` | `@Composable`이 아니더라도 진입 브릿지로 색인할 추가 함수 이름 목록 |
| `ios.directories` | SwiftUI 소스를 탐색할 저장소 기준 디렉터리 목록 |
| `ios.roots` | iOS DFS 시작점 `App`, `View`, `WidgetBundle` 타입 이름 목록 |

## 실행

```sh
python3 canon/tools/ui-dfs/inspect-ui-dfs.py \
  --repo path/to/mobile-repo \
  --config path/to/ui-dfs.json \
  --output build/ui-dfs.html
```

특정 Git 커밋이나 브랜치를 작업 트리 변경 없이 분석하려면 `--ref`를 넘깁니다.

```sh
python3 canon/tools/ui-dfs/inspect-ui-dfs.py \
  --repo path/to/mobile-repo \
  --config path/to/ui-dfs.json \
  --ref origin/main \
  --platform both \
  --output build/ui-dfs.html
```
