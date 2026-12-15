#!/usr/bin/env python3
"""The issue-creation guard on GitHub Copilot CLI: python3 skills/loop-issues/hooks/test_copilot.py"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
from test_hooks import ISSUE_GUARD, HookCase, git  # noqa: E402

COPILOT_GUARD = HOOKS.parents[2] / ".github" / "plugin" / "guard.py"
GUARDED = {"CLAUDE_PLUGIN_OPTION_GUARDED_REPOS": "g/p"}


class CopilotGuard(HookCase):
    def setUp(self):
        super().setUp()
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)
        git(self.tmp, "remote", "add", "origin", "git@forge:g/p.git")

    def payload(self, tool_name, tool_input, agent=None):
        """Copilot's `PreToolUse` payload; the main agent has no agent field."""
        call = {"hook_event_name": "PreToolUse", "session_id": "s1", "timestamp": "2026-01-01T00:00:00.000Z",
                "cwd": str(self.tmp), "tool_use_id": "call_1_0", "tool_name": tool_name, "tool_input": tool_input}
        if agent:
            call.update(session_id="a1", agent_id="a1", agent_type=agent, parent_agent_id="s1")
        return json.dumps(call)

    def copilot_decision(self, payload, args=(), env=GUARDED):
        """pass | deny, the reason in self.reason."""
        self.assertEqual(self.run_script(COPILOT_GUARD, args, payload, env=env), "pass", self.reason)
        if not self.out:
            return "pass"
        answer = json.loads(self.out)
        self.reason = answer["permissionDecisionReason"]
        return answer["permissionDecision"]

    def test_issue_creation_gets_the_same_decision_on_both_platforms(self):
        create = {"command": "gh issue create -R g/p -t x"}
        here = {"command": "gh issue create -t x"}
        project = {"project_id": "g%2Fp"}
        publisher, scoper = "skillhead:issue-publisher", "skillhead:issue-scoper"
        # (expected, caller, Copilot's tool name, tool input, guarded_repos)
        actions = [
            ("pass", publisher, "Bash", create, "g/p"),
            ("deny", None, "Bash", create, "g/p"),
            ("deny", None, "Bash", here, "g/p"),
            ("deny", "general-purpose", "Bash", create, "g/p"),
            ("deny", scoper, "Bash", create, "g/p"),
            ("pass", None, "Bash", create, "o/q"),
            ("pass", None, "Bash", create, ""),
            ("pass", None, "Bash", {"command": "echo 'gh issue create -R g/p'"}, "g/p"),
            ("deny", None, "gitlab-create_issue", project, "g/p"),
            ("pass", publisher, "gitlab-create_issue", project, "g/p"),
            ("deny", None, "gitlab-create_issue", {"title": "x"}, "g/p"),
            ("pass", None, "gitlab-create_issue", {"title": "x"}, "o/q"),
        ]
        for expected, agent, tool_name, tool_input, guarded_repos in actions:
            with self.subTest(agent=agent, tool=tool_name, input=tool_input, guarded_repos=guarded_repos):
                env = {"CLAUDE_PLUGIN_OPTION_GUARDED_REPOS": guarded_repos}
                claude = {"tool_name": tool_name.replace("gitlab-", "mcp__gitlab__"), "tool_input": tool_input,
                          "cwd": str(self.tmp)}
                if agent:
                    claude["agent_type"] = agent
                self.expect(expected, ISSUE_GUARD, json.dumps(claude), env=env)
                claude_reason = self.reason
                payload = self.payload(tool_name, tool_input, agent)
                for args in ([], ["powershell"]):
                    self.assertEqual(self.copilot_decision(payload, args, env), expected, args)
                    self.assertEqual(self.reason, claude_reason, args)

    def test_powershell_forms_are_read(self):
        create = "gh issue create"
        refused = [f"$u = {create} -R g/p -t x",
                   f"{create} `\n  -R g/p `\r\n -t x",
                   f"{create} -t x --body @'\nit's\n'@ -R g/p",
                   f"$b = @\"\nit's\n\"@\n{create} -R g/p --body $b",
                   f'$p = "g/p"; {create} -R $p -t x']
        passing = [f"$b = @'\n{create} -R g/p\n'@\necho $b",
                   f"echo '{create} -R g/p'",
                   f'$t = "{create} -R g/p"; echo $t']
        for want, commands in (("deny", refused), ("pass", passing)):
            for command in commands:
                with self.subTest(command=command):
                    got = self.copilot_decision(self.payload("Bash", {"command": command}), args=["powershell"])
                    self.assertEqual(got, want, command)

    def test_registered_command_refuses_then_passes_without_python_or_git_bash(self):
        root = HOOKS.parents[2]
        manifest = json.loads((root / ".github" / "plugin" / "plugin.json").read_text(encoding="utf-8"))
        hook = json.loads((root / manifest["hooks"]).read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]["hooks"][0]
        windows = os.name == "nt"
        empty = self.tmp / "empty"
        empty.mkdir()
        payload = self.payload("Bash", {"command": "gh issue create -R g/p -t x"})
        env = {k: v for k, v in self.env.items() if k.upper() != "PATH"}
        env.update(GUARDED, CLAUDE_PLUGIN_ROOT=str(root))
        if windows:
            powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            argv = [str(powershell), "-NoProfile", "-Command", hook["powershell"]]
            paths = [("normal", os.environ["PATH"], "deny"),
                     ("no python", str(Path(shutil.which("git")).parent), "pass"),
                     ("no git", str(empty), "pass")]
        else:
            bash = shutil.which("bash")
            (empty / "bash").symlink_to(bash)
            argv = [bash, "-c", hook["bash"]]
            paths = [("normal", os.environ["PATH"], "deny"), ("no python", str(empty), "pass")]
        for name, path, expected in paths:
            with self.subTest(path=name):
                p = subprocess.run(argv, input=payload.encode("utf-8"), capture_output=True, env=dict(env, PATH=path))
                self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8", "replace"))
                out = p.stdout.decode("utf-8", "replace").strip()
                self.assertEqual(json.loads(out)["permissionDecision"] if out else "pass", expected, out)


if __name__ == "__main__":
    unittest.main()
