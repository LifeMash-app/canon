# Canon 다이어그램 렌더링 도구

**Canon 문서의 모든 아키텍처 다이어그램은 독립 실행 가능한 HTML 원본을 이미지(`.png` 또는 `.gif`)와 같은 디렉터리에 1:1로 함께 보관합니다.** 문구나 레이아웃을 수정할 때는 대응하는 `.html` 파일을 고친 뒤 `render.py`로 같은 이름의 `.png` 또는 애니메이션 `.gif`를 다시 생성합니다.

## 원본 위치와 짝 규칙

- 루트 다이어그램은 `images/<이름>.html`과 `images/<이름>.png`(또는 `.gif`)로 둡니다.
- 스택 가이드 다이어그램은 `guides/<스택>/images/<이름>.html`과 `guides/<스택>/images/<이름>.png`(또는 `.gif`)로 둡니다.
- 정적 다이어그램은 2x PNG로 렌더링하고, `<html data-steps="N" data-step-durations="...">` 속성을 가진 단계별 흐름 다이어그램은 각 단계를 캡처해 `ffmpeg`로 애니메이션 GIF를 생성합니다.
- 모든 `.html` 파일은 외부 CDN이나 별도 번들러 없이 브라우저에서 바로 열어 미리 보거나 단계별로 조작할 수 있는 독립 파일로 유지합니다.

## 실행 방법

```sh
# 특정 다이어그램 하나만 다시 렌더링 (정적 PNG 또는 애니메이션 GIF 자동 판별)
python3 tools/diagrams/render.py guides/mobile/images/swiftui-dfs-refactoring-loop.html

# 저장소의 모든 다이어그램을 한꺼번에 다시 렌더링
python3 tools/diagrams/render.py --all

# 모든 이미지(PNG, GIF)와 HTML이 1:1로 짝을 이루는지 검사 (Chrome과 ffmpeg 불필요, CI 실행 대상)
python3 tools/diagrams/render.py --check-pairs
```

Chrome 또는 `ffmpeg` 경로를 직접 지정해야 하면 `--chrome`, `--ffmpeg` 옵션이나 `CHROME_BIN`, `FFMPEG_BIN` 환경변수를 사용합니다.

## 테스트

```sh
python3 -m unittest discover -s tools/diagrams -v
```
