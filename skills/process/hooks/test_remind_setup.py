#!/usr/bin/env python3
"""The session-start reminder, started as registered: python3 skills/process/hooks/test_remind_setup.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_hooks import HOOKS, HookCase, L, git  # noqa: E402

ROOT = HOOKS.parents[2]
PLATFORMS = ("claude", "copilot")
GATE = "templates/project/ci/check.py"
GITHUB_CI = "templates/project/.github/workflows/ci.yml"
REFERENCE_LINE = re.compile(rb"(?m)^- Set up with skillead .*\n?")


def contents(project):
    return {path.relative_to(project).as_posix(): path.read_bytes() for path in project.rglob("*")
            if path.is_file() and ".git" not in path.relative_to(project).parts}


def set_reference(project, line):
    """Replaces the project's reference by `line` (bytes); empty: removes it."""
    instructions = project / "CLAUDE.md"
    instructions.write_bytes(REFERENCE_LINE.sub(b"", instructions.read_bytes()) + line)


class RemindSetup(HookCase):
    def setUp(self):
        super().setUp()
        self.plugin = self.tmp / "plugin dir"
        for folder in (".claude-plugin", ".github/plugin", "bin", "skills", "templates/project"):
            shutil.copytree(ROOT / folder, self.plugin / folder, ignore=shutil.ignore_patterns("__pycache__"))
        self.release("1.0.0")

    def release(self, version, *changed):
        """The installed plugin becomes `version`, one line added to each `changed` file."""
        manifest = self.plugin / ".claude-plugin" / "plugin.json"
        fields = json.loads(manifest.read_text(encoding="utf-8"))
        manifest.write_text(json.dumps(dict(fields, version=version)), encoding="utf-8")
        for name in changed:
            with open(self.plugin / name, "ab") as f:
                f.write(b"# corrected\n")

    def project(self, name):
        target = self.tmp / name
        subprocess.run([sys.executable, str(self.plugin / "skills" / "setup" / "new_project.py"), str(target)],
                       check=True, capture_output=True)
        return target

    def registered(self, platform):
        """The argv of the platform's registered session-start command."""
        folder, event = {"claude": (".claude-plugin", "SessionStart"),
                         "copilot": (".github/plugin", "sessionStart")}[platform]
        entries = json.loads((self.plugin / folder / "hooks.json").read_text(encoding="utf-8"))["hooks"].get(event, [])
        self.assertEqual(len(entries), 1, f"{platform}: one command registered at session start")
        if platform == "claude":
            line = entries[0]["hooks"][0]["command"]
        elif os.name == "nt":
            powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
            return [str(powershell), "-NoProfile", "-Command", entries[0]["powershell"]]
        else:
            line = entries[0]["bash"]
        return L.shell_argv(line) if os.name == "nt" else [shutil.which("sh"), "-c", line]

    def start(self, platform, project, data, stdin=None, path=None):
        """Opens a session in `project`; `data`: the plugin data folder, None = variable unset.

        The commands end with `exit 0`: a hook that crashes shows only on stderr.
        """
        env = dict(self.env, CLAUDE_PLUGIN_ROOT=str(self.plugin))
        env.pop("CLAUDE_PLUGIN_DATA", None)
        if data is not None:
            env["CLAUDE_PLUGIN_DATA"] = str(data)
        if path is not None:
            env = {name: value for name, value in env.items() if name.upper() != "PATH"} | {"PATH": path}
        if stdin is None:
            stdin = json.dumps({"session_id": "s1", "cwd": str(project), "source": "startup"})
        before = contents(project)
        run = subprocess.run(self.registered(platform), input=stdin.encode("utf-8"), capture_output=True, env=env,
                             cwd=project)
        self.out, self.reason = (stream.decode("utf-8", "replace").strip() for stream in (run.stdout, run.stderr))
        self.assertEqual(run.returncode, 0, self.reason)
        self.assertEqual(contents(project), before, "the session start changed the project")

    def assert_silent(self, platform, project, data):
        self.start(platform, project, data)
        self.assertEqual((self.out, self.reason), ("", ""))

    def assert_reminded(self, platform, project, data):
        self.start(platform, project, data)
        self.assertEqual(self.reason, "")
        self.assertNotEqual(self.out, "", "no message at session start")
        self.assertEqual(len(self.out.splitlines()), 1, self.out)
        answer = json.loads(self.out)
        field, fixed = {"claude": ("systemMessage", {}), "copilot": ("message", {"type": "progress"})}[platform]
        message = answer.pop(field, "")
        self.assertIn("/skillead:setup", message)
        self.assertEqual(answer, fixed)

    def test_an_update_that_counts_is_said_once_on_each_platform(self):
        referenced = [self.project("first"), self.project("second")]
        unreferenced = [self.project("third"), self.project("fourth")]
        set_reference(unreferenced[0], b"")
        set_reference(unreferenced[1], b"- Set up with skillead soon.\n- Caf\xe9.\n")
        git(referenced[0], "add", "-A")
        git(referenced[0], "commit", "-q", "-m", "x")
        worktree = self.tmp / "worktree"
        git(referenced[0], "worktree", "add", "-q", str(worktree))

        def check(step, expect, projects):
            for platform in PLATFORMS:
                for project in projects:
                    with self.subTest(step=step, platform=platform, project=project.name):
                        expect(platform, project, self.tmp / f"{platform} data")

        everyone = referenced + unreferenced
        check("no readable reference", self.assert_reminded, unreferenced)
        self.release("1.1.0", GATE)
        check("a corrected check", self.assert_reminded, everyone)
        check("the next session", self.assert_silent, everyone + [worktree])
        self.release("1.2.0")
        check("nothing changed", self.assert_silent, everyone)
        guide = "templates/project/docs/new-guide.md"
        self.release("1.3.0", guide)
        check("a new file", self.assert_reminded, everyone)

        (self.plugin / guide).unlink()
        self.release("1.4.0")
        raised = REFERENCE_LINE.search((self.project("set up at 1.4.0") / "CLAUDE.md").read_bytes())[0]
        for project in referenced:
            set_reference(project, raised)
        check("the file withdrawn, setup run", self.assert_silent, referenced)
        self.release("1.5.0", guide)
        check("the same file again since setup", self.assert_reminded, referenced)
        check("the session after it", self.assert_silent, referenced)

    def test_what_does_not_concern_the_project_is_silent(self):
        project = self.project("project")
        self.release("1.1.0")

        def other_line_endings(data):
            unix = data.replace(b"\r\n", b"\n")
            return unix.replace(b"\n", b"\r\n") if data == unix else unix

        def edited(data):
            return data + b"# edited\n"

        template = self.plugin / "templates" / "project"
        elsewhere, unmarked = self.tmp / "elsewhere", self.tmp / "unmarked"
        for folder in (elsewhere, unmarked):
            folder.mkdir()
        (unmarked / "CLAUDE.md").write_text("# Mine\n", encoding="utf-8")
        cases = [
            ("a skill", project, [self.plugin / "skills/setup/SKILL.md"], edited),
            ("a file the project owns", project, [template / "README.md"], edited),
            ("a numbered ADR", project, [template / "docs/adr/0001-record-architecture-decisions.md"], edited),
            ("another forge's CI file", project, [template / ".gitlab-ci.yml"], edited),
            ("line endings", project, [path for path in template.rglob("*") if path.is_file()], other_line_endings),
            ("the user's own edit", project, [project / "ci/check.py"], edited),
            ("a folder without CLAUDE.md", elsewhere, [self.plugin / GATE], edited),
            ("a CLAUDE.md without the section", unmarked, [self.plugin / GATE], edited),
        ]
        for number, (name, folder, paths, change) in enumerate(cases):
            with self.subTest(changed=name):
                before = {path: path.read_bytes() for path in paths}
                for path, data in before.items():
                    path.write_bytes(change(data))
                try:
                    self.assert_silent("claude", folder, self.tmp / f"data {number}")
                finally:
                    for path, data in before.items():
                        path.write_bytes(data)

        with self.subTest("without its forge"):
            forgeless = self.project("forgeless")
            instructions = forgeless / "CLAUDE.md"
            instructions.write_bytes(re.sub(rb"(?m)^- Forge:.*\n", b"", instructions.read_bytes()))
            self.release("1.2.0", GATE)
            self.assert_reminded("claude", forgeless, self.tmp / "forgeless data")
            self.release("1.3.0", GITHUB_CI)
            self.assert_silent("claude", forgeless, self.tmp / "forgeless data")

        with self.subTest("its own forge's CI file"):
            current = self.project("current")
            self.release("1.4.0", GITHUB_CI)
            self.assert_reminded("claude", current, self.tmp / "current data")

    def test_a_reference_up_to_date_or_newer_is_silent(self):
        project = self.project("project")
        self.release("1.9.0", GATE)
        self.assert_reminded("claude", project, self.tmp / "another machine")
        for version in ("1.9.0", "1.10.0"):
            with self.subTest(reference=version):
                set_reference(project, f"- Set up with skillead {version} (00000000).\n".encode())
                self.assert_silent("claude", project, self.tmp / "data")

    def test_unreadable_memory_never_disturbs_a_session(self):
        project, data = self.project("project"), self.tmp / "data"
        self.release("1.1.0", GATE)
        self.assert_reminded("claude", project, data)
        remembered = list((data / "setup-reminder").iterdir())
        self.assertEqual(len(remembered), 1, "one file per project")
        remembered[0].write_bytes(b"\xff\xfe\x00")
        self.assert_reminded("claude", project, data)
        self.assert_silent("claude", project, data)

        remembered[0].unlink()
        remembered[0].mkdir()
        occupied = self.tmp / "occupied"
        occupied.write_text("", encoding="utf-8")
        for name, folder in (("memory is a folder", data), ("data folder is a file", occupied),
                             ("variable unset", None), ("variable empty", "")):
            for session in (1, 2):
                with self.subTest(name, session=session):
                    self.assert_reminded("claude", project, folder)

        # Like the Microsoft Store's python3: found on the PATH, runs nothing.
        stubs = self.tmp / "stubs"
        stubs.mkdir()
        for name in ("python3", "python", "py"):
            (stubs / name).write_bytes(b"#!/bin/sh\nexit 1\n")
            (stubs / name).chmod(0o755)
        for platform in PLATFORMS:
            with self.subTest("no JSON on stdin", platform=platform):
                self.start(platform, project, self.tmp / "unused", stdin="")
                self.assertEqual(self.reason, "")
            with self.subTest("no Python", platform=platform):
                self.start(platform, project, self.tmp / "unused",
                           path=f"{stubs}{os.pathsep}{os.environ['PATH']}")
                self.assertEqual(self.out, "")


if __name__ == "__main__":
    unittest.main()
