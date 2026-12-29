#!/usr/bin/env python3
import hashlib
import json
import os
from pathlib import Path
import re
import sys


COMMAND = re.compile(
    r"(?:canon\s*(?:mode|모드)|캐논\s*모드|(?:\$canon:|/(?:canon:)?)canon)"
    r"\s+(on|off|status|켜줘|꺼줘|상태)[.!]?",
    re.IGNORECASE,
)
ACTIONS = {
    "on": "on",
    "켜줘": "on",
    "off": "off",
    "꺼줘": "off",
    "status": "status",
    "상태": "status",
}


def emit_codex(event_name, context, status=None):
    output = {"hookSpecificOutput": {"hookEventName": event_name, "additionalContext": context}}
    if status:
        output["systemMessage"] = status
    print(json.dumps(output, ensure_ascii=False))


def emit_antigravity(context=None, status=None):
    if context is None:
        print("{}")
        return
    step = {"systemMessage": context}
    if status:
        step["metadata"] = {"user_markdown": status}
    print(json.dumps({"injectSteps": [{"systemMessage": step}]}, ensure_ascii=False))


def parse_prompt(prompt, allow_command):
    lines = prompt.strip().splitlines()
    match = COMMAND.fullmatch(lines[0].strip()) if lines and allow_command else None
    action = ACTIONS[match.group(1).lower()] if match else None
    has_task = any(line.strip() for line in lines[1:])
    return action, has_task


def build_message(enabled, action, has_task):
    if enabled:
        skill = Path(__file__).resolve().parent.parent / "skills" / "canon" / "SKILL.md"
        context = (
            f"Canon Mode is ON for this conversation. Follow {skill} for this request. "
            "Reuse it if already loaded; read it again after compaction. "
            "This does not change permissions or model settings."
        )
    else:
        context = (
            "Canon Mode is OFF for this conversation. Do not continue persistent Canon routing. "
            "Explicit /canon skill invocations still apply to their request."
        )
    if action and not has_task:
        context += " This is only a mode-control request; acknowledge the state without starting a work task."
    status = f"Canon 모드 {'켜짐' if enabled else '꺼짐'}" if action else None
    return context, status


def handle_codex(event):
    event_name = event.get("hook_event_name")
    if event_name not in ("SessionStart", "UserPromptSubmit"):
        return
    prompt = event.get("prompt", "")
    if not isinstance(prompt, str):
        return
    action, has_task = parse_prompt(prompt, event_name == "UserPromptSubmit")
    session_id = event.get("session_id")
    data_dir = os.environ.get("PLUGIN_DATA")
    if not isinstance(session_id, str) or not session_id.strip() or not isinstance(data_dir, str) or not data_dir.strip():
        if action:
            emit_codex(
                event_name,
                "Canon session persistence is unavailable. Do not claim the mode is saved; use current-turn-only behavior.",
                "Canon 모드 상태를 저장할 수 없습니다.",
            )
        return
    key = hashlib.sha256(session_id.encode()).hexdigest()
    marker = Path(data_dir) / "canon-mode" / f"{key}.enabled"
    try:
        if event_name == "SessionStart" and event.get("source") in ("clear", "fork"):
            marker.unlink(missing_ok=True)
        if action == "on":
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch(mode=0o600)
        elif action == "off":
            marker.unlink(missing_ok=True)
        enabled = marker.is_file()
    except OSError:
        emit_codex(
            event_name,
            "Canon could not access its session state. Do not claim persistence; use current-turn-only behavior.",
            "Canon 모드 상태를 확인하거나 저장하지 못했습니다.",
        )
        return
    restoring = event_name == "SessionStart" and event.get("source") in ("resume", "compact", "clear", "fork")
    if not enabled and action is None and not restoring:
        return
    context, status = build_message(enabled, action, has_task)
    emit_codex(event_name, context, status)


def resolve_antigravity_data_dir(event):
    data_dir = os.environ.get("PLUGIN_DATA")
    if isinstance(data_dir, str) and data_dir.strip():
        return Path(data_dir)
    artifact_dir = event.get("artifactDirectoryPath")
    if isinstance(artifact_dir, str) and artifact_dir.strip():
        return Path(artifact_dir) / "scratch" / "canon"
    return None


def handle_antigravity(event):
    event_name = event.get("hookEventName")
    if event_name not in ("SessionStart", "PreInvocation"):
        emit_antigravity()
        return
    if event_name == "PreInvocation":
        invocation_num = event.get("invocationNum", 0)
        if not isinstance(invocation_num, int) or isinstance(invocation_num, bool) or invocation_num != 0:
            emit_antigravity()
            return
    prompt = event.get("lastUserInput", "") if event_name == "PreInvocation" else ""
    if not isinstance(prompt, str):
        emit_antigravity()
        return
    action, has_task = parse_prompt(prompt, event_name == "PreInvocation")
    conversation_id = event.get("conversationId")
    data_dir = resolve_antigravity_data_dir(event)
    if not isinstance(conversation_id, str) or not conversation_id.strip() or data_dir is None:
        if action:
            emit_antigravity(
                "Canon session persistence is unavailable. Do not claim the mode is saved; use current-turn-only behavior.",
                "Canon 모드 상태를 저장할 수 없습니다.",
            )
        else:
            emit_antigravity()
        return
    key = hashlib.sha256(conversation_id.encode()).hexdigest()
    marker = data_dir / "canon-mode" / f"{key}.enabled"
    try:
        if action == "on":
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.touch(mode=0o600)
        elif action == "off":
            marker.unlink(missing_ok=True)
        enabled = marker.is_file()
    except OSError:
        emit_antigravity(
            "Canon could not access its session state. Do not claim persistence; use current-turn-only behavior.",
            "Canon 모드 상태를 확인하거나 저장하지 못했습니다.",
        )
        return
    if not enabled and action is None:
        emit_antigravity()
        return
    context, status = build_message(enabled, action, has_task)
    emit_antigravity(context, status)


def handle(event):
    if "hookEventName" in event:
        handle_antigravity(event)
    else:
        handle_codex(event)


def main():
    try:
        event = json.load(sys.stdin)
    except (json.JSONDecodeError, UnicodeError):
        return
    if isinstance(event, dict):
        handle(event)


if __name__ == "__main__":
    main()
