#!/usr/bin/env python3
"""The shared guards on GitHub Copilot CLI: python3 skills/process/hooks/test_copilot.py"""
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
import _lib as L  # noqa: E402
from test_hooks import HAS_SHELL, ISSUE_GUARD, HookCase, git  # noqa: E402

COPILOT_GUARD = HOOKS.parents[2] / ".github" / "plugin" / "guard.py"
GUARDED = {"CLAUDE_PLUGIN_OPTION_GUARDED_REPOS": "g/p"}
TEMPLATE_PROFILE = HOOKS.parents[2] / "templates" / "project" / ".claude" / "loop-issues.json"
BUILDER, NAVIGATOR = "skillead:loop-builder", "skillead:loop-navigator"


def git_bash(body, opening="$env:SH = @'", variable="SH"):
    """The PowerShell command that runs `body` in Git Bash."""
    closing = opening.strip()[-1] + "@"
    return (f"{opening}\n{body}\n{closing}; "
            f"& \"$(git --exec-path)/../../../bin/bash.exe\" -c '. <(printenv {variable})'")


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
        plombir = {"command": "skillead plombir create g/p d.md"}
        plombir_script = {"command": "python C:/p/plombir.py create g/p d.md"}
        project = {"project_id": "g%2Fp"}
        publisher, scoper = "skillead:issue-publisher", "skillead:issue-scoper"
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
            ("deny", None, "Bash", plombir, "g/p"),
            ("pass", publisher, "Bash", plombir, "g/p"),
            ("deny", None, "Bash", plombir_script, "g/p"),
            ("pass", publisher, "Bash", plombir_script, "g/p"),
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

    def use_template_profile(self):
        (self.tmp / ".claude").mkdir(exist_ok=True)
        shutil.copy(TEMPLATE_PROFILE, self.tmp / ".claude" / "loop-issues.json")

    def test_loop_guards_get_the_same_decision_on_both_platforms(self):
        self.use_template_profile()
        bypass, tests = {"command": "git commit --no-verify -m x"}, {"command": "npm test"}
        question = {"question": "Which one?", "choices": ["a", "b"]}
        gate = {"name": "n", "description": "build", "prompt": "run python ci/check.py"}
        clean = {"name": "n", "description": "build", "prompt": "Issue 12, slot 1."}
        lot_tests = {"command": "skillead lot_tests run /r/issue-12/contract.md"}
        mechanic, helper = "skillead:loop-mechanic", "general-purpose"
        # (expected, loop running, caller, tool, tool input, spawned role, shared script)
        actions = [
            ("deny", True, None, "Bash", bypass, None, "refuse_hook_bypass"),
            ("deny", True, helper, "Bash", bypass, None, "refuse_hook_bypass"),
            ("deny", False, BUILDER, "Bash", bypass, None, "refuse_hook_bypass"),
            ("pass", False, None, "Bash", bypass, None, "refuse_hook_bypass"),
            ("pass", False, helper, "Bash", bypass, None, "refuse_hook_bypass"),
            ("deny", True, BUILDER, "Bash", tests, None, "builder_no_tests"),
            ("pass", True, mechanic, "Bash", tests, None, "builder_no_tests"),
            ("deny", True, NAVIGATOR, "Bash", tests, None, "builder_no_tests"),
            ("pass", True, NAVIGATOR, "Bash", lot_tests, None, "builder_no_tests"),
            ("pass", True, BUILDER, "Bash", lot_tests, None, "builder_no_tests"),
            ("deny", True, None, "Agent", gate, NAVIGATOR, "spawn_guard"),
            ("deny", True, None, "Agent", gate, BUILDER, "spawn_guard"),
            ("pass", True, None, "Agent", clean, BUILDER, "spawn_guard"),
            ("deny", True, None, "AskUserQuestion", question, None, "loop_running"),
            ("pass", False, None, "AskUserQuestion", question, None, "loop_running"),
        ]
        for expected, running, agent, tool_name, tool_input, role, script in actions:
            with self.subTest(running=running, agent=agent, tool=tool_name, input=tool_input):
                self.expect("pass", HOOKS / "loop_running.py", args=["start" if running else "stop"],
                            env={"CLAUDE_CODE_SESSION_ID": "s1"})
                claude = {"session_id": "s1", "cwd": str(self.tmp), "tool_name": tool_name,
                          "tool_input": dict(tool_input, subagent_type=role) if role else tool_input}
                if agent:
                    claude["agent_type"] = agent
                self.expect(expected, HOOKS / f"{script}.py", json.dumps(claude))
                claude_reason = self.reason
                copilot_input = dict(tool_input, agent_type=role, mode="background") if role else tool_input
                payload = self.payload(tool_name, copilot_input, agent)
                for args in ([], ["powershell"]):
                    self.assertEqual(self.copilot_decision(payload, args), expected, args)
                    self.assertEqual(self.reason, claude_reason, args)

    def test_a_read_gets_the_same_decision_on_both_platforms(self):
        self.use_template_profile()
        reads = ["sed -n 1,5p ci/check.py", "cmp ci/check.py b.py", "file ci/check.py",
                 "python -m py_compile ci/check.py"]
        refused = [read + end for read in reads for end in ("; npm test", " | sort")]
        for want, commands in (("pass", reads), ("deny", refused)):
            for command in commands:
                with self.subTest(command=command):
                    raw = self.payload("Bash", {"command": command}, BUILDER)
                    self.expect(want, HOOKS / "builder_no_tests.py", raw)
                    claude_reason = self.reason
                    launched = self.payload("Bash", {"command": git_bash(command)}, BUILDER)
                    for payload, args in ((raw, []), (launched, ["powershell"])):
                        self.assertEqual(self.copilot_decision(payload, args), want, args)
                        self.assertEqual(self.reason, claude_reason, args)
        for command in [git_bash(reads[1]) + "; npm test", "cmp ci\\check.py b",
                        git_bash(reads[1], '$env:SH = @"'), git_bash(reads[1], "$env:CMD = @'", "CMD")]:
            with self.subTest(command=command):
                payload = self.payload("Bash", {"command": command}, BUILDER)
                self.assertEqual(self.copilot_decision(payload, ["powershell"]), "deny")

    def test_windows_spellings_are_refused(self):
        self.use_template_profile()
        openings = [("$env:SH = @'", "SH"), ("$env:SH=@'", "SH"), ("$env:SH =@'", "SH"), ("$env:SH = @' ", "SH"),
                    ("$env:sh = @'", "sh"), ("$env:CMD = @'", "CMD"), ("$Env:SH = @'", "SH"), ("$ENV:SH=@'", "SH"),
                    ("${env:SH} = @'", "SH"), ("Set-Location D:\\wt; $env:SH = @'", "SH"),
                    ("cd D:\\wt\n$env:SH = @'", "SH"), ('$env:SH = @"', "SH"), ("$s = @'", "s"),
                    ("Set-Item env:SH @'", "SH")]
        refused = [git_bash(f"echo ok\n{body}", opening, variable)
                   for opening, variable in openings for body in ("npm test", "git commit --no-verify -m x")]
        refused += [git_bash(body).replace("bash.exe", "sh") for body in ("npm test", "git commit --no-verify -m x")]
        refused += [f"$m = @'\n{text}\n'@\n" + git_bash(body)
                    for text in ("It's done", "cat <<EOF") for body in ("npm test", "git commit --no-verify -m x")]
        refused += [git_bash("echo ok") + "; npm test",
                    "python ci\\check.py", "python .\\ci\\check.py --guards",
                    ".\\node_modules\\.bin\\vitest run", "node_modules\\.bin\\jest",
                    ".\\.venv\\Scripts\\pytest.exe -q",
                    "Set-Content .git\\hooks\\pre-commit x", "Remove-Item .git\\hooks\\pre-commit",
                    "rm .git\\hooks\\pre-commit", "C:\\Git\\bin\\git.exe commit --no-verify -m x",
                    "C:\\gh\\gh.exe issue create -R g/p -t x", "cd D:\\wt\\; npm test",
                    "ri .git\\hooks\\pre-commit", "Add-Content .git\\hooks\\pre-commit x",
                    "Rename-Item .git\\hooks\\pre-commit y", "Clear-Content .git\\hooks\\pre-commit",
                    "New-Item .git\\hooks\\pre-commit",
                    "Get-Content a.md; npm test", "Get-Content (npm test)", "Write-Output $(npm test)",
                    "1 | Where-Object { npm test }", "1 | ? { $_ -eq 1; npm test }",
                    "gci | ForEach-Object { npm test }", "1 | Get-Content -Path { npm test }",
                    "Write-Output 'npm test' | bash", "Write-Output 'npm test' | iex",
                    "Get-Content a.md > .git\\hooks\\pre-commit"]
        refused += [f"$o = $({git_bash(body)})"
                    for body in ("npm test", "git commit --no-verify -m x", "gh issue create -R g/p -t x")]
        bash_exe = '& "$(git --exec-path)/../../../bin/bash.exe"'
        refused += [f'Write-Output "$({git_bash("npm test")})"',
                    git_bash("npm test") + '; Write-Output "a`"b"',
                    "& (Get-Command pytest) -q", "& (Get-Command pytest).Source -q", "& ((Get-Command pytest).Source) -q",
                    "$p = Get-Command pytest; & $p -q",
                    "& (Get-Item node_modules\\.bin\\vitest) run", "& (Get-ChildItem node_modules\\.bin\\jest)",
                    "python (Get-Item ci\\check.py)", "python -u (gci ci\\check.py)",
                    "iex (Write-Output 'npm test')", "iex (Get-Content ci\\check.py)",
                    "$s = Write-Output 'npm test'; iex $s", "iex @'\nnpm test\n'@",
                    "Write-Output 'npm test' | & bash", "Write-Output 'npm test' | & iex",
                    "Write-Output 'npm test' | & 'C:\\Git\\bin\\bash.exe'",
                    f"Write-Output 'npm test' | {bash_exe}", f"Write-Output 'npm test' | {bash_exe} -s",
                    "Write-Output 'git commit --no-verify -m x' | & bash",
                    "Write-Output 'gh issue create -R g/p -t x' | & bash",
                    "Write-Output 'x;' { npm test } | % { & $_ }", "1 | ? { $_ += npm test; $true }",
                    "% { $_ } $x =\nnpm test", "gc a $x =\nnpm test", "gc a $x =\ngh issue create -R g/p -t x",
                    "Write-Output 'a' $x =\ngit commit --no-verify -m x"]
        passing = ["Select-String 'pytest' README.md", "Get-ChildItem -Recurse | Select-String 'npm test'",
                   "Get-Content a.md | Where-Object { $_ -match 'pytest' }",
                   "gci | ? {$_.Name -like '*vitest*'}",
                   "Get-Content vitest.config.ts", "Get-Content .\\ci\\check.py",
                   "gc ci\\check.py -TotalCount 20", "Get-ChildItem tests\\playwright",
                   "Test-Path node_modules\\jest", "Write-Output 'no pytest run'",
                   "cd D:\\wt; $o = gc ci\\check.py 2>$null | Select-Object -First 20",
                   "git diff | Select-String pytest | % { $_.Line }",
                   "git commit -m @'\nmentions git commit --no-verify\n'@",
                   "$b = @'\nnpm test\n'@\necho $b",
                   git_bash("echo 'a\\nb' \\\"x\\\""),
                   "Get-Content .\\ci\\README.md"]
        for want, commands in (("deny", refused), ("pass", passing)):
            for command in commands:
                with self.subTest(command=command):
                    payload = self.payload("Bash", {"command": command}, BUILDER)
                    self.assertEqual(self.copilot_decision(payload, ["powershell"]), want, command)

    def test_slot_env_reaches_bash_and_the_git_bash_form(self):
        slot = self.tmp / "x-worktrees" / "slot-1"
        slot.mkdir(parents=True)
        Path(f"{slot}.env").write_text("FOO=bar\n", encoding="utf-8")

        def rewritten(script, command, cwd, args=()):
            payload = dict(json.loads(self.payload("Bash", {"command": command}, BUILDER)), cwd=str(cwd))
            self.assertEqual(self.run_script(script, args, json.dumps(payload)), "pass", self.reason)
            return json.loads(self.out)["hookSpecificOutput"]["updatedInput"]["command"] if self.out else command

        enter = f"cd {slot.as_posix()}"
        claude = rewritten(HOOKS / "slot.py", f"{enter} && echo é", self.tmp, ["env"])
        self.assertTrue(claude.startswith("set -a; "), claude)
        self.assertEqual(rewritten(COPILOT_GUARD, f"{enter} && echo é", self.tmp), claude)

        env_line = claude.removesuffix(f"{enter} && echo é")
        data = "$b = @'\ndata\n'@\n"
        # (text before the form, its opening, its variable, Bash commands, cwd)
        forms = [("", "$env:SH = @'", "SH", f"{enter} && echo é", self.tmp),
                 (f"cd {slot}; ", "$env:SH = @'", "SH", "echo é", self.tmp),
                 ("", "$env:SH = @'", "SH", "echo é", slot),
                 ("", "$Env:Cmd=@'", "Cmd", "echo é", slot),
                 (data, "$env:SH = @'", "SH", "echo é", slot)]
        for before, opening, variable, body, cwd in forms:
            with self.subTest(before=before, opening=opening, cwd=cwd):
                self.assertEqual(
                    rewritten(COPILOT_GUARD, before + git_bash(body, opening, variable), cwd, ["powershell"]),
                    before + git_bash(env_line + body, opening, variable))

        plain = f"cd {slot}; echo hi"
        self.assertEqual(rewritten(COPILOT_GUARD, plain, self.tmp, ["powershell"]), plain)

    @unittest.skipUnless(HAS_SHELL, "needs a POSIX shell")
    def test_loop_is_marked_under_copilots_session(self):
        launcher = HOOKS.parents[2] / "bin" / "skillead"
        question = self.payload("AskUserQuestion", {"question": "Which one?"})

        def loop_running(mode, **session):
            env = {k: v for k, v in self.env.items() if k not in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_PLUGIN_ROOT")}
            subprocess.run([L.shell_argv("true")[0], launcher.as_posix(), "loop_running", mode],
                           env=dict(env, **session), check=True, capture_output=True)

        loop_running("start", COPILOT_AGENT_SESSION_ID="s1")
        self.assertEqual(self.copilot_decision(question), "deny")
        loop_running("stop", COPILOT_AGENT_SESSION_ID="s1")
        self.assertEqual(self.copilot_decision(question), "pass")
        loop_running("start", COPILOT_AGENT_SESSION_ID="s1", CLAUDE_CODE_SESSION_ID="s2")
        self.assertEqual(self.copilot_decision(question), "pass")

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
