"""정적 DFS의 순서, 호출 연결, 설정 파일 로딩을 검사합니다."""

import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).with_name("inspect-ui-dfs.py")
SPEC = importlib.util.spec_from_file_location("inspect_ui_dfs", SCRIPT)
dfs = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = dfs
SPEC.loader.exec_module(dfs)


class DfsTraceTest(unittest.TestCase):
    def test_소스_순서대로_자식을_방문하고_복귀_번호를_기록한다(self):
        # 준비: 호출 순서를 뒤섞은 선언 목록
        declarations = [
            dfs.Declaration("Root", "Root.swift", 1, [("Last", 9, 1), ("First", 3, 1)]),
            dfs.Declaration("First", "First.swift", 1, [("Leaf", 2, 1)]),
            dfs.Declaration("Leaf", "Leaf.swift", 1),
            dfs.Declaration("Last", "Last.swift", 1),
        ]

        # 실행: 호출 연결 뒤 DFS를 추적한다
        edges, outgoing = dfs.resolve_calls(declarations)
        visits = dfs.trace(0, edges, outgoing)

        # 검증: First -> Leaf -> Last 순서로 진입과 복귀 번호가 기록된다
        self.assertEqual(
            [(0, 1, 8), (1, 2, 5), (2, 3, 4), (3, 6, 7)],
            [(node, enter, leave) for node, _, _, enter, leave, _, _ in visits],
        )

    def test_공유_노드와_순환_호출은_최초_방문을_가리킨다(self):
        # 준비: 공유 노드와 순환이 포함된 그래프
        declarations = [
            dfs.Declaration("Root", "Root.kt", 1, [("A", 5, 1), ("B", 6, 1)]),
            dfs.Declaration("A", "A.kt", 1, [("Shared", 2, 1)]),
            dfs.Declaration("B", "B.kt", 1, [("Shared", 2, 1)]),
            dfs.Declaration("Shared", "Shared.kt", 1, [("A", 2, 1)]),
        ]

        # 실행: 호출 연결 뒤 DFS를 추적한다
        edges, outgoing = dfs.resolve_calls(declarations)
        visits = dfs.trace(0, edges, outgoing)

        # 검증: 순환과 공유 방문이 최초 방문 인덱스를 참조하고 복귀 번호는 비워 둔다
        self.assertEqual(["visit", "visit", "visit", "cycle", "visit", "shared"], [visit[-1] for visit in visits])
        self.assertEqual((1, 2), (visits[3][5], visits[5][5]))
        self.assertIsNone(visits[3][4])
        self.assertIsNone(visits[5][4])

    def test_같은_파일의_선언을_우선하고_모호한_참조는_미해결로_남긴다(self):
        # 준비: 동명 선언이 같은 파일과 다른 파일에 있는 목록
        declarations = [
            dfs.Declaration("Root", "Root.kt", 1, [("Local", 2, 5), ("Other", 3, 10)]),
            dfs.Declaration("Local", "Root.kt", 9),
            dfs.Declaration("Local", "Separate.kt", 1),
            dfs.Declaration("Other", "First.kt", 1),
            dfs.Declaration("Other", "Second.kt", 1),
        ]

        # 실행: 호출 연결 뒤 DFS를 추적한다
        edges, outgoing = dfs.resolve_calls(declarations)
        visits = dfs.trace(0, edges, outgoing)

        # 검증: 같은 파일 Local은 연결되고 모호한 Other는 unresolved로 남는다
        self.assertEqual([0, 1, None], [visit[0] for visit in visits])
        self.assertEqual("unresolved", visits[2][-1])
        self.assertEqual([0, None, 3, 10, "Other"], edges[visits[2][1]])

    def test_설정_파일에서_플랫폼별_디렉터리와_진입점을_읽는다(self):
        # 준비: 임시 설정 JSON 파일
        with tempfile.TemporaryDirectory(prefix="ui-dfs-cfg-") as tmp:
            config_file = Path(tmp) / "ui-dfs.json"
            config_file.write_text(
                json.dumps(
                    {
                        "android": {
                            "directories": ["app", "feature"],
                            "sourceMarkers": ["/src/main/kotlin/", "/src/commonMain/kotlin/"],
                            "roots": ["MainRoute"],
                            "bridgeFunctions": ["entryBridge"],
                        },
                        "ios": {
                            "directories": ["ios/App"],
                            "roots": ["MainApp"],
                        },
                    }
                ),
                encoding="utf-8",
            )

            # 실행: 설정 파일을 읽는다
            configs = dfs.load_config(config_file)

            # 검증: Android와 iOS 설정 필드가 정확히 파싱된다
            self.assertEqual(("app", "feature"), configs["android"].directories)
            self.assertEqual(("entryBridge",), configs["android"].bridge_functions)
            self.assertEqual(("ios/App",), configs["ios"].directories)
            self.assertEqual(("MainApp",), configs["ios"].roots)

    def test_HTML_리포트_렌더링은_데이터_슬롯을_치환한다(self):
        # 준비: 최소 리포트 데이터
        report = {
            "revision": "sample",
            "platforms": {
                "android": {
                    "nodes": [["Root", "Root.kt", 1]],
                    "edges": [],
                    "roots": [[0, [[0, None, None, 1, 2, None, "visit"]]]],
                    "errors": [],
                }
            },
        }

        # 실행: HTML을 생성한다
        html = dfs.render_report_html(report)

        # 검증: 자리표시자가 치환되고 노드 데이터가 들어 있다
        self.assertNotIn("<!-- DFS_DATA -->", html)
        self.assertIn('"Root.kt"', html)


if __name__ == "__main__":
    unittest.main()
