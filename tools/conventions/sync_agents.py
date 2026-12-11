#!/usr/bin/env python3
"""Canon 원칙, 라우팅, 컨벤션 규칙으로 대상 저장소 AGENTS.md의 생성 구간을 동기화합니다.

    python3 tools/conventions/sync_agents.py --self --check
    python3 tools/conventions/sync_agents.py --workspace . --targets path/to/targets.json --routing path/to/routing.json
    python3 tools/conventions/sync_agents.py --workspace . --targets path/to/targets.json --check --only AGENTS.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path, PurePosixPath

from canon import (
    DEFAULT_ROUTING_FILE,
    ROOT,
    SCOPES,
    ConventionError,
    Document,
    Principle,
    Route,
    Rule,
    check_writing,
    find_broken_internal_links,
    read_docs_index,
    read_documents,
    read_guides,
    read_principles,
    read_routing,
    read_rules,
    resolve_canon_root,
    resolve_doc_path,
    validate_scope_list,
)

PRINCIPLES_START = "<!-- principles:start -->"
PRINCIPLES_END = "<!-- principles:end -->"
START = "<!-- conventions:start -->"
END = "<!-- conventions:end -->"
MARKDOWN_LINK = re.compile(r"\]\(([^)\s]+)\)")


def relative_link(agents_path: Path, target: Path) -> str:
    return PurePosixPath(os.path.relpath(target, agents_path.parent)).as_posix()


def rewrite_links(
    text: str,
    source_file: Path,
    agents_path: Path,
    terms_override: Path | None = None,
) -> str:
    """규칙 문서 기준의 상대 링크를 대상 AGENTS.md 기준으로 바꿉니다."""
    def replace(match: re.Match[str]) -> str:
        href = match.group(1)
        if re.match(r"^[a-z]+:", href) or href.startswith("#"):
            return match.group(0)
        path, _, fragment = href.partition("#")
        target = Path(os.path.abspath(source_file.parent / path))
        if terms_override is not None and target.name == "terms.template.md":
            target = terms_override
        link = relative_link(agents_path, target)
        return f"]({link}{'#' + fragment if fragment else ''})"

    return MARKDOWN_LINK.sub(replace, text)


def render_principles_block(
    agents_path: Path,
    target_name: str,
    workspace: Path,
    scopes: set[str],
    routing_scopes: set[str],
    principles: list[Principle],
    routes: list[Route],
    canon_title: str = "Canon",
    canon_root: Path = ROOT,
) -> str:
    """한 AGENTS.md에 넣을 L0 공통 설계 원칙과 L1 작업별 필독 문서 표를 만듭니다."""
    principles_link = relative_link(agents_path, canon_root / "principles" / "README.md")
    docs_index_link = relative_link(agents_path, canon_root / "README.md")
    lines = [
        PRINCIPLES_START,
        "<!-- sync_agents.py가 principles와 routing.json에서 만듭니다. 이 구간을 직접 고치지 않습니다. -->",
        "## 공통 설계 원칙",
        "",
        f"- 원칙의 원본과 적용 기준은 [{canon_title} 공통 설계 원칙]({principles_link})에 있고, "
        f"3계층 문서 구조와 전체 목록은 [{canon_title} 문서 아키텍처]({docs_index_link})에 있습니다.",
    ]

    selected_principles = [
        principle for principle in principles if scopes.intersection(principle.scopes)
    ]
    if selected_principles:
        lines.append("")
        for principle in selected_principles:
            lines.append(f"- **{principle.principle_id}** {principle.text}")

    matched_routes = []
    if routing_scopes:
        for route in routes:
            if not routing_scopes.intersection(route.scopes):
                continue
            matching_docs = [
                doc for doc in route.docs if routing_scopes.intersection(doc.scopes)
            ]
            if matching_docs:
                matched_routes.append((route, matching_docs))

    if matched_routes:
        lines += [
            "",
            "### 작업별 필독 문서",
            "",
            "| 작업 상황 | 관련 원칙 | 읽을 문서 |",
            "| --- | --- | --- |",
        ]
        for route, matching_docs in matched_routes:
            principle_refs = ", ".join(route.principles)
            doc_links = ", ".join(
                f"[{doc.title}]({relative_link(agents_path, resolve_doc_path(doc.path, workspace=workspace, canon_root=canon_root))})"
                for doc in matching_docs
            )
            lines.append(f"| {route.when} | {principle_refs} | {doc_links} |")

    lines.append(PRINCIPLES_END)
    block = "\n".join(lines)
    check_writing(Document(path=target_name, group="principles", title="공통 설계 원칙", markdown=block))
    return block


def render_conventions_block(
    agents_path: Path,
    scopes: set[str],
    documents: list[Document],
    rules: list[Rule],
    canon_title: str = "Canon",
    terms_override: Path | None = None,
    writing_skill: tuple[str, Path] | None = None,
    canon_root: Path = ROOT,
) -> str:
    """한 AGENTS.md에 넣을 개발 컨벤션 절을 만듭니다."""
    conventions_dir = canon_root / "conventions"
    source_link = relative_link(agents_path, conventions_dir / "README.md")
    lines = [
        START,
        "<!-- sync_agents.py가 conventions/rules에서 만듭니다. 이 구간을 직접 고치지 않습니다. -->",
        "## 개발 컨벤션",
        "",
    ]
    if writing_skill is not None:
        skill_label, skill_path = writing_skill
        skill_link = relative_link(agents_path, skill_path)
        lines.append(f"- 저장소 문서, PR 본문, 이슈, 커밋 설명을 쓸 때 [{skill_label}]({skill_link})를 따릅니다.")
    lines.append(
        f"- 규칙의 원본과 절차는 [{canon_title} 개발 컨벤션]({source_link})에 있고, 리뷰에서는 규칙을 ID로 가리킵니다."
    )
    for document in documents:
        selected = [
            rule for rule in rules
            if rule.document.path == document.path and scopes.intersection(rule.scopes)
        ]
        if not selected:
            continue
        document_link = relative_link(agents_path, conventions_dir / document.path)
        lines += ["", f"### [{document.title}]({document_link})", ""]
        for rule in selected:
            text = rewrite_links(
                rule.text,
                conventions_dir / rule.document.path,
                agents_path,
                terms_override=terms_override,
            )
            check = "" if rule.check == "리뷰" else f" (검사: {rule.check})"
            lines.append(f"- **{rule.rule_id}** {text}{check}")
    lines.append(END)
    return "\n".join(lines)


def replace_block(text: str, start_marker: str, end_marker: str, block: str) -> tuple[str, bool]:
    has_start = start_marker in text
    has_end = end_marker in text
    if has_start != has_end:
        raise ConventionError(f"구간 표시가 짝이 맞지 않습니다: {start_marker}")
    if has_start:
        before, rest = text.split(start_marker, 1)
        _, after = rest.split(end_marker, 1)
        return before + block + after, True
    return text, False


def apply_blocks(current: str, principles_block: str, conventions_block: str | None) -> str:
    updated, replaced_principles = replace_block(current, PRINCIPLES_START, PRINCIPLES_END, principles_block)

    if conventions_block is not None:
        has_conv_start = START in updated
        has_conv_end = END in updated
        if has_conv_start != has_conv_end:
            raise ConventionError(f"구간 표시가 짝이 맞지 않습니다: {START}")
        if has_conv_start:
            if not replaced_principles:
                updated = updated.replace(START, f"{principles_block}\n\n{START}", 1)
            updated, _ = replace_block(updated, START, END, conventions_block)
            return updated
        if replaced_principles:
            return updated.rstrip("\n") + "\n\n" + conventions_block + "\n"
        return updated.rstrip("\n") + "\n\n" + principles_block + "\n\n" + conventions_block + "\n"

    if replaced_principles:
        return updated
    return updated.rstrip("\n") + "\n\n" + principles_block + "\n"


def select_targets(targets: list[dict], only_args: list[str]) -> list[dict]:
    if not only_args:
        return targets
    requested = [PurePosixPath(item).as_posix() for item in only_args]
    available = {target["agents"] for target in targets}
    missing = [item for item in requested if item not in available]
    if missing:
        raise ConventionError(f"targets 설정에 없는 대상입니다: {', '.join(missing)}")
    requested_set = set(requested)
    return [target for target in targets if target["agents"] in requested_set]


def sync(
    workspace: Path,
    targets_config: dict,
    routing_file: Path = DEFAULT_ROUTING_FILE,
    only: list[str] | None = None,
    check_only: bool = False,
) -> list[str]:
    documents = read_documents()
    rules = read_rules(documents)
    principles = read_principles()
    read_docs_index()
    read_guides()
    canon_root = resolve_canon_root(workspace)
    routes = read_routing(principles, routing_file=routing_file, workspace=workspace, canon_root=canon_root)

    known_routing_scopes = {scope for route in routes for scope in route.scopes}
    canon_title = targets_config.get("canonTitle", "Canon")
    raw_targets = targets_config.get("targets")
    if not isinstance(raw_targets, list) or not raw_targets:
        raise ConventionError("targets 배열이 비어 있습니다")
    targets = select_targets(raw_targets, only or [])

    changed: list[str] = []
    broken_links: list[str] = []
    for target in targets:
        target_name = target["agents"]
        target_scopes = set(target["scopes"])
        unknown_scopes = [scope for scope in target_scopes if scope not in SCOPES]
        if unknown_scopes:
            raise ConventionError(f"{target_name}: 알 수 없는 scopes {unknown_scopes}")

        routing_scopes = set(validate_scope_list(target.get("routingScopes", []), target_name, allow_empty=True))
        unknown_routing = [scope for scope in routing_scopes if scope not in known_routing_scopes]
        if unknown_routing:
            raise ConventionError(f"{target_name}: routing.json에 없는 routingScopes {unknown_routing}")

        agents_path = Path(os.path.abspath(workspace / target_name))
        if not agents_path.exists():
            raise ConventionError(f"AGENTS.md가 없습니다: {agents_path}")
        current = agents_path.read_text(encoding="utf-8")

        terms_override: Path | None = None
        if target.get("termsDoc"):
            terms_override = Path(os.path.abspath(workspace / target["termsDoc"]))
            if not terms_override.exists():
                raise ConventionError(f"{target_name}: termsDoc 파일이 없습니다: {terms_override}")

        writing_skill: tuple[str, Path] | None = None
        raw_skill = target.get("writingSkill")
        if raw_skill is not None:
            skill_path = Path(os.path.abspath(workspace / raw_skill["path"]))
            if not skill_path.exists():
                raise ConventionError(f"{target_name}: writingSkill 파일이 없습니다: {skill_path}")
            writing_skill = (raw_skill["label"], skill_path)

        include_conventions = target.get("includeConventions", True)
        conventions_block: str | None = None
        if include_conventions:
            conventions_block = render_conventions_block(
                agents_path=agents_path,
                scopes=target_scopes,
                documents=documents,
                rules=rules,
                canon_title=canon_title,
                terms_override=terms_override,
                writing_skill=writing_skill,
                canon_root=canon_root,
            )

        principles_block = render_principles_block(
            agents_path=agents_path,
            target_name=target_name,
            workspace=workspace,
            scopes=target_scopes,
            routing_scopes=routing_scopes,
            principles=principles,
            routes=routes,
            canon_title=canon_title,
            canon_root=canon_root,
        )
        updated = apply_blocks(current, principles_block, conventions_block)
        if updated != current:
            changed.append(target_name)
            if not check_only:
                agents_path.write_text(updated, encoding="utf-8")
        text_to_verify = current if check_only else updated
        broken_links.extend(
            find_broken_internal_links(text_to_verify, agents_path, target_name, base_root=workspace)
        )
    if broken_links:
        raise ConventionError("깨진 문서 링크가 있습니다:\n  " + "\n  ".join(broken_links))
    return changed


def self_targets_config() -> dict:
    return {
        "canonTitle": "Canon",
        "targets": [
            {
                "agents": "AGENTS.md",
                "scopes": ["전체"],
                "routingScopes": ["backend", "mobile", "kotlin"],
                "includeConventions": True,
            }
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--targets", type=Path, help="대상 목록 JSON 파일 경로")
    parser.add_argument("--routing", type=Path, default=DEFAULT_ROUTING_FILE, help="routing.json 파일 경로")
    parser.add_argument("--workspace", type=Path, default=ROOT, help="대상 저장소가 들어 있는 작업 공간 루트")
    parser.add_argument("--self", action="store_true", help="Canon 저장소 자체의 AGENTS.md를 동기화합니다")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--only", action="append", default=[], help="동기화하거나 검사할 AGENTS.md 경로")
    arguments = parser.parse_args()

    try:
        if arguments.self:
            workspace = ROOT
            config = self_targets_config()
        elif arguments.targets is not None:
            workspace = arguments.workspace
            config = json.loads(arguments.targets.read_text(encoding="utf-8"))
        else:
            raise ConventionError("--self 또는 --targets <파일> 중 하나를 지정해야 합니다")
        changed = sync(
            workspace=workspace,
            targets_config=config,
            routing_file=arguments.routing,
            only=arguments.only,
            check_only=arguments.check,
        )
    except (ConventionError, OSError, json.JSONDecodeError) as error:
        raise SystemExit(str(error)) from error

    verb = "다른" if arguments.check else "고친"
    print(f"{verb} 파일 {len(changed)}개" + "".join(f"\n  {path}" for path in changed))
    if arguments.check and changed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
