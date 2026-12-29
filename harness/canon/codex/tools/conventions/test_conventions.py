"""Canon 컨벤션 파서, 표기 검사, HTML 빌드, AGENTS.md 오버레이 동기화를 검사합니다."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

TOOLS_DIR = Path(__file__).resolve().parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import build as canon_build
import canon
import sync_agents


class CanonValidationTest(unittest.TestCase):
    def test_저장소_원본_문서와_기본_라우팅이_모든_형식_검사를_통과한다(self) -> None:
        # 준비와 실행: Canon 전체 문서를 읽고 검사한다
        documents, rules, principles, guides, routes = canon_build.validate_and_collect()

        # 검증: 핵심 계층 문서가 모두 읽히고 비어 있지 않다
        self.assertGreaterEqual(len(principles), 6)
        self.assertGreaterEqual(len(documents), 10)
        self.assertGreaterEqual(len(rules), 34)
        self.assertGreaterEqual(len(guides), 9)
        self.assertGreaterEqual(len(routes), 4)

    def test_표기_검사는_엠대시와_가운뎃점과_형광펜과_복문_표칸을_잡아낸다(self) -> None:
        # 준비: 위반 사례별 문서
        cases = [
            ("엠대시", "# 제목\n\n이 문장은 — 잘못된 기호를 씁니다.\n"),
            ("가운뎃점", "# 제목\n\nA·B는 금지 표기입니다.\n"),
            ("형광펜", "# 제목\n\n<mark>강조</mark>는 저장소 문서에 쓰지 않습니다.\n"),
            ("복문 표칸", "# 제목\n\n| 열 |\n| --- |\n| 첫 문장입니다. 둘째 문장입니다. |\n"),
        ]

        # 실행과 검증: 각 사례에서 ConventionError가 발생한다
        for label, markdown in cases:
            with self.subTest(label=label):
                doc = canon.Document(path="sample.md", group="테스트", title="제목", markdown=markdown)
                with self.assertRaises(canon.ConventionError):
                    canon.check_writing(doc)

    def test_외부_프로젝트_오버레이로_용어_사전과_전용_라우팅을_동기화한다(self) -> None:
        # 준비: 임시 작업 공간에 프로젝트 전용 terms.md, routing.json, AGENTS.md를 만든다
        with tempfile.TemporaryDirectory(prefix="canon-sync-test-") as tmp:
            workspace = Path(tmp)
            (workspace / "docs").mkdir()
            (workspace / "backend").mkdir()
            terms_file = workspace / "docs" / "terms.md"
            terms_file.write_text("# 코드 용어 사전\n\n프로젝트 전용 용어입니다.\n", encoding="utf-8")
            project_doc = workspace / "backend" / "API.md"
            project_doc.write_text("# 프로젝트 API 계약\n\n전용 계약입니다.\n", encoding="utf-8")
            agents_file = workspace / "backend" / "AGENTS.md"
            agents_file.write_text("# Backend 작업 지침\n\n고유 내용입니다.\n", encoding="utf-8")

            routing_file = workspace / "routing.json"
            routing_file.write_text(
                json.dumps(
                    {
                        "description": "테스트 프로젝트 라우팅입니다.",
                        "routes": [
                            {
                                "id": "project-backend",
                                "when": "서버 API와 트랜잭션을 바꿀 때",
                                "scopes": ["backend"],
                                "principles": ["P-01", "P-03"],
                                "docs": [
                                    {
                                        "title": "백엔드 아키텍처와 실행 경계",
                                        "path": "guides/backend/000-architecture.md",
                                        "scopes": ["backend"],
                                    },
                                    {
                                        "title": "프로젝트 API 계약",
                                        "path": "backend/API.md",
                                        "scopes": ["backend"],
                                    },
                                ],
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            targets_config = {
                "canonTitle": "Canon",
                "targets": [
                    {
                        "agents": "backend/AGENTS.md",
                        "scopes": ["전체", "코드", "backend"],
                        "routingScopes": ["backend"],
                        "termsDoc": "docs/terms.md",
                    }
                ],
            }

            # 실행: 동기화 후 --check와 동일한 검사를 실행한다
            changed = sync_agents.sync(workspace, targets_config, routing_file=routing_file)
            second_changed = sync_agents.sync(
                workspace,
                targets_config,
                routing_file=routing_file,
                check_only=True,
            )
            rendered = agents_file.read_text(encoding="utf-8")

            # 검증: 최초 1회 갱신되고 재검사에서는 차이가 없으며 프로젝트 terms.md와 API.md를 링크한다
            self.assertEqual(["backend/AGENTS.md"], changed)
            self.assertEqual([], second_changed)
            self.assertIn("고유 내용입니다.", rendered)
            self.assertIn("[코드 용어 사전](../docs/terms.md)", rendered)
            self.assertIn("[프로젝트 API 계약](API.md)", rendered)
            self.assertIn("P-01", rendered)

    def test_HTML_빌드는_제목과_오버레이_용어_사전을_반영한다(self) -> None:
        # 준비: 임시 출력 경로와 오버레이 용어 사전
        with tempfile.TemporaryDirectory(prefix="canon-build-test-") as tmp:
            out_path = Path(tmp) / "index.html"
            terms_file = Path(tmp) / "terms.md"
            terms_file.write_text("# 프로젝트 용어 사전\n\n전용 용어 본문입니다.\n", encoding="utf-8")

            # 실행: 오버레이를 넣어 HTML을 빌드한다
            canon_build.build(out_path, title="샘플 팀 컨벤션", overlay_terms=terms_file)
            html = out_path.read_text(encoding="utf-8")

            # 검증: 제목과 오버레이 용어 사전이 결과 HTML에 들어 있다
            self.assertIn("<title>샘플 팀 컨벤션</title>", html)
            self.assertIn("프로젝트 용어 사전", html)
            self.assertNotIn("__CONVENTIONS_DATA__", html)

    def test_동기화_검사는_AGENTS_수기_본문의_깨진_상대_링크를_잡아낸다(self) -> None:
        # 준비: 인라인 코드 예시와 실제 깨진 링크가 섞인 AGENTS.md를 만든다
        with tempfile.TemporaryDirectory(prefix="canon-link-test-") as tmp:
            workspace = Path(tmp)
            (workspace / "service").mkdir()
            agents_file = workspace / "service" / "AGENTS.md"
            agents_file.write_text(
                "# Service\n\n"
                "- 예시는 `[문서](docs/example-only.md)`처럼 적습니다.\n"
                "- 실제 깨진 링크: [없는 문서](docs/missing.md)\n",
                encoding="utf-8",
            )
            targets_config = {
                "canonTitle": "Canon",
                "targets": [
                    {
                        "agents": "service/AGENTS.md",
                        "scopes": ["전체"],
                        "routingScopes": [],
                        "includeConventions": False,
                    }
                ],
            }

            # 실행과 검증: 깨진 링크만 오류로 보고하고 인라인 코드 예시는 무시한다
            with self.assertRaises(canon.ConventionError) as context:
                sync_agents.sync(workspace, targets_config, check_only=True)
            self.assertIn("service/AGENTS.md:4: 없는 문서를 링크합니다: docs/missing.md", str(context.exception))
            self.assertNotIn("example-only.md", str(context.exception))

    def test_심볼릭_링크_작업공간에서도_canon_상대_경로를_유지한다(self) -> None:
        # 준비: 임시 작업 공간에 canon을 심볼릭 링크로 마운트하고 대상 AGENTS.md를 만든다
        with tempfile.TemporaryDirectory(prefix="canon-symlink-ws-") as tmp:
            workspace = Path(tmp)
            (workspace / canon.ROOT.name).symlink_to(canon.ROOT)
            (workspace / "service").mkdir()
            agents_file = workspace / "service" / "AGENTS.md"
            agents_file.write_text("# Service\n", encoding="utf-8")
            targets_config = {
                "canonTitle": "Canon",
                "targets": [
                    {
                        "agents": "service/AGENTS.md",
                        "scopes": ["전체"],
                        "routingScopes": [],
                        "includeConventions": True,
                    }
                ],
            }

            # 실행: 동기화 후 재검사한다
            sync_agents.sync(workspace, targets_config)
            second_changed = sync_agents.sync(workspace, targets_config, check_only=True)
            rendered = agents_file.read_text(encoding="utf-8")

            # 검증: 논리 작업 공간 기준의 상대 경로(../canon/...)로 생성되고 링크 검사를 통과한다
            self.assertEqual([], second_changed)
            self.assertIn(f"../{canon.ROOT.name}/principles/README.md", rendered)
            self.assertIn(f"../{canon.ROOT.name}/conventions/README.md", rendered)


if __name__ == "__main__":
    unittest.main()
