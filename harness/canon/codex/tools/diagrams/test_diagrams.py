"""Canon 다이어그램 원본 짝 검사와 높이·애니메이션 파싱 단위 테스트입니다."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from render import ROOT, check_pairs, parse_animation_spec, parse_canvas_height


class DiagramToolTest(unittest.TestCase):
    def test_저장소의_모든_다이어그램_이미지와_HTML이_일대일_짝을_이룬다(self) -> None:
        matched, errors = check_pairs(ROOT)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(matched), 12)

    def test_HTML_원본이_없는_PNG와_GIF를_오류로_잡는다(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            images = repo / "images"
            images.mkdir()
            (images / "orphan.png").write_bytes(b"png")
            (images / "orphan-anim.gif").write_bytes(b"gif")

            _, errors = check_pairs(repo)
            self.assertEqual(len(errors), 2)

    def test_이미지가_없는_HTML_원본을_오류로_잡는다(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            images = repo / "guides" / "backend" / "images"
            images.mkdir(parents=True)
            (images / "draft.html").write_text("<html></html>", encoding="utf-8")

            _, errors = check_pairs(repo)
            self.assertEqual(len(errors), 1)
            self.assertIn("draft.html", errors[0])

    def test_HTML과_GIF_쌍은_정상_짝으로_인정한다(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            images = repo / "guides" / "mobile" / "images"
            images.mkdir(parents=True)
            (images / "loop.html").write_text('<html data-steps="4"></html>', encoding="utf-8")
            (images / "loop.gif").write_bytes(b"GIF89a")

            matched, errors = check_pairs(repo)
            self.assertEqual(errors, [])
            self.assertEqual(len(matched), 1)

    def test_DOM에서_측정된_캔버스_높이와_애니메이션_단계를_읽는다(self) -> None:
        self.assertEqual(parse_canvas_height('<html lang="en" data-height="682">'), 682)
        self.assertEqual(parse_canvas_height("<html></html>", default=720), 720)
        self.assertIsNone(parse_animation_spec('<html lang="en"></html>'))
        self.assertEqual(
            parse_animation_spec('<html data-steps="3" data-step-durations="1.5, 2.0, 3.0">'),
            (3, [1.5, 2.0, 3.0]),
        )


if __name__ == "__main__":
    unittest.main()
