import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[3]
CODEX_PLUGIN = REPO_ROOT / "harness" / "canon" / "codex"
ANTIGRAVITY_PLUGIN = REPO_ROOT / "harness" / "canon" / "antigravity"


class CodexCanonModeTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="canon-codex-mode-")
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.data = self.root / "data"
        self.env = {**os.environ, "PLUGIN_ROOT": str(CODEX_PLUGIN), "PLUGIN_DATA": str(self.data)}

    def hook(self, prompt="", session="chat-a", event="UserPromptSubmit", source=None, env=None):
        payload = {"hook_event_name": event, "session_id": session, "prompt": prompt}
        if source:
            payload["source"] = source
        manifest = json.loads((CODEX_PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
        command = manifest["hooks"][event][0]["hooks"][0]["command"]
        result = subprocess.run(
            command,
            shell=True,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=env or self.env,
            check=True,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout) if result.stdout else None

    def context(self, result):
        return result["hookSpecificOutput"]["additionalContext"]

    def test_new_conversation_is_off_and_does_not_create_state(self):
        self.assertIsNone(self.hook("관련 코드를 조사해줘"))
        self.assertFalse(self.data.exists())

    def test_enable_persists_for_followup_without_repeating_the_command(self):
        self.assertIn("켜짐", self.hook("canon 모드 켜줘")["systemMessage"])
        result = self.hook("이제 구현해줘")
        self.assertIn("is ON", self.context(result))
        self.assertIn(str(CODEX_PLUGIN / "skills" / "canon" / "SKILL.md"), self.context(result))
        self.assertNotIn("systemMessage", result)
        self.assertNotIn("mode-control request", self.context(result))

    def test_off_stops_followup_routing(self):
        self.hook("canon mode on")
        self.assertIn("is OFF", self.context(self.hook("canon 모드 꺼줘")))
        self.assertIsNone(self.hook("다음 작업을 해줘"))

    def test_sessions_are_independent(self):
        self.hook("캐논 모드 켜줘", session="chat-a")
        self.assertIsNone(self.hook("구현해줘", session="chat-b"))
        self.hook("canon mode on", session="chat-b")
        self.hook("canon mode off", session="chat-a")
        self.assertIn("is ON", self.context(self.hook("구현해줘", session="chat-b")))

    def test_resume_and_compaction_restore_the_same_conversation(self):
        self.hook("canon mode on")
        for source in ("resume", "compact"):
            with self.subTest(source=source):
                result = self.hook(event="SessionStart", source=source)
                self.assertEqual(result["hookSpecificOutput"]["hookEventName"], "SessionStart")
                self.assertIn("is ON", self.context(result))

    def test_clear_and_fork_reset_state_and_disabled_resume_overrides(self):
        self.hook("canon mode on", session="parent")
        self.assertIn("is OFF", self.context(self.hook(session="child", event="SessionStart", source="fork")))
        self.assertIsNone(self.hook("작업해줘", session="child"))
        self.assertIn("is ON", self.context(self.hook("작업해줘", session="parent")))

        self.assertIn("is OFF", self.context(self.hook(session="parent", event="SessionStart", source="clear")))
        self.assertIsNone(self.hook("작업해줘", session="parent"))

        for source in ("resume", "compact"):
            with self.subTest(source=source):
                self.assertIn("is OFF", self.context(self.hook(session="parent", event="SessionStart", source=source)))

    def test_status_and_command_with_task(self):
        self.assertIn("꺼짐", self.hook("canon 모드 상태")["systemMessage"])
        self.assertFalse(self.data.exists())
        self.assertIn("mode-control request", self.context(self.hook("canon mode on")))
        self.assertIn("켜짐", self.hook("$canon:canon status")["systemMessage"])
        self.assertNotIn("mode-control request", self.context(self.hook("canon mode on\n\n상태 구조를 점검해줘")))

    def test_mentions_and_one_shot_invocation_do_not_enable_persistence(self):
        for prompt in (
            '"canon mode on"',
            "```text\ncanon mode on\n```",
            "canon 모드 켜줘라는 문구를 설명해줘",
            "$canon:canon 상태 구조를 점검해줘",
        ):
            with self.subTest(prompt=prompt):
                self.assertIsNone(self.hook(prompt))
                self.assertIsNone(self.hook("다음 작업"))

    def test_missing_or_unwritable_storage_and_malformed_input(self):
        self.assertIn("current-turn-only", self.context(self.hook("canon mode on", session=None)))
        env = dict(self.env)
        env.pop("PLUGIN_DATA")
        self.assertIn("current-turn-only", self.context(self.hook("canon mode on", env=env)))
        ws_env = {**self.env, "PLUGIN_DATA": "   "}
        self.assertIn("current-turn-only", self.context(self.hook("canon mode on", env=ws_env)))
        self.assertFalse(self.data.exists())

        self.data.write_text("not a directory", encoding="utf-8")
        result = self.hook("canon mode on")
        self.assertIn("current-turn-only", self.context(result))
        self.assertNotIn("켜짐", result["systemMessage"])

        for payload in ("{", "[]", '{"hook_event_name":"SessionStart","session_id":[]}'):
            proc = subprocess.run(
                ["python3", str(CODEX_PLUGIN / "hooks" / "canon_mode.py")],
                input=payload,
                text=True,
                capture_output=True,
                env=self.env,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout, "")

    def test_hook_command_supports_plugin_paths_with_spaces(self):
        plugin = self.root / "plugin with spaces"
        shutil.copytree(CODEX_PLUGIN / "hooks", plugin / "hooks")
        env = {**self.env, "PLUGIN_ROOT": str(plugin)}
        self.assertIn(str(plugin / "skills" / "canon" / "SKILL.md"), self.context(self.hook("canon mode on", env=env)))


class AntigravityCanonModeTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="canon-agy-mode-")
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name)
        self.data = self.root / "data"
        self.artifacts = self.root / "artifacts"
        self.env = {**os.environ, "PLUGIN_ROOT": str(ANTIGRAVITY_PLUGIN), "PLUGIN_DATA": str(self.data)}

    def hook(self, prompt="", conversation="conv-a", event="PreInvocation", invocation_num=0, env=None, artifact_dir=None):
        payload = {"hookEventName": event, "conversationId": conversation, "lastUserInput": prompt}
        if event == "PreInvocation" and invocation_num is not None:
            payload["invocationNum"] = invocation_num
        if artifact_dir is not None:
            payload["artifactDirectoryPath"] = str(artifact_dir)
        manifest = json.loads((ANTIGRAVITY_PLUGIN / "hooks.json").read_text(encoding="utf-8"))
        command = manifest["canon-mode"][event][0]["command"]
        result = subprocess.run(
            command,
            shell=True,
            cwd=ANTIGRAVITY_PLUGIN,
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            env=env or self.env,
            check=True,
        )
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def injected(self, result):
        return result["injectSteps"][0]["systemMessage"]

    def test_new_conversation_is_off_and_returns_empty_object(self):
        self.assertEqual(self.hook("관련 코드를 조사해줘"), {})
        self.assertEqual(self.hook(event="SessionStart"), {})
        self.assertFalse(self.data.exists())

    def test_enable_persists_only_on_turn_start_and_restores_on_session_start(self):
        on = self.injected(self.hook("canon 모드 켜줘"))
        self.assertIn("is ON", on["systemMessage"])
        self.assertIn("mode-control request", on["systemMessage"])
        self.assertEqual(on["metadata"]["user_markdown"], "Canon 모드 켜짐")

        followup = self.injected(self.hook("이제 구현해줘", invocation_num=0))
        self.assertIn("is ON", followup["systemMessage"])
        self.assertIn(str(ANTIGRAVITY_PLUGIN / "skills" / "canon" / "SKILL.md"), followup["systemMessage"])
        self.assertNotIn("metadata", followup)

        self.assertEqual(self.hook("이제 구현해줘", invocation_num=1), {})
        self.assertEqual(self.hook("이제 구현해줘", invocation_num=2), {})

        omitted_zero = self.injected(self.hook("계속 진행해줘", invocation_num=None))
        self.assertIn("is ON", omitted_zero["systemMessage"])

        resumed = self.injected(self.hook(event="SessionStart"))
        self.assertIn("is ON", resumed["systemMessage"])

    def test_off_and_slash_status_commands_work(self):
        self.hook("/canon on")
        status = self.injected(self.hook("/canon:canon status"))
        self.assertEqual(status["metadata"]["user_markdown"], "Canon 모드 켜짐")
        off = self.injected(self.hook("/canon off"))
        self.assertIn("is OFF", off["systemMessage"])
        self.assertEqual(off["metadata"]["user_markdown"], "Canon 모드 꺼짐")
        self.assertEqual(self.hook("다음 작업"), {})

    def test_falls_back_to_artifact_scratch_when_plugin_data_absent(self):
        env = dict(self.env)
        env.pop("PLUGIN_DATA")
        on = self.injected(self.hook("canon mode on", env=env, artifact_dir=self.artifacts))
        self.assertIn("is ON", on["systemMessage"])
        followup = self.injected(self.hook("구현해줘", env=env, artifact_dir=self.artifacts))
        self.assertIn("is ON", followup["systemMessage"])
        self.assertTrue(any((self.artifacts / "scratch" / "canon").rglob("*.enabled")))

    def test_missing_or_readonly_storage_reports_current_turn_only(self):
        env = dict(self.env)
        env.pop("PLUGIN_DATA")
        result = self.injected(self.hook("canon mode on", env=env))
        self.assertIn("current-turn-only", result["systemMessage"])
        self.assertIn("저장할 수 없습니다", result["metadata"]["user_markdown"])

        self.data.write_text("not a directory", encoding="utf-8")
        err = self.injected(self.hook("canon mode on"))
        self.assertIn("current-turn-only", err["systemMessage"])


if __name__ == "__main__":
    unittest.main()
