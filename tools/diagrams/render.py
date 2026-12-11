#!/usr/bin/env python3
"""Render standalone diagram HTML sources into 2x PNG or animated GIF assets.

Usage:
    python3 tools/diagrams/render.py --check-pairs
    python3 tools/diagrams/render.py --all
    python3 tools/diagrams/render.py images/canon-three-tier-architecture.html
    python3 tools/diagrams/render.py guides/mobile/images/swiftui-dfs-refactoring-loop.html
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_HEIGHT_RE = re.compile(r'data-height="(\d+)"')
DATA_STEPS_RE = re.compile(r'data-steps="(\d+)"')
DATA_DURATIONS_RE = re.compile(r'data-step-durations="([0-9.,\s]+)"')

DEFAULT_WIDTH = 1200
DEFAULT_HEIGHT = 720
DEFAULT_PNG_SCALE = 2
DEFAULT_GIF_SCALE = 1.5
DEFAULT_STEP_DURATION = 2.2
RENDERED_SUFFIXES = (".png", ".gif")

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
    """Verify every rendered diagram (PNG or GIF) has a sibling HTML source and vice versa."""
    errors: list[str] = []
    matched_html: list[Path] = []
    for directory in diagram_dirs(root):
        html_stems = {p.stem: p for p in sorted(directory.glob("*.html"))}
        rendered_by_stem: dict[str, list[Path]] = {}
        for suffix in RENDERED_SUFFIXES:
            for asset in sorted(directory.glob(f"*{suffix}")):
                rendered_by_stem.setdefault(asset.stem, []).append(asset)

        for stem, assets in sorted(rendered_by_stem.items()):
            if stem not in html_stems:
                for asset in assets:
                    rel = asset.relative_to(root).as_posix()
                    errors.append(
                        f"{rel}: 대응하는 원본 HTML 파일({asset.with_suffix('.html').name})이 없습니다."
                    )
        for stem, html_path in html_stems.items():
            if stem not in rendered_by_stem:
                rel = html_path.relative_to(root).as_posix()
                errors.append(
                    f"{rel}: 렌더링된 이미지 파일({stem}.png 또는 {stem}.gif)이 없습니다."
                )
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


def find_ffmpeg(explicit: str | None = None) -> str:
    """Resolve an ffmpeg executable path for animated GIF assembly."""
    for candidate in (explicit, os.environ.get("FFMPEG_BIN"), "/opt/homebrew/bin/ffmpeg", "ffmpeg"):
        if not candidate:
            continue
        path = Path(candidate)
        if path.is_file():
            return str(path)
        resolved = shutil.which(candidate)
        if resolved:
            return resolved
    raise FileNotFoundError("GIF 인코딩에 필요한 ffmpeg를 찾지 못했습니다.")


def parse_canvas_height(dom: str, default: int = DEFAULT_HEIGHT) -> int:
    """Extract measured .canvas height from dumped DOM."""
    match = DATA_HEIGHT_RE.search(dom)
    return int(match.group(1)) if match else default


def parse_animation_spec(html_text: str) -> tuple[int, list[float]] | None:
    """Read optional data-steps and data-step-durations attributes from HTML source."""
    steps_match = DATA_STEPS_RE.search(html_text)
    if not steps_match:
        return None
    step_count = int(steps_match.group(1))
    if step_count <= 1:
        return None
    durations: list[float] = [DEFAULT_STEP_DURATION] * step_count
    dur_match = DATA_DURATIONS_RE.search(html_text)
    if dur_match:
        parsed = [float(part.strip()) for part in dur_match.group(1).split(",") if part.strip()]
        if len(parsed) == step_count:
            durations = parsed
    return step_count, durations


def screenshot_uri(
    chrome_bin: str,
    uri: str,
    out_png: Path,
    width: int,
    height: int,
    scale: float,
) -> None:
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


def measure_height(chrome_bin: str, uri: str, width: int) -> int:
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
    return parse_canvas_height(dom)


def render_static_png(
    resolved_html: Path,
    chrome_bin: str,
    width: int,
    scale: float,
) -> Path:
    out_png = resolved_html.with_suffix(".png")
    uri = resolved_html.as_uri()
    height = measure_height(chrome_bin, uri, width)
    screenshot_uri(chrome_bin, uri, out_png, width=width, height=height, scale=scale)
    rel = out_png.relative_to(ROOT).as_posix() if out_png.is_relative_to(ROOT) else str(out_png)
    print(f"Rendered {rel} ({width}x{height}@{scale:g}x, {out_png.stat().st_size} bytes)")
    return out_png


def render_animated_gif(
    resolved_html: Path,
    step_count: int,
    durations: list[float],
    chrome_bin: str,
    ffmpeg_bin: str,
    width: int,
    scale: float,
) -> Path:
    out_gif = resolved_html.with_suffix(".gif")
    base_uri = resolved_html.as_uri()
    height = measure_height(chrome_bin, f"{base_uri}?static=1&step=0", width)

    with tempfile.TemporaryDirectory(prefix="canon-gif-") as tmp:
        tmp_dir = Path(tmp)
        concat_lines: list[str] = []
        last_frame: Path | None = None
        for idx in range(step_count):
            frame_png = tmp_dir / f"frame_{idx:02d}.png"
            screenshot_uri(
                chrome_bin,
                f"{base_uri}?static=1&step={idx}",
                frame_png,
                width=width,
                height=height,
                scale=scale,
            )
            concat_lines.append(f"file '{frame_png.as_posix()}'")
            concat_lines.append(f"duration {durations[idx]:.2f}")
            last_frame = frame_png
        # ffmpeg concat demuxer requires repeating the final file without duration
        assert last_frame is not None
        concat_lines.append(f"file '{last_frame.as_posix()}'")

        concat_file = tmp_dir / "frames.txt"
        concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")
        palette_png = tmp_dir / "palette.png"

        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file),
                "-vf", "palettegen=stats_mode=full:max_colors=256",
                str(palette_png),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                ffmpeg_bin,
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(concat_file),
                "-i", str(palette_png),
                "-lavfi", "paletteuse=dither=sierra2_4a",
                "-loop", "0",
                str(out_gif),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    rel = out_gif.relative_to(ROOT).as_posix() if out_gif.is_relative_to(ROOT) else str(out_gif)
    print(f"Rendered {rel} ({step_count} steps, {width}x{height}@{scale:g}x, {out_gif.stat().st_size} bytes)")
    return out_gif


def render_html(
    html_path: Path,
    chrome_bin: str,
    ffmpeg_bin: str | None = None,
    width: int = DEFAULT_WIDTH,
    scale: float | None = None,
) -> Path:
    """Render one standalone diagram HTML file into its sibling PNG or animated GIF."""
    resolved_html = html_path.resolve()
    if not resolved_html.is_file():
        raise FileNotFoundError(f"HTML 파일을 찾지 못했습니다: {html_path}")
    anim_spec = parse_animation_spec(resolved_html.read_text(encoding="utf-8"))
    if anim_spec is not None:
        step_count, durations = anim_spec
        resolved_ffmpeg = find_ffmpeg(ffmpeg_bin)
        return render_animated_gif(
            resolved_html,
            step_count=step_count,
            durations=durations,
            chrome_bin=chrome_bin,
            ffmpeg_bin=resolved_ffmpeg,
            width=width,
            scale=scale if scale is not None else DEFAULT_GIF_SCALE,
        )
    return render_static_png(
        resolved_html,
        chrome_bin=chrome_bin,
        width=width,
        scale=scale if scale is not None else DEFAULT_PNG_SCALE,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Canon 다이어그램 HTML 원본을 PNG 또는 애니메이션 GIF로 렌더링하고 1:1 쌍을 검사합니다.",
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
        help="모든 다이어그램 이미지(PNG, GIF)와 원본 HTML이 1:1로 짝을 이루는지 검사합니다",
    )
    parser.add_argument(
        "--chrome",
        default=None,
        help="사용할 Chrome 또는 Chromium 실행 파일 경로",
    )
    parser.add_argument(
        "--ffmpeg",
        default=None,
        help="애니메이션 GIF 생성에 사용할 ffmpeg 실행 파일 경로",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=DEFAULT_WIDTH,
        help=f"뷰포트 가로 픽셀 크기 (기본값: {DEFAULT_WIDTH})",
    )
    parser.add_argument(
        "--scale",
        type=float,
        default=None,
        help="디바이스 픽셀 배율 (기본값: PNG 2, GIF 1.5)",
    )
    args = parser.parse_args(argv)

    if args.check_pairs:
        matched, errors = check_pairs(ROOT)
        if errors:
            for error in errors:
                print(error, file=sys.stderr)
            return 1
        print(f"다이어그램 원본 짝 검사 통과 ({len(matched)}개 HTML/이미지 쌍)")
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
        render_html(
            html_path,
            chrome_bin=chrome_bin,
            ffmpeg_bin=args.ffmpeg,
            width=args.width,
            scale=args.scale,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
