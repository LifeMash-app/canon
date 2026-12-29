"""Canon의 원칙, 컨벤션, 가이드, 라우팅 문서를 읽고 형식을 검사합니다.

build.py(HTML과 검사)와 sync_agents.py(AGENTS.md 동기화)가 같은 파서와 검증 함수를 공유합니다.
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[2]
PRINCIPLES_FILE = ROOT / "principles" / "README.md"
CONVENTIONS_DIR = ROOT / "conventions"
GUIDES_DIR = ROOT / "guides"
DOCS_INDEX_FILE = ROOT / "README.md"
DEFAULT_ROUTING_FILE = ROOT / "routing.json"
INDEX = "README.md"

SCOPES = {"전체", "코드", "Kotlin", "Swift", "TypeScript", "backend", "mobile", "web", "라이브러리"}
PREFIXES = {
    "rules/naming.md": "N",
    "rules/testing.md": "T",
    "rules/writing.md": "W",
    "rules/static-analysis.md": "S",
    "rules/versioning.md": "V",
}
RULE_HEADER = ["ID", "규칙", "적용", "검사"]
PRINCIPLE_HEADER = ["ID", "원칙", "적용"]

LINK = re.compile(r"\]\(([^)#\s]+\.md)(#[^)\s]*)?\)")
GENERAL_LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
KEBAB_CASE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
INLINE_CODE = re.compile(r"`+[^`]*`+")
SENTENCE_END = re.compile(r"(?<=[^\d\s][.!?])\s+(?=\S)")
EXAMPLE_HEADERS = {"○", "✗"}


class ConventionError(Exception):
    """원본 문서나 설정이 형식에 맞지 않을 때 냅니다."""


@dataclass(frozen=True)
class Document:
    path: str
    group: str
    title: str
    markdown: str


@dataclass(frozen=True)
class Rule:
    rule_id: str
    text: str
    scopes: tuple[str, ...]
    check: str
    document: Document


@dataclass(frozen=True)
class Principle:
    principle_id: str
    text: str
    scopes: tuple[str, ...]


@dataclass(frozen=True)
class RouteDoc:
    title: str
    path: str
    scopes: tuple[str, ...]


@dataclass(frozen=True)
class Route:
    route_id: str
    when: str
    scopes: tuple[str, ...]
    principles: tuple[str, ...]
    docs: tuple[RouteDoc, ...]


def check_line_notation(line: str, location: str) -> None:
    """표기 규칙(엠대시, 가운뎃점, 형광펜 금지)을 검사합니다(W-04, W-07)."""
    text = INLINE_CODE.sub("", line)
    if "\u2014" in text or "\u00b7" in text:
        raise ConventionError(f"{location}: 엠대시나 가운뎃점이 있습니다(W-04)")
    if "<mark>" in text:
        raise ConventionError(f"{location}: 저장소 문서에 형광펜이 있습니다(W-07)")


def check_single_sentence(cell: str, location: str) -> None:
    """표 칸이나 단일 문장 항목에 두 문장 이상이 없는지 검사합니다(W-05)."""
    sentences = [part for part in SENTENCE_END.split(INLINE_CODE.sub("x", cell)) if part.strip()]
    if len(sentences) > 1:
        raise ConventionError(f"{location}: 표 칸에 두 문장 이상이 있습니다(W-05): {cell}")


def check_writing(document: Document) -> None:
    """표기(W-04, W-07)와 표 칸 단문(W-05) 규칙을 검사합니다."""
    in_fence = False
    header: list[str] = []
    for number, line in enumerate(document.markdown.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        location = f"{document.path}:{number}"
        check_line_notation(line, location)
        stripped = line.strip()
        if not stripped.startswith("|"):
            header = []
            continue
        cells = split_row(stripped)
        if not header:
            header = cells
            continue
        if set(cells) <= {"---", ":---", "---:", ":---:"} or EXAMPLE_HEADERS & set(header):
            continue
        for cell in cells:
            check_single_sentence(cell, location)


def find_broken_internal_links(
    markdown: str,
    file_path: Path,
    display_path: str,
    base_root: Path = ROOT,
) -> list[str]:
    """문서 안의 상대 경로 링크 중 없는 대상을 찾아 오류 메시지 목록으로 반환합니다."""
    errors: list[str] = []
    logical_base = Path(os.path.abspath(base_root))
    logical_parent = Path(os.path.abspath(file_path)).parent
    in_fence = False
    for number, line in enumerate(markdown.splitlines(), start=1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        searchable = INLINE_CODE.sub("", line)
        for match in GENERAL_LINK.finditer(searchable):
            href = match.group(1)
            if re.match(r"^[a-z]+:", href) or href.startswith("#"):
                continue
            raw_path, _, _ = href.partition("#")
            if not raw_path:
                continue
            target = Path(os.path.abspath(logical_parent / raw_path))
            try:
                target.relative_to(logical_base)
            except ValueError:
                continue
            if not target.exists():
                errors.append(f"{display_path}:{number}: 없는 문서를 링크합니다: {raw_path}")
    return errors


def check_internal_links(file_path: Path, display_path: str, base_root: Path = ROOT) -> None:
    """문서 안의 상대 경로 링크가 실제 파일을 가리키는지 검사합니다."""
    markdown = file_path.read_text(encoding="utf-8")
    errors = find_broken_internal_links(markdown, file_path, display_path, base_root=base_root)
    if errors:
        raise ConventionError(errors[0])


def resolve_canon_root(workspace: Path | None, canon_root: Path = ROOT) -> Path:
    """작업 공간 안에 canon이 마운트돼 있으면 논리 경로를 유지하고, 아니면 canon 원본 경로를 씁니다."""
    if workspace is not None:
        candidate = Path(os.path.abspath(workspace / canon_root.name))
        if candidate.exists() and os.path.samefile(candidate, canon_root):
            return candidate
    return Path(os.path.abspath(canon_root))


def read_markdown_document(file_path: Path, display_path: str, group: str) -> Document:
    if not file_path.exists():
        raise ConventionError(f"문서가 없습니다: {display_path}")
    markdown = file_path.read_text(encoding="utf-8")
    title_line = next((line for line in markdown.splitlines() if line.startswith("# ")), None)
    if title_line is None:
        raise ConventionError(f"{display_path}: 첫 제목(# )이 없습니다")
    return Document(path=display_path, group=group, title=title_line[2:].strip(), markdown=markdown)


def read_documents(conventions_dir: Path = CONVENTIONS_DIR) -> list[Document]:
    """conventions/README.md와 링크한 모든 문서를 링크 순서대로 반환합니다."""
    index_text = (conventions_dir / INDEX).read_text(encoding="utf-8")
    linked: list[tuple[str, str]] = []
    group = ""
    for line in index_text.splitlines():
        heading = HEADING.match(line)
        if heading and len(heading.group(1)) == 2:
            group = heading.group(2).strip()
            continue
        for match in LINK.finditer(line):
            path = PurePosixPath(match.group(1)).as_posix()
            if path.startswith("../") or path in (entry[1] for entry in linked):
                continue
            if not (conventions_dir / path).exists():
                raise ConventionError(f"conventions/README.md가 없는 문서를 링크합니다: {path}")
            linked.append((group, path))

    present = sorted(
        path.relative_to(conventions_dir).as_posix()
        for path in conventions_dir.rglob("*.md")
        if path.name != INDEX or path.parent != conventions_dir
    )
    unlinked = [path for path in present if path not in (entry[1] for entry in linked)]
    if unlinked:
        raise ConventionError(f"conventions/README.md가 링크하지 않은 문서가 있습니다: {', '.join(unlinked)}")

    documents = [read_markdown_document(conventions_dir / INDEX, INDEX, "개요")]
    documents.extend(
        read_markdown_document(conventions_dir / path, path, group_name)
        for group_name, path in linked
    )
    for document in documents:
        check_writing(document)
        check_internal_links(conventions_dir / document.path, f"conventions/{document.path}")
    return documents


def read_guides(guides_dir: Path = GUIDES_DIR) -> list[Document]:
    """guides/ 아래 모든 문서를 읽고 표기 규칙과 내부 링크를 검사합니다."""
    documents: list[Document] = []
    if not guides_dir.exists():
        return documents
    for file_path in sorted(guides_dir.rglob("*.md")):
        rel = file_path.relative_to(ROOT).as_posix()
        group = f"가이드/{file_path.parent.relative_to(guides_dir).as_posix()}"
        document = read_markdown_document(file_path, rel, group)
        check_writing(document)
        check_internal_links(file_path, rel)
        documents.append(document)
    return documents


def parse_markdown_table(
    markdown: str,
    section_heading: str,
    expected_header: list[str],
    display_path: str,
) -> list[list[str]]:
    lines = markdown.splitlines()
    try:
        start = lines.index(section_heading)
    except ValueError as error:
        raise ConventionError(f"{display_path}: '{section_heading}' 절이 없습니다") from error
    table = []
    for line in lines[start + 1:]:
        if line.startswith("## "):
            break
        if line.startswith("|"):
            table.append(split_row(line))
    if len(table) < 3 or table[0] != expected_header:
        raise ConventionError(
            f"{display_path}: 표의 머리글은 | {' | '.join(expected_header)} | 입니다"
        )
    return table[2:]


def read_rules(documents: list[Document]) -> list[Rule]:
    """규칙 문서의 '## 규칙' 표를 읽고 ID, 적용, 검사 값을 검사합니다."""
    rules: list[Rule] = []
    by_path = {document.path: document for document in documents}
    for path, prefix in PREFIXES.items():
        document = by_path.get(path)
        if document is None:
            raise ConventionError(f"규칙 문서가 conventions/README.md에 없습니다: {path}")
        rules.extend(parse_rule_table(document, prefix))
    seen: set[str] = set()
    for rule in rules:
        if rule.rule_id in seen:
            raise ConventionError(f"규칙 ID가 겹칩니다: {rule.rule_id}")
        seen.add(rule.rule_id)
    return rules


def parse_rule_table(document: Document, prefix: str) -> list[Rule]:
    rows = parse_markdown_table(document.markdown, "## 규칙", RULE_HEADER, document.path)
    rules = []
    for cells in rows:
        if len(cells) != len(RULE_HEADER):
            raise ConventionError(f"{document.path}: 열이 4개가 아닌 행이 있습니다: {cells}")
        rule_id, text, scope_text, check = cells
        if not re.fullmatch(rf"{prefix}-\d{{2}}", rule_id):
            raise ConventionError(f"{document.path}: ID는 {prefix}-<두 자리 번호>입니다: {rule_id}")
        scopes = tuple(scope.strip() for scope in scope_text.split(",") if scope.strip())
        unknown = [scope for scope in scopes if scope not in SCOPES]
        if not scopes or unknown:
            raise ConventionError(f"{document.path} {rule_id}: 알 수 없는 적용 값 {unknown}")
        if not text or not check:
            raise ConventionError(f"{document.path} {rule_id}: 규칙이나 검사 칸이 비어 있습니다")
        rules.append(Rule(rule_id=rule_id, text=text, scopes=scopes, check=check, document=document))
    return rules


def read_principles(principles_file: Path = PRINCIPLES_FILE) -> list[Principle]:
    """principles/README.md를 검사하고 '## 원칙' 표에서 P-xx 공리를 읽습니다."""
    display_path = "principles/README.md"
    document = read_markdown_document(principles_file, display_path, "원칙")
    check_writing(document)
    check_internal_links(principles_file, display_path)
    rows = parse_markdown_table(document.markdown, "## 원칙", PRINCIPLE_HEADER, display_path)

    principles: list[Principle] = []
    seen: set[str] = set()
    for cells in rows:
        if len(cells) != len(PRINCIPLE_HEADER):
            raise ConventionError(f"{display_path}: 열이 3개가 아닌 행이 있습니다: {cells}")
        principle_id, text, scope_text = cells
        if not re.fullmatch(r"P-\d{2}", principle_id):
            raise ConventionError(f"{display_path}: ID는 P-<두 자리 번호>입니다: {principle_id}")
        if principle_id in seen:
            raise ConventionError(f"{display_path}: 원칙 ID가 겹칩니다: {principle_id}")
        seen.add(principle_id)
        scopes = tuple(scope.strip() for scope in scope_text.split(",") if scope.strip())
        unknown = [scope for scope in scopes if scope not in SCOPES]
        if not scopes or unknown:
            raise ConventionError(f"{display_path} {principle_id}: 알 수 없는 적용 값 {unknown}")
        if not text:
            raise ConventionError(f"{display_path} {principle_id}: 원칙 칸이 비어 있습니다")
        principles.append(Principle(principle_id=principle_id, text=text, scopes=scopes))
    return principles


def read_docs_index(index_file: Path = DOCS_INDEX_FILE) -> Document:
    """저장소 루트 README.md의 표기와 내부 링크를 검사합니다."""
    document = read_markdown_document(index_file, "README.md", "아키텍처")
    check_writing(document)
    check_internal_links(index_file, "README.md")
    return document


def is_repo_present(workspace: Path, repo_name: str) -> bool:
    return (workspace / repo_name).exists()


def resolve_doc_path(doc_path: str, workspace: Path | None = None, canon_root: Path = ROOT) -> Path:
    """라우팅 문서 경로를 실제 파일 시스템 경로로 해석합니다.

    먼저 Canon 루트 기준 경로를 확인하고, 없으면 작업 공간 기준 경로를 사용합니다.
    """
    posix = PurePosixPath(doc_path)
    canon_candidate = canon_root / posix
    if canon_candidate.exists():
        return canon_candidate
    if workspace is not None:
        return workspace / posix
    return canon_candidate


def validate_scope_list(values: object, location: str, allow_empty: bool = False) -> tuple[str, ...]:
    if not isinstance(values, list) or not all(isinstance(item, str) and item.strip() for item in values):
        raise ConventionError(f"{location}: scopes는 비어 있지 않은 문자열 배열이어야 합니다")
    scopes = tuple(item.strip() for item in values)
    if not allow_empty and not scopes:
        raise ConventionError(f"{location}: scopes가 비어 있습니다")
    return scopes


def read_routing(
    principles: list[Principle],
    routing_file: Path = DEFAULT_ROUTING_FILE,
    workspace: Path | None = None,
    canon_root: Path = ROOT,
) -> list[Route]:
    """routing.json을 읽고 스키마, 원칙 ID, scope, 대상 파일 존재 여부를 검사합니다."""
    display_path = routing_file.name
    if not routing_file.exists():
        raise ConventionError(f"라우팅 파일이 없습니다: {routing_file}")
    try:
        data = json.loads(routing_file.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ConventionError(f"{display_path}: JSON 구문 오류입니다: {error}") from error

    if not isinstance(data, dict) or not isinstance(data.get("description"), str) or not data["description"].strip():
        raise ConventionError(f"{display_path}: description 문자열이 필요합니다")
    raw_routes = data.get("routes")
    if not isinstance(raw_routes, list) or not raw_routes:
        raise ConventionError(f"{display_path}: routes 배열이 비어 있습니다")

    principle_ids = {principle.principle_id for principle in principles}
    seen_ids: set[str] = set()
    routes: list[Route] = []

    for index, entry in enumerate(raw_routes):
        location = f"{display_path}#routes[{index}]"
        if not isinstance(entry, dict):
            raise ConventionError(f"{location}: route 항목은 객체여야 합니다")
        route_id = entry.get("id")
        if not isinstance(route_id, str) or not KEBAB_CASE.fullmatch(route_id):
            raise ConventionError(f"{location}: id는 kebab-case 문자열이어야 합니다: {route_id}")
        if route_id in seen_ids:
            raise ConventionError(f"{display_path}: route id가 겹칩니다: {route_id}")
        seen_ids.add(route_id)

        when = entry.get("when")
        if not isinstance(when, str) or not when.strip():
            raise ConventionError(f"{display_path} ({route_id}): when 조건이 비어 있습니다")
        check_line_notation(when, f"{display_path} ({route_id}.when)")
        check_single_sentence(when, f"{display_path} ({route_id}.when)")

        route_scopes = validate_scope_list(entry.get("scopes"), f"{display_path} ({route_id})")

        raw_principles = entry.get("principles")
        if not isinstance(raw_principles, list) or not raw_principles or not all(
            isinstance(item, str) for item in raw_principles
        ):
            raise ConventionError(f"{display_path} ({route_id}): principles는 비어 있지 않은 문자열 배열이어야 합니다")
        unknown_principles = [pid for pid in raw_principles if pid not in principle_ids]
        if unknown_principles:
            raise ConventionError(f"{display_path} ({route_id}): 없는 원칙 ID {unknown_principles}")

        raw_docs = entry.get("docs")
        if not isinstance(raw_docs, list) or not raw_docs:
            raise ConventionError(f"{display_path} ({route_id}): docs 배열이 비어 있습니다")

        docs: list[RouteDoc] = []
        for doc_index, doc_entry in enumerate(raw_docs):
            doc_loc = f"{display_path} ({route_id}.docs[{doc_index}])"
            if not isinstance(doc_entry, dict):
                raise ConventionError(f"{doc_loc}: 문서 항목은 객체여야 합니다")
            title = doc_entry.get("title")
            doc_path = doc_entry.get("path")
            if not isinstance(title, str) or not title.strip():
                raise ConventionError(f"{doc_loc}: title이 비어 있습니다")
            check_line_notation(title, f"{doc_loc}.title")
            check_single_sentence(title, f"{doc_loc}.title")

            if not isinstance(doc_path, str) or not doc_path.strip() or "\\" in doc_path:
                raise ConventionError(f"{doc_loc}: 올바른 상대 경로가 아닙니다: {doc_path}")
            posix = PurePosixPath(doc_path)
            if posix.is_absolute() or ".." in posix.parts or len(posix.parts) < 2:
                raise ConventionError(f"{doc_loc}: 상대 경로여야 합니다: {doc_path}")

            resolved = resolve_doc_path(posix.as_posix(), workspace=workspace, canon_root=canon_root)
            if workspace is None or is_repo_present(workspace, posix.parts[0]) or (canon_root / posix).exists():
                if not resolved.exists():
                    raise ConventionError(f"{doc_loc}: 대상 문서가 없습니다: {doc_path}")

            doc_scopes = validate_scope_list(doc_entry.get("scopes"), doc_loc)
            outside = [scope for scope in doc_scopes if scope not in route_scopes]
            if outside:
                raise ConventionError(f"{doc_loc}: 문서 scope {outside}가 route scopes에 없습니다")

            docs.append(RouteDoc(title=title, path=posix.as_posix(), scopes=doc_scopes))

        routes.append(
            Route(
                route_id=route_id,
                when=when,
                scopes=route_scopes,
                principles=tuple(raw_principles),
                docs=tuple(docs),
            )
        )
    return routes


def split_row(line: str) -> list[str]:
    """Markdown 표 한 줄을 칸으로 나눕니다. 백틱 안의 | 는 칸 구분으로 보지 않습니다."""
    cells, current, in_code = [], [], False
    for character in line.strip().strip("|"):
        if character == "`":
            in_code = not in_code
        if character == "|" and not in_code:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(character)
    cells.append("".join(current).strip())
    return cells
