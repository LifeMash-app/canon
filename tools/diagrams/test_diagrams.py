"""Canon 다이어그램 원본 짝 검사와 높이 파싱 단위 테스트입니다."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from render import ROOT, check_pairs, parse_canvas_height


class DiagramToolTest(unittest.TestCase):
    def test_저장소의_모든_다이어그램_PNG와_HTML이_일대일_짝을_이룬다(self) -> None:
        matched, errors = check_pairs(ROOT)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(matched), 12)

    def test_HTML_원본이_없는_PNG를_오류로_잡는다(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            images = repo / "images"
            images.mkdir()
            (images / "orphan.png").write_bytes(b"png")

            _, errors = check_pairs(repo)
            self.assertEqual(len(errors), 1)
            self.assertIn("orphan.png", errors[0])

    def test_PNG가_없는_HTML_원본을_오류로_잡는다(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            images = repo / "guides" / "backend" / "images"
            images.mkdir(parents=True)
            (images / "draft.html").write_text("<html></html>", encoding="utf-8")

            _, errors = check_pairs(repo)
            self.assertEqual(len(errors), 1)
            self.assertIn("draft.html", errors[0])

    def test_DOM에서_측정된_캔버스_높이를_읽는다(self) -> None:
        self.assertEqual(parse_canvas_height('<html lang="en" data-height="682">'), 682)
        self.assertEqual(parse_canvas_height("<html></html>", default=720), 720)


if __name__ == "__main__":
    unittest.main()
