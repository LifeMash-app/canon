"""Generate and verify multi-harness plugin trees under harness/canon/.

Run without flags to regenerate harness/canon/{antigravity,codex,claude-code}.
Run with --check to verify on-disk trees match rendered bytes and permissions.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "conventions"))
import canon as canon_mod

PLUGIN_DIR = ROOT / "plugin"
TEMPLATE_FILE = PLUGIN_DIR / "plugin.template.json"
LOGO_FILE = PLUGIN_DIR / "assets" / "logo.svg"
SKILLS_DIR = PLUGIN_DIR / "skills"
OUT_ROOT = ROOT / "harness" / "canon"

GITHUB_REPO = "https://github.com/LifeMash-app/canon"
TARGETS = ("antigravity", "codex", "claude-code")
COPIED_DIRS = (
    "principles",
    "conventions",
    "guides",
    "images",
    "tools/conventions",
    "tools/diagrams",
    "tools/ui-dfs",
)
COPIED_FILES = ("routing.json", "README.md", "LICENSE")
EXCLUDED_DIR_NAMES = {"__pycache__"}
EXCLUDED_FILE_NAMES = {".DS_Store"}
EXCLUDED_SUFFIXES = {".pyc"}

LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

HARNESS_README = """# Canon harness trees

This folder is generated from `principles/`, `conventions/`, `guides/`, `images/`, `routing.json`, `tools/`, `README.md`, `LICENSE`, and `plugin/`. Do not edit generated files by hand.

- `antigravity/` targets Antigravity (`agy plugin install ./harness/canon/antigravity`).
- `codex/` targets Codex via `.agents/plugins/marketplace.json`.
- `claude-code/` targets Claude Code via `.claude-plugin/marketplace.json`.

After editing sources, run `python3 tools/plugin/generate_harness_trees.py` from the repository root and commit the result.
"""


class GenerationError(Exception):
    """Raised when plugin source or generated tree validation fails."""


@dataclass(frozen=True)
class RenderedFile:
    content: bytes
    executable: bool = False


def is_excluded(path: Path) -> bool:
    if any(part in EXCLUDED_DIR_NAMES for part in path.parts):
        return True
    if path.name in EXCLUDED_FILE_NAMES or path.suffix in EXCLUDED_SUFFIXES:
        return True
    return False


def format_json(data: object) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def load_template(repo_root: Path) -> dict[str, object]:
    template_path = repo_root / "plugin" / "plugin.template.json"
    if not template_path.exists():
        raise GenerationError(f"Missing template: {template_path}")
    data = json.loads(template_path.read_text(encoding="utf-8"))
    for key in ("name", "version", "description", "author", "homepage", "repository", "license"):
        if not data.get(key):
            raise GenerationError(f"plugin.template.json missing required field: {key}")
    if "logo" in data:
        raise GenerationError("plugin.template.json must not declare logo; Antigravity sets logo separately")
    return data


def parse_frontmatter(markdown: str, location: str) -> dict[str, str]:
    match = FRONTMATTER_RE.match(markdown)
    if not match:
        raise GenerationError(f"{location}: missing YAML frontmatter")
    fields: dict[str, str] = {}
    for raw_line in match.group(1).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        fields[key.strip()] = value.strip().strip('"').strip("'")
    return fields


def validate_skill_files(skills_root: Path) -> None:
    if not skills_root.exists():
        raise GenerationError(f"Missing skills directory: {skills_root}")
    skill_dirs = sorted(p for p in skills_root.iterdir() if p.is_dir())
    if not skill_dirs:
        raise GenerationError(f"No skills found under {skills_root}")
    for skill_dir in skill_dirs:
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            raise GenerationError(f"Missing SKILL.md in {skill_dir}")
        fields = parse_frontmatter(skill_file.read_text(encoding="utf-8"), str(skill_file))
        name = fields.get("name", "")
        description = fields.get("description", "")
        if name != skill_dir.name:
            raise GenerationError(f"{skill_file}: frontmatter name '{name}' != directory '{skill_dir.name}'")
        if not SKILL_NAME_RE.fullmatch(name) or len(name) > 64:
            raise GenerationError(f"{skill_file}: invalid skill name '{name}'")
        if not description:
            raise GenerationError(f"{skill_file}: frontmatter description is empty")


def render_l0_rules(repo_root: Path) -> str:
    principles = canon_mod.read_principles(repo_root / "principles" / "README.md")
    lines = [
        "# Canon 공통 설계 원칙",
        "",
        "원칙의 원본과 적용 기준은 [Canon 공통 설계 원칙](../principles/README.md)에 있고, 작업 상황별 가이드 매핑은 [문서 라우팅 인덱스](../routing.json)와 [Canon 스킬](../skills/canon/SKILL.md)에 있습니다.",
        "",
    ]
    for principle in principles:
        lines.append(f"- **{principle.principle_id}** {principle.text}")
    lines.append("")
    markdown = "\n".join(lines)
    doc = canon_mod.Document(
        path="rules/AGENTS.md",
        group="규칙",
        title="Canon 공통 설계 원칙",
        markdown=markdown,
    )
    canon_mod.check_writing(doc)
    return markdown


def rewrite_out_of_tree_links(
    markdown: str,
    rel_file: str,
    included_paths: set[str],
    repo_root: Path,
) -> str:
    file_parent = PurePosixPath(rel_file).parent
    out_lines: list[str] = []
    in_fence = False
    for line in markdown.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        if in_fence:
            out_lines.append(line)
            continue

        def replace_link(match: re.Match[str]) -> str:
            href = match.group(1)
            if re.match(r"^[a-z]+:", href) or href.startswith("#"):
                return match.group(0)
            raw_path, sep, fragment = href.partition("#")
            if not raw_path:
                return match.group(0)
            resolved = os.path.normpath(str(file_parent / raw_path)).replace("\\", "/")
            if resolved.startswith("../") or resolved == "..":
                return match.group(0)
            is_dir_link = raw_path.endswith("/")
            in_tree = resolved in included_paths or (
                is_dir_link and any(p.startswith(resolved + "/") for p in included_paths)
            )
            if in_tree:
                return match.group(0)
            repo_target = repo_root / resolved
            if not repo_target.exists():
                return match.group(0)
            kind = "tree" if repo_target.is_dir() else "blob"
            url = f"{GITHUB_REPO}/{kind}/main/{resolved}"
            if sep:
                url = f"{url}#{fragment}"
            return f"]({url})"

        out_lines.append(LINK_RE.sub(replace_link, line))
    trailing = "\n" if markdown.endswith("\n") else ""
    return "\n".join(out_lines) + trailing


def collect_common_files(repo_root: Path) -> dict[str, RenderedFile]:
    files: dict[str, RenderedFile] = {}
    for rel_dir in COPIED_DIRS:
        src_dir = repo_root / rel_dir
        if not src_dir.exists():
            raise GenerationError(f"Missing source directory: {src_dir}")
        for path in sorted(src_dir.rglob("*")):
            if path.is_dir() or is_excluded(path):
                continue
            rel = path.relative_to(repo_root).as_posix()
            executable = bool(path.stat().st_mode & 0o111)
            files[rel] = RenderedFile(content=path.read_bytes(), executable=executable)
    for rel_file in COPIED_FILES:
        src_file = repo_root / rel_file
        if not src_file.exists():
            raise GenerationError(f"Missing source file: {src_file}")
        executable = bool(src_file.stat().st_mode & 0o111)
        files[rel_file] = RenderedFile(content=src_file.read_bytes(), executable=executable)
    skills_src = repo_root / "plugin" / "skills"
    validate_skill_files(skills_src)
    for path in sorted(skills_src.rglob("*")):
        if path.is_dir() or is_excluded(path):
            continue
        rel = (PurePosixPath("skills") / path.relative_to(skills_src).as_posix()).as_posix()
        executable = bool(path.stat().st_mode & 0o111)
        files[rel] = RenderedFile(content=path.read_bytes(), executable=executable)
    return files


def build_antigravity_manifest(template: dict[str, object]) -> dict[str, object]:
    return {
        "name": template["name"],
        "displayName": "Canon",
        "version": template["version"],
        "description": template["description"],
        "author": template["author"],
        "homepage": template["homepage"],
        "repository": template["repository"],
        "license": template["license"],
        "logo": "assets/logo.svg",
        "suggestedPrompts": [
            "/canon 이 작업에 맞는 Canon 원칙과 가이드를 찾아줘",
            "canon 모드 켜줘",
            "/canon 현재 변경의 상태 소유권과 실행 경계를 점검해줘",
        ],
    }


def build_antigravity_hooks() -> dict[str, object]:
    return {
        "canon-mode": {
            "SessionStart": [
                {
                    "type": "command",
                    "command": "python3 ./hooks/canon_mode.py",
                    "timeout": 5,
                }
            ],
            "PreInvocation": [
                {
                    "type": "command",
                    "command": "python3 ./hooks/canon_mode.py",
                    "timeout": 5,
                }
            ],
        }
    }


def build_codex_manifest(template: dict[str, object]) -> dict[str, object]:
    return {
        "name": template["name"],
        "version": template["version"],
        "description": template["description"],
        "author": template["author"],
        "homepage": template["homepage"],
        "repository": template["repository"],
        "license": template["license"],
        "skills": "./skills/",
        "hooks": "./hooks/hooks.json",
        "interface": {
            "displayName": "Canon",
            "shortDescription": "Engineering principles (L0), routing (L1), and stack guides (L2)",
            "developerName": "LifeMash",
            "category": "Developer Tools",
            "defaultPrompt": ["Use $canon:canon to load relevant principles and guides for this task."],
        },
    }


def validate_rendered_tree(target: str, tree: dict[str, RenderedFile]) -> None:
    if target == "codex" and "plugin.json" in tree:
        raise GenerationError("harness/canon/codex/plugin.json is forbidden because Codex skips hooks when root plugin.json exists")
    included = set(tree.keys())
    for rel, rendered in sorted(tree.items()):
        if not rel.endswith(".md"):
            continue
        markdown = rendered.content.decode("utf-8")
        file_parent = PurePosixPath(rel).parent
        in_fence = False
        for line_no, line in enumerate(markdown.splitlines(), start=1):
            if line.lstrip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            searchable = canon_mod.INLINE_CODE.sub("", line)
            for match in LINK_RE.finditer(searchable):
                href = match.group(1)
                if re.match(r"^[a-z]+:", href) or href.startswith("#"):
                    continue
                raw_path, _, _ = href.partition("#")
                if not raw_path:
                    continue
                resolved = os.path.normpath(str(file_parent / raw_path)).replace("\\", "/")
                if resolved.startswith("../") or resolved == "..":
                    raise GenerationError(f"{target}/{rel}:{line_no}: link escapes plugin root: {raw_path}")
                is_dir_link = raw_path.endswith("/")
                exists = resolved in included or (
                    is_dir_link and any(p.startswith(resolved + "/") for p in included)
                )
                if not exists:
                    raise GenerationError(f"{target}/{rel}:{line_no}: broken relative link: {raw_path}")


def validate_marketplaces(repo_root: Path, template: dict[str, object]) -> None:
    codex_mkt_path = repo_root / ".agents" / "plugins" / "marketplace.json"
    if not codex_mkt_path.exists():
        raise GenerationError(f"Missing Codex marketplace: {codex_mkt_path}")
    codex_mkt = json.loads(codex_mkt_path.read_text(encoding="utf-8"))
    codex_entries = [p for p in codex_mkt.get("plugins", []) if p.get("name") == template["name"]]
    if len(codex_entries) != 1:
        raise GenerationError(".agents/plugins/marketplace.json must declare exactly one canon entry")
    if codex_entries[0].get("source", {}).get("path") != "./harness/canon/codex":
        raise GenerationError(".agents/plugins/marketplace.json canon source.path must be ./harness/canon/codex")

    claude_mkt_path = repo_root / ".claude-plugin" / "marketplace.json"
    if not claude_mkt_path.exists():
        raise GenerationError(f"Missing Claude marketplace: {claude_mkt_path}")
    claude_mkt = json.loads(claude_mkt_path.read_text(encoding="utf-8"))
    if not isinstance(claude_mkt.get("description"), str) or not claude_mkt["description"].strip():
        raise GenerationError(".claude-plugin/marketplace.json requires a non-empty top-level description")
    claude_entries = [p for p in claude_mkt.get("plugins", []) if p.get("name") == template["name"]]
    if len(claude_entries) != 1:
        raise GenerationError(".claude-plugin/marketplace.json must declare exactly one canon entry")
    if claude_entries[0].get("source") != "./harness/canon/claude-code":
        raise GenerationError(".claude-plugin/marketplace.json canon source must be ./harness/canon/claude-code")


def render_all(repo_root: Path = ROOT) -> dict[str, RenderedFile]:
    template = load_template(repo_root)
    validate_marketplaces(repo_root, template)
    common = collect_common_files(repo_root)
    l0_rules = render_l0_rules(repo_root)
    logo_path = repo_root / "plugin" / "assets" / "logo.svg"
    if not logo_path.exists():
        raise GenerationError(f"Missing logo asset: {logo_path}")
    logo_bytes = logo_path.read_bytes()

    hook_script_path = repo_root / "plugin" / "hooks" / "canon_mode.py"
    codex_hooks_path = repo_root / "plugin" / "hooks" / "hooks.json"
    if not hook_script_path.exists():
        raise GenerationError(f"Missing hook script: {hook_script_path}")
    if not codex_hooks_path.exists():
        raise GenerationError(f"Missing Codex hooks manifest: {codex_hooks_path}")
    hook_script_bytes = hook_script_path.read_bytes()
    codex_hooks_bytes = codex_hooks_path.read_bytes()

    output: dict[str, RenderedFile] = {"README.md": RenderedFile(HARNESS_README.encode("utf-8"))}

    for target in TARGETS:
        tree: dict[str, RenderedFile] = dict(common)
        if target == "antigravity":
            tree["assets/logo.svg"] = RenderedFile(logo_bytes)
            tree["rules/AGENTS.md"] = RenderedFile(l0_rules.encode("utf-8"))
            tree["hooks/canon_mode.py"] = RenderedFile(hook_script_bytes, executable=True)
            tree["hooks.json"] = RenderedFile(format_json(build_antigravity_hooks()))
            tree["plugin.json"] = RenderedFile(format_json(build_antigravity_manifest(template)))
        elif target == "codex":
            tree[".codex-plugin/plugin.json"] = RenderedFile(format_json(build_codex_manifest(template)))
            tree["hooks/canon_mode.py"] = RenderedFile(hook_script_bytes, executable=True)
            tree["hooks/hooks.json"] = RenderedFile(codex_hooks_bytes)
            tree["skills/canon/agents/openai.yaml"] = RenderedFile(
                b"policy:\n  allow_implicit_invocation: false\n"
            )
        elif target == "claude-code":
            tree["plugin.json"] = RenderedFile(format_json(template))
            tree[".claude-plugin/plugin.json"] = RenderedFile(format_json(template))

        included = set(tree.keys())
        for rel, rendered in list(tree.items()):
            if rel.endswith(".md"):
                rewritten = rewrite_out_of_tree_links(
                    rendered.content.decode("utf-8"),
                    rel,
                    included,
                    repo_root,
                )
                tree[rel] = RenderedFile(rewritten.encode("utf-8"), rendered.executable)

        validate_rendered_tree(target, tree)
        for rel, rendered in tree.items():
            output[f"{target}/{rel}"] = rendered

    return output


def read_on_disk(out_root: Path) -> dict[str, RenderedFile]:
    if not out_root.exists():
        return {}
    found: dict[str, RenderedFile] = {}
    for path in sorted(out_root.rglob("*")):
        if path.is_dir() or is_excluded(path):
            continue
        rel = path.relative_to(out_root).as_posix()
        executable = bool(path.stat().st_mode & 0o111)
        found[rel] = RenderedFile(content=path.read_bytes(), executable=executable)
    return found


def check_trees(repo_root: Path = ROOT) -> list[str]:
    expected = render_all(repo_root)
    out_root = repo_root / "harness" / "canon"
    actual = read_on_disk(out_root)
    drifts: list[str] = []
    if "codex/plugin.json" in actual:
        drifts.append("harness/canon/codex/plugin.json: forbidden root plugin.json exists")
    for rel in sorted(set(expected) | set(actual)):
        if rel not in actual:
            drifts.append(f"harness/canon/{rel}: missing")
        elif rel not in expected:
            drifts.append(f"harness/canon/{rel}: unexpected file")
        elif actual[rel].content != expected[rel].content:
            drifts.append(f"harness/canon/{rel}: content drift")
        elif actual[rel].executable != expected[rel].executable:
            drifts.append(f"harness/canon/{rel}: mode drift")
    return drifts


def write_trees(repo_root: Path = ROOT) -> None:
    expected = render_all(repo_root)
    out_root = repo_root / "harness" / "canon"
    if out_root.exists():
        shutil.rmtree(out_root)
    for rel, rendered in sorted(expected.items()):
        dest = out_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(rendered.content)
        dest.chmod(0o755 if rendered.executable else 0o644)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate or verify harness/canon/ plugin trees.")
    parser.add_argument("--check", action="store_true", help="Check for drift without writing.")
    args = parser.parse_args(argv)
    try:
        if args.check:
            drifts = check_trees(ROOT)
            if drifts:
                for line in drifts[:20]:
                    print(line, file=sys.stderr)
                if len(drifts) > 20:
                    print(f"... and {len(drifts) - 20} more", file=sys.stderr)
                return 1
            print(f"{len(TARGETS)} harness trees verified ({', '.join(TARGETS)})")
            return 0
        write_trees(ROOT)
        print(f"Generated {len(TARGETS)} harness trees ({', '.join(TARGETS)})")
        return 0
    except (GenerationError, canon_mod.ConventionError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
