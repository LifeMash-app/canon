#!/usr/bin/env python3
"""Canon 문서를 검사하고 conventions Markdown으로 단일 HTML을 만듭니다.

    python3 tools/conventions/build.py --check             # 문서, 링크, 라우팅 형식만 검사
    python3 tools/conventions/build.py                     # build/conventions/index.html 생성
    python3 tools/conventions/build.py --out <경로>
    python3 tools/conventions/build.py --title "팀 개발 컨벤션" --overlay-terms <terms.md>
    python3 tools/conventions/build.py --watch
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from canon import (
    CONVENTIONS_DIR,
    DEFAULT_ROUTING_FILE,
    DOCS_INDEX_FILE,
    GUIDES_DIR,
    PRINCIPLES_FILE,
    ROOT,
    ConventionError,
    check_writing,
    read_docs_index,
    read_documents,
    read_guides,
    read_markdown_document,
    read_principles,
    read_routing,
    read_rules,
)

TOOL_DIR = Path(__file__).resolve().parent
TEMPLATE = TOOL_DIR / "template.html"
DEFAULT_OUT = ROOT / "build" / "conventions" / "index.html"


def read_repository_url() -> str:
    """conventions 밖을 가리키는 링크를 GitHub 주소로 바꾸려고 origin 주소를 읽습니다."""
    try:
        remote = subprocess.run(
            ["git", "-C", str(ROOT), "remote", "get-url", "origin"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""
    remote = re.sub(r"^git@github\.com:", "https://github.com/", remote)
    return re.sub(r"\.git$", "", remote)


def validate_and_collect(
    routing_file: Path = DEFAULT_ROUTING_FILE,
    workspace: Path | None = None,
    overlay_terms: Path | None = None,
):
    documents = read_documents()
    if overlay_terms is not None:
        terms_doc = read_markdown_document(overlay_terms, "rules/terms.md", "규칙")
        check_writing(terms_doc)
        documents = [
            terms_doc if doc.path == "rules/terms.template.md" else doc
            for doc in documents
        ]
    rules = read_rules(documents)
    principles = read_principles()
    read_docs_index()
    guides = read_guides()
    routes = read_routing(principles, routing_file=routing_file, workspace=workspace)
    return documents, rules, principles, guides, routes


def build(
    out_path: Path,
    title: str = "Canon 개발 컨벤션",
    routing_file: Path = DEFAULT_ROUTING_FILE,
    workspace: Path | None = None,
    overlay_terms: Path | None = None,
    check_only: bool = False,
) -> None:
    documents, rules, principles, guides, routes = validate_and_collect(
        routing_file=routing_file,
        workspace=workspace,
        overlay_terms=overlay_terms,
    )
    if check_only:
        print(
            f"검사 통과 (원칙 {len(principles)}개, 컨벤션 문서 {len(documents)}개, "
            f"규칙 {len(rules)}개, 가이드 {len(guides)}개, 라우트 {len(routes)}개)"
        )
        return

    payload = json.dumps(
        {
            "documents": [
                {"path": document.path, "group": document.group, "markdown": document.markdown}
                for document in documents
            ],
            "repositoryUrl": read_repository_url(),
            "sourceDir": CONVENTIONS_DIR.relative_to(ROOT).as_posix(),
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")
    html = (
        TEMPLATE.read_text(encoding="utf-8")
        .replace("__CANON_TITLE__", title)
        .replace("__CONVENTIONS_DATA__", payload)
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    print(f"{out_path} (문서 {len(documents)}개, 규칙 {len(rules)}개, 가이드 {len(guides)}개)")


def read_source_times(routing_file: Path) -> dict[Path, float]:
    sources = [
        *CONVENTIONS_DIR.rglob("*.md"),
        *GUIDES_DIR.rglob("*.md"),
        PRINCIPLES_FILE,
        DOCS_INDEX_FILE,
        routing_file,
        TEMPLATE,
    ]
    return {path: path.stat().st_mtime for path in sources if path.exists()}


def watch(out_path: Path, title: str, routing_file: Path, workspace: Path | None, overlay_terms: Path | None) -> None:
    previous: dict[Path, float] = {}
    while True:
        current = read_source_times(routing_file)
        if current != previous:
            try:
                build(out_path, title=title, routing_file=routing_file, workspace=workspace, overlay_terms=overlay_terms)
            except ConventionError as error:
                print(error, file=sys.stderr)
            previous = current
        time.sleep(1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--title", default="Canon 개발 컨벤션")
    parser.add_argument("--routing", type=Path, default=DEFAULT_ROUTING_FILE)
    parser.add_argument("--workspace", type=Path, default=None)
    parser.add_argument("--overlay-terms", type=Path, default=None)
    parser.add_argument("--check", action="store_true", help="HTML을 쓰지 않고 형식과 링크만 검사합니다")
    parser.add_argument("--watch", action="store_true")
    arguments = parser.parse_args()
    try:
        if arguments.watch:
            watch(arguments.out, arguments.title, arguments.routing, arguments.workspace, arguments.overlay_terms)
        else:
            build(
                arguments.out,
                title=arguments.title,
                routing_file=arguments.routing,
                workspace=arguments.workspace,
                overlay_terms=arguments.overlay_terms,
                check_only=arguments.check,
            )
    except ConventionError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
