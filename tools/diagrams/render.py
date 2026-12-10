#!/usr/bin/env python3
"""Render standalone diagram HTML sources into 2x PNG images using headless Chrome.

Usage:
    python3 tools/diagrams/render.py --check-pairs
    python3 tools/diagrams/render.py --all
    python3 tools/diagrams/render.py images/canon-three-tier-architecture.html
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_HEIGHT_RE = re.compile(r'data-height="(\d+)"')
DEFAULT_WIDTH = 1200
DEFAULT_HEIGHT = 720
DEFAULT_SCALE = 2

CHROME_CANDIDATES = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "google-chrome",
    "chromium",
    "chromium-browser",
    "chrome",
)


def diagram_dirs(root: Path = ROOT) -> list[Path]:
    """Return all canonical diagram image directories in the repository."""
    dirs: list[Path] = []
    top_images = root / "images"
    if top_images.is_dir():
        dirs.append(top_images)
    guides_dir = root / "guides"
    if guides_dir.is_dir():
        for candidate in sorted(guides_dir.glob("*/images")):
            if candidate.is_dir():
                dirs.append(candidate)
    return dirs


def discover_html_sources(root: Path = ROOT) -> list[Path]:
    """Discover all standalone diagram HTML files in canonical image directories."""
    sources: list[Path] = []
    for directory in diagram_dirs(root):
        sources.extend(sorted(directory.glob("*.html")))
    return sources


def check_pairs(root: Path = ROOT) -> tuple[list[Path], list[str]]:
    """Verify every PNG diagram has a sibling HTML source and vice versa."""
    errors: list[str] = []
    matched_html: list[Path] = []
    for directory in diagram_dirs(root):
        html_stems = {p.stem: p for p in sorted(directory.glob("*.html"))}
        png_stems = {p.stem: p for p in sorted(directory.glob("*.png"))}

        for stem, png_path in png_stems.items():
            if stem not in html_stems:
                rel = png_path.relative_to(root).as_posix()
                errors.append(f"{rel}: 대응하는 원본 HTML 파일({png_path.with_suffix('.html').name})이 없습니다.")
        for stem, html_path in html_stems.items():
            if stem not in png_stems:
                rel = html_path.relative_to(root).as_posix()
                errors.append(f"{rel}: 렌더링된 PNG 파일({html_path.with_suffix('.png').name})이 없습니다.")
            else:
                matched_html.append(html_path)
    return matched_html, errors


def find_chrome(explicit: str | None = None) -> str:
    """Resolve a headless Chrome/Chromium executable path."""
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    env_bin = os.environ.get("CHROME_BIN")
    if env_bin:
        candidates.append(env_bin)
    candidates.extend(CHROME_CANDIDATES)

    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return str(path)
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise FileNotFoundError(
        "Chrome 또는 Chromium 실행 파일을 찾지 못했습니다. --chrome 옵션이나 CHROME_BIN 환경변수를 지정하세요."
    )


def parse_canvas_height(dom: str, default: int = DEFAULT_HEIGHT) -> int:
    """Extract measured .canvas height from dumped DOM."""
    match = DATA_HEIGHT_RE.search(dom)
    return int(match.group(1)) if match else default


def render_html(
    html_path: Path,
    chrome_bin: str,
    width: int = DEFAULT_WIDTH,
    scale: int = DEFAULT_SCALE,
) -> Path:
    """Render one standalone diagram HTML file into its sibling PNG."""
    resolved_html = html_path.resolve()
    if not resolved_html.is_file():
        raise FileNotFoundError(f"HTML 파일을 찾지 못했습니다: {html_path}")
    out_png = resolved_html.with_suffix(".png")
    uri = resolved_html.as_uri()

    dom = subprocess.run(
        [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            f"--window-size={width},1600",
            "--dump-dom",
            uri,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    height = parse_canvas_height(dom)

    subprocess.run(
        [
            chrome_bin,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--force-device-scale-factor={scale}",
            f"--window-size={width},{height}",
            f"--screenshot={out_png}",
            uri,
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    rel = out_png.relative_to(ROOT).as_posix() if out_png.is_relative_to(ROOT) else str(out_png)
    print(f"Rendered {rel} ({width}x{height}@{scale}x, {out_png.stat().st_size} bytes)")
    return out_png


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Canon 다이어그램 HTML 원본을 2x PNG로 렌더링하고 1:1 쌍을 검사합니다.",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="렌더링할 HTML 파일 경로 (생략하고 --all을 넘기면 전체 다이어그램을 렌더링합니다)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="저장소의 모든 images/*.html과 guides/*/images/*.html을 렌더링합니다",
    )
    parser.add_argument(
        "--check-pairs",
        action="store_true",
        help="모든 다이어그램 PNG와 원본 HTML이 1:1로 짝을 이루는지 검사합니다",
    )
    parser.add_argument(
        "--chrome",
        default=None,
        help="사용할 Chrome 또는 Chromium 실행 파일 경로",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=DEFAULT_WIDTH,
        help=f"뷰포트 가로 픽셀 크기 (기본값: {DEFAULT_WIDTH})",
    )
    parser.add_argument(
        "--scale",
        type=int,
        default=DEFAULT_SCALE,
        help=f"디바이스 픽셀 배율 (기본값: {DEFAULT_SCALE})",
    )
    args = parser.parse_args(argv)

    if args.check_pairs:
        matched, errors = check_pairs(ROOT)
        if errors:
            for error in errors:
                print(error, file=sys.stderr)
            return 1
        print(f"다이어그램 원본 짝 검사 통과 ({len(matched)}개 HTML/PNG 쌍)")
        return 0

    targets: list[Path]
    if args.all:
        targets = discover_html_sources(ROOT)
    elif args.paths:
        targets = [Path(p) for p in args.paths]
    else:
        parser.print_help()
        return 1

    if not targets:
        print("렌더링할 HTML 파일을 찾지 못했습니다.", file=sys.stderr)
        return 1

    chrome_bin = find_chrome(args.chrome)
    for html_path in targets:
        render_html(html_path, chrome_bin=chrome_bin, width=args.width, scale=args.scale)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
