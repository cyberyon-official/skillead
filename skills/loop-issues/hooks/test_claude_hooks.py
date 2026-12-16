#!/usr/bin/env python3
"""Claude Code's hooks, started as registered: python3 skills/loop-issues/hooks/test_claude_hooks.py"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
from test_hooks import HOOKS, HookCase, L  # noqa: E402

ROOT = HOOKS.parents[2]


class RegisteredHooks(HookCase):
    def test_each_registered_hook_gives_its_own_answer(self):
        plugin = self.tmp / "plugin dir"
        for folder in ("bin", "skills"):
            shutil.copytree(ROOT / folder, plugin / folder, ignore=shutil.ignore_patterns("__pycache__"))
        slot = self.tmp / "x-worktrees" / "slot-1"
        slot.mkdir(parents=True)
        Path(f"{slot}.env").write_text("FOO=bar\n", encoding="utf-8")
        self.expect("pass", HOOKS / "loop_running.py", args=["start"], env={"CLAUDE_CODE_SESSION_ID": "s1"})
        builder = {"session_id": "s1", "cwd": str(self.tmp), "agent_type": "skillhead:loop-builder"}
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=str(plugin), CLAUDE_PLUGIN_OPTION_GUARDED_REPOS="g/p")
        if os.name == "nt":
            env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32") + os.pathsep + env["PATH"]
        gate = {"subagent_type": "skillhead:loop-builder", "prompt": "run cargo check"}
        # (matcher, script): (tool name, tool input, text of the answer)
        calls = {
            ("Bash", "slot env"): ("Bash", {"command": f"cd {slot.as_posix()} && true"}, "slot-1.env"),
            ("Bash", "refuse_hook_bypass"): ("Bash", {"command": "git commit --no-verify"}, "Refused"),
            ("Bash", "builder_no_tests"): ("Bash", {"command": "pytest"}, "Refused"),
            ("Bash", "guard_issue_create"): ("Bash", {"command": "gh issue create -R g/p"}, "Refused"),
            ("mcp__.*create_issue", "guard_issue_create"): ("mcp__x__create_issue", {"project_id": "g/p"}, "Refused"),
            ("AskUserQuestion", "loop_running"): ("AskUserQuestion", {}, "Refused"),
            ("Agent", "spawn_guard"): ("Agent", gate, "Refused"),
        }
        registration = json.loads((ROOT / ".claude-plugin" / "hooks.json").read_text(encoding="utf-8"))
        for entry in registration["hooks"]["PreToolUse"]:
            for hook in entry["hooks"]:
                with self.subTest(matcher=entry["matcher"], command=hook["command"]):
                    self.assertNotIn("args", hook, "Windows would look for `bash` itself, and find WSL's")
                    self.assertEqual(hook.get("onFailure"), "continue",
                                     "without Git Bash, Claude Code can block the call when this hook fails")
                    script = hook["command"].split('" ', 1)[1]
                    tool_name, tool_input, answer = calls[entry["matcher"], script]
                    shell = L.shell_argv(hook["command"]) if os.name == "nt" else ["sh", "-c", hook["command"]]
                    call = dict(builder, tool_name=tool_name, tool_input=tool_input)
                    run = subprocess.run(shell, input=json.dumps(call).encode(), capture_output=True, env=env)
                    self.assertIn(answer, (run.stdout + run.stderr).decode("utf-8", "replace"))
                    self.assertEqual(run.returncode, 0 if script == "slot env" else 2)


if __name__ == "__main__":
    unittest.main()
