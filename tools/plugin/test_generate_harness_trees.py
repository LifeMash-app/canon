import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "plugin"))
sys.path.insert(0, str(ROOT / "tools" / "conventions"))
import canon as canon_mod
import generate_harness_trees as gen


class GenerateHarnessTreesTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="canon-plugin-test-")
        self.addCleanup(self.scratch.cleanup)
        self.repo = Path(self.scratch.name) / "canon"
        shutil.copytree(
            ROOT,
            self.repo,
            ignore=shutil.ignore_patterns(".git", "__pycache__", "harness"),
        )

    def test_write_and_check_succeed_deterministically(self):
        gen.write_trees(self.repo)
        self.assertEqual(gen.check_trees(self.repo), [])

    def test_check_detects_content_and_stray_codex_plugin_json(self):
        gen.write_trees(self.repo)
        target = self.repo / "harness" / "canon" / "antigravity" / "routing.json"
        target.write_text(target.read_text(encoding="utf-8") + " ", encoding="utf-8")
        drifts = gen.check_trees(self.repo)
        self.assertTrue(any("antigravity/routing.json: content drift" in d for d in drifts))

        gen.write_trees(self.repo)
        stray = self.repo / "harness" / "canon" / "codex" / "plugin.json"
        stray.write_text('{"name": "canon"}\n', encoding="utf-8")
        drifts = gen.check_trees(self.repo)
        self.assertTrue(any("codex/plugin.json: forbidden root plugin.json exists" in d for d in drifts))

    def test_check_detects_executable_mode_drift(self):
        gen.write_trees(self.repo)
        script = self.repo / "harness" / "canon" / "antigravity" / "tools" / "conventions" / "build.py"
        original_exec = bool(script.stat().st_mode & 0o111)
        script.chmod(0o644 if original_exec else 0o755)
        drifts = gen.check_trees(self.repo)
        self.assertTrue(any("build.py: mode drift" in d for d in drifts))

    def test_manifests_share_version_and_isolate_logo(self):
        gen.write_trees(self.repo)
        template = json.loads((self.repo / "plugin" / "plugin.template.json").read_text(encoding="utf-8"))
        agy = json.loads((self.repo / "harness" / "canon" / "antigravity" / "plugin.json").read_text(encoding="utf-8"))
        codex = json.loads((self.repo / "harness" / "canon" / "codex" / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        cc_root = json.loads((self.repo / "harness" / "canon" / "claude-code" / "plugin.json").read_text(encoding="utf-8"))
        cc_nested = json.loads((self.repo / "harness" / "canon" / "claude-code" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))

        for manifest in (agy, codex, cc_root, cc_nested):
            self.assertEqual(manifest["name"], template["name"])
            self.assertEqual(manifest["version"], template["version"])

        self.assertEqual(agy["logo"], "assets/logo.svg")
        self.assertTrue((self.repo / "harness" / "canon" / "antigravity" / agy["logo"]).is_file())
        self.assertNotIn("logo", cc_root)
        self.assertNotIn("logo", cc_nested)
        self.assertFalse((self.repo / "harness" / "canon" / "codex" / "plugin.json").exists())
        self.assertEqual(codex["hooks"], "./hooks/hooks.json")

    def test_hooks_generated_with_executable_bit_for_antigravity_and_codex(self):
        gen.write_trees(self.repo)
        agy_hooks = json.loads((self.repo / "harness" / "canon" / "antigravity" / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("canon-mode", agy_hooks)
        self.assertIn("SessionStart", agy_hooks["canon-mode"])
        self.assertIn("PreInvocation", agy_hooks["canon-mode"])

        codex_hooks = json.loads((self.repo / "harness" / "canon" / "codex" / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        self.assertIn("SessionStart", codex_hooks["hooks"])
        self.assertIn("UserPromptSubmit", codex_hooks["hooks"])

        for target in ("antigravity", "codex"):
            script = self.repo / "harness" / "canon" / target / "hooks" / "canon_mode.py"
            self.assertTrue(script.is_file())
            self.assertTrue(bool(script.stat().st_mode & 0o111), f"{script} must be executable")
        self.assertFalse((self.repo / "harness" / "canon" / "claude-code" / "hooks.json").exists())

    def test_l0_rules_match_principles_and_pass_writing_checks(self):
        gen.write_trees(self.repo)
        principles = canon_mod.read_principles(self.repo / "principles" / "README.md")
        rules_path = self.repo / "harness" / "canon" / "antigravity" / "rules" / "AGENTS.md"
        rules_text = rules_path.read_text(encoding="utf-8")
        for principle in principles:
            self.assertIn(f"- **{principle.principle_id}** {principle.text}", rules_text)
        doc = canon_mod.Document(path="rules/AGENTS.md", group="규칙", title="Canon 공통 설계 원칙", markdown=rules_text)
        canon_mod.check_writing(doc)
        broken = canon_mod.find_broken_internal_links(
            rules_text,
            rules_path,
            "rules/AGENTS.md",
            base_root=self.repo / "harness" / "canon" / "antigravity",
        )
        self.assertEqual(broken, [])

    def test_excluded_repo_links_rewritten_and_zero_broken_links(self):
        gen.write_trees(self.repo)
        for target in gen.TARGETS:
            tree_root = self.repo / "harness" / "canon" / target
            readme_text = (tree_root / "README.md").read_text(encoding="utf-8")
            self.assertIn(f"{gen.GITHUB_REPO}/blob/main/.github/workflows/validate.yml", readme_text)
            for md in sorted(tree_root.rglob("*.md")):
                rel = md.relative_to(tree_root).as_posix()
                broken = canon_mod.find_broken_internal_links(
                    md.read_text(encoding="utf-8"),
                    md,
                    rel,
                    base_root=tree_root,
                )
                self.assertEqual(broken, [], f"Broken links in {target}/{rel}: {broken}")


if __name__ == "__main__":
    unittest.main()
