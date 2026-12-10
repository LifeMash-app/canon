#!/usr/bin/env python3
"""Index Compose and SwiftUI calls and export an interactive DFS report."""

import argparse
from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import tomllib


ASSETS = Path(__file__).resolve().parent
SWIFT_VIEW_TYPES = {
    "App", "View", "ViewModifier", "Widget", "WidgetBundle",
    "UIViewRepresentable", "UIViewControllerRepresentable",
}
DEFAULT_ANDROID_SOURCE_MARKERS = ("/src/main/kotlin/",)


@dataclass(frozen=True)
class PlatformConfig:
    directories: tuple[str, ...]
    roots: tuple[str, ...]
    source_markers: tuple[str, ...] = DEFAULT_ANDROID_SOURCE_MARKERS
    bridge_functions: tuple[str, ...] = ()


@dataclass
class Declaration:
    name: str
    file: str
    line: int
    calls: list[tuple[str, int, int]] = field(default_factory=list)


def load_config(config_path: Path) -> dict[str, PlatformConfig]:
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Failed to read UI DFS config {config_path}: {error}") from error
    if not isinstance(raw, dict):
        raise ValueError(f"UI DFS config must be a JSON object: {config_path}")

    configs: dict[str, PlatformConfig] = {}
    for platform in ("android", "ios"):
        section = raw.get(platform)
        if section is None:
            continue
        if not isinstance(section, dict):
            raise ValueError(f"Config section '{platform}' must be an object.")
        directories = tuple(section.get("directories", ()))
        roots = tuple(section.get("roots", ()))
        source_markers = tuple(section.get("sourceMarkers", DEFAULT_ANDROID_SOURCE_MARKERS))
        bridge_functions = tuple(section.get("bridgeFunctions", ()))
        if not directories or not all(isinstance(item, str) and item.strip() for item in directories):
            raise ValueError(f"Config '{platform}.directories' must be a non-empty string list.")
        if not roots or not all(isinstance(item, str) and item.strip() for item in roots):
            raise ValueError(f"Config '{platform}.roots' must be a non-empty string list.")
        configs[platform] = PlatformConfig(
            directories=directories,
            roots=roots,
            source_markers=source_markers or DEFAULT_ANDROID_SOURCE_MARKERS,
            bridge_functions=bridge_functions,
        )
    if not configs:
        raise ValueError(f"Config {config_path} must define at least one of 'android' or 'ios'.")
    return configs


def git(repo: Path, *args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(repo), *args])


@contextmanager
def source_tree(repo: Path, ref: str | None, platforms: tuple[str, ...], configs: dict[str, PlatformConfig]):
    if not ref:
        try:
            short_head = git(repo, "rev-parse", "--short", "HEAD").decode().strip()
            label = f"작업 트리 ({short_head})"
        except subprocess.CalledProcessError:
            label = "작업 트리"
        yield repo, label
        return

    revision = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    with tempfile.TemporaryDirectory(prefix="ui-dfs-") as directory:
        root = Path(directory)
        archive = root / "source.tar"
        paths: list[str] = []
        for platform in platforms:
            for item in configs[platform].directories:
                top_dir = Path(item).parts[0] if Path(item).parts else item
                if top_dir not in paths:
                    paths.append(top_dir)
        if "android" in platforms and git(repo, "ls-tree", "--name-only", revision, "gradle").strip():
            paths.append("gradle")
        with archive.open("wb") as output:
            subprocess.run(["git", "-C", str(repo), "archive", revision, *paths], stdout=output, check=True)
        with tarfile.open(archive) as source:
            source.extractall(root, filter="data")
        yield root, revision


def kotlin_classpath(root: Path) -> str:
    catalog_path = root / "gradle/libs.versions.toml"
    if not catalog_path.is_file():
        catalog_path = root / "android/gradle/libs.versions.toml"
    if not catalog_path.is_file():
        raise ValueError(
            "Could not find gradle/libs.versions.toml. Provide Kotlin compiler jars with --kotlin-classpath."
        )
    catalog = tomllib.loads(catalog_path.read_text(encoding="utf-8"))
    version = catalog["versions"]["kotlin"]
    gradle = Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle"))
    cache = gradle / "caches/modules-2/files-2.1"
    coordinates = [
        ("org.jetbrains.kotlin", "kotlin-compiler-embeddable", version),
        ("org.jetbrains.kotlin", "kotlin-stdlib", version),
        ("org.jetbrains.kotlinx", "kotlinx-coroutines-core-jvm", "1.8.0"),
    ]
    jars = []
    for group, artifact, release in coordinates:
        directory = cache / group / artifact / release
        jar = next(iter(sorted(directory.glob(f"*/{artifact}-{release}.jar"))), None)
        if jar is None:
            raise ValueError(
                f"Gradle cache is missing {artifact}:{release}. "
                "Provide Kotlin compiler runtime jars with --kotlin-classpath."
            )
        jars.append(str(jar))
    return os.pathsep.join(jars)


def compose_index(root: Path, config: PlatformConfig, classpath: str | None):
    java_home = os.environ.get("JAVA_HOME")
    java = str(Path(java_home) / "bin/java") if java_home else "java"
    command = [
        java,
        "-cp",
        classpath or kotlin_classpath(root),
        str(ASSETS / "ComposeIndex.java"),
        str(root),
        "--dirs=" + ",".join(config.directories),
        "--source-markers=" + ",".join(config.source_markers),
    ]
    if config.bridge_functions:
        command.append("--bridges=" + ",".join(config.bridge_functions))

    parsed = subprocess.run(command, check=True, stdout=subprocess.PIPE, text=True)
    records, errors = [], []
    for row in parsed.stdout.splitlines():
        kind, *fields = row.split("\t")
        if kind == "DECL":
            file, name, line = fields
            records.append(Declaration(name, file, int(line)))
        elif kind == "CALL":
            name, line, column = fields
            records[-1].calls.append((name, int(line), int(column)))
        else:
            file, line = fields
            errors.append([file, int(line)])
    return records, errors


def nodes(node, boundary=None):
    yield node
    for child in node.named_children:
        if child.type != boundary:
            yield from nodes(child, boundary)


def node_text(node) -> str:
    return node.text.decode("utf-8") if node is not None else ""


def swift_callee(call):
    callee = call.named_children[0] if call.named_children else None
    while callee is not None:
        if callee.type in {"simple_identifier", "type_identifier"}:
            return node_text(callee), callee.start_point
        if callee.type == "navigation_expression":
            callee = callee.child_by_field_name("suffix")
        elif callee.type == "navigation_suffix":
            callee = callee.child_by_field_name("suffix")
        else:
            # 후행 클로저를 감싼 호출은 건너뜁니다. 내부 호출은 순회에서 별도로 찾습니다.
            break
    return None


def swift_index(root: Path, config: PlatformConfig):
    try:
        from tree_sitter import Language, Parser
        import tree_sitter_swift
    except ImportError as error:
        raise ValueError(
            "Install the Swift parser with python3 -m pip install -r tools/ui-dfs/requirements.txt."
        ) from error

    parser = Parser(Language(tree_sitter_swift.language()))
    files = sorted(
        path
        for directory in config.directories
        if (root / directory).is_dir()
        for path in (root / directory).rglob("*.swift")
    )
    records, errors = [], []
    for file in files:
        relative = file.relative_to(root).as_posix()
        syntax = parser.parse(file.read_bytes()).root_node
        errors.extend(
            [relative, node.start_point.row + 1]
            for node in nodes(syntax)
            if node.is_error or node.is_missing
        )
        for node in nodes(syntax):
            if node.type != "class_declaration":
                continue
            parents = {
                node_text(child.child_by_field_name("inherits_from"))
                for child in node.named_children
                if child.type == "inheritance_specifier"
            }
            name, body = (node.child_by_field_name(field) for field in ("name", "body"))
            if name is None or body is None or not parents & SWIFT_VIEW_TYPES:
                continue
            calls = []
            for child in nodes(body, boundary="class_declaration"):
                if child.type == "call_expression" and (callee := swift_callee(child)):
                    symbol, point = callee
                    calls.append((symbol, point.row + 1, point.column + 1))
            records.append(Declaration(node_text(name), relative, name.start_point.row + 1, calls))
    return records, errors


def resolve_calls(records: list[Declaration]):
    by_name = defaultdict(list)
    for index, record in enumerate(records):
        by_name[record.name].append(index)

    edges = []
    outgoing = [[] for _ in records]
    for index, record in enumerate(records):
        for name, line, column in sorted(set(record.calls), key=lambda call: (call[1], call[2], call[0])):
            matches = by_name.get(name, [])
            same_file = [target for target in matches if records[target].file == record.file]
            matches = same_file or matches
            if not matches:
                continue
            edge = [index, matches[0] if len(matches) == 1 else None, line, column, name]
            outgoing[index].append(len(edges))
            edges.append(edge)
    return edges, outgoing


def trace(root: int, edges, outgoing):
    # 각 호출에 선언, 간선, 부모 호출, 진입과 복귀 번호, 최초 방문을 기록합니다.
    visits = []
    seen = {}
    active = set()
    step = 0

    def visit(node, parent=None, edge=None):
        nonlocal step
        step += 1
        occurrence = len(visits)
        previous = seen.get(node)
        kind = (
            "unresolved"
            if node is None
            else "cycle"
            if node in active
            else "shared"
            if previous is not None
            else "visit"
        )
        entry = [node, edge, parent, step, None, previous, kind]
        visits.append(entry)
        if kind != "visit":
            return

        seen[node] = occurrence
        active.add(node)
        for child in outgoing[node]:
            visit(edges[child][1], occurrence, child)
        active.remove(node)
        step += 1
        entry[4] = step

    visit(root)
    return visits


def platform_report(platform: str, records: list[Declaration], errors, prefix: str, root_names: tuple[str, ...]):
    if not records:
        raise ValueError(f"No {platform} UI declarations found.")
    edges, outgoing = resolve_calls(records)
    root_ids = [
        index
        for index, record in enumerate(records)
        if record.name in root_names or (platform == "android" and record.name == "onCreate")
    ]
    root_ids.sort(
        key=lambda index: (
            0 if records[index].file.endswith("/MainActivity.kt") and records[index].name == "onCreate" else 1,
            root_names.index(records[index].name) if records[index].name in root_names else len(root_names),
            records[index].file,
        )
    )
    if not root_ids:
        raise ValueError(f"No configured {platform} entry points found.")
    return {
        "nodes": [[record.name, prefix + record.file, record.line] for record in records],
        "edges": edges,
        "roots": [[root, trace(root, edges, outgoing)] for root in root_ids],
        "errors": [[prefix + file, line] for file, line in errors],
    }


def render_report_html(report: dict) -> str:
    template = (ASSETS / "report.html").read_text(encoding="utf-8")
    payload = json.dumps(report, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("<!-- DFS_DATA -->", payload, 1)


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Android needs JDK 21 and cached Kotlin compiler jars. For iOS install tools/ui-dfs/requirements.txt.",
    )
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Target repository or project root.")
    parser.add_argument("--config", type=Path, required=True, help="JSON config defining directories and roots.")
    parser.add_argument("--ref", help="Inspect a Git commit or ref using its tracked source.")
    parser.add_argument("--platform", choices=("android", "ios", "both"), default="both")
    parser.add_argument("--output", type=Path, required=True, help="Standalone HTML report path.")
    parser.add_argument("--kotlin-classpath", help="Kotlin compiler runtime classpath if outside the Gradle cache.")
    args = parser.parse_args()

    try:
        configs = load_config(args.config)
        if args.platform == "both":
            platforms = tuple(p for p in ("android", "ios") if p in configs)
        else:
            if args.platform not in configs:
                raise ValueError(f"Platform '{args.platform}' is not configured in {args.config}.")
            platforms = (args.platform,)

        repo = args.repo.resolve()
        try:
            prefix = git(repo, "rev-parse", "--show-prefix").decode().strip()
        except subprocess.CalledProcessError:
            prefix = ""

        with source_tree(repo, args.ref, platforms, configs) as (root, revision):
            report = {"revision": revision, "platforms": {}}
            for platform in platforms:
                pconfig = configs[platform]
                records, errors = (
                    compose_index(root, pconfig, args.kotlin_classpath)
                    if platform == "android"
                    else swift_index(root, pconfig)
                )
                report["platforms"][platform] = platform_report(
                    platform, records, errors, prefix, pconfig.roots
                )
                print(f"{platform}: {len(records)} declarations, {len(errors)} parser diagnostics")

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(render_report_html(report), encoding="utf-8")
        print(args.output.resolve())
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
