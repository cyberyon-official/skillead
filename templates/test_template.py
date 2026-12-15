#!/usr/bin/env python3
"""Checks skills/initialize/new_project.py and the template: python3 templates/test_template.py"""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]


def generate(target, *args):
    return subprocess.run([sys.executable, str(REPO / "skills" / "initialize" / "new_project.py"), str(target), *args],
                          capture_output=True, text=True, encoding="utf-8")


def guards(target):
    return subprocess.run([sys.executable, str(target / "ci" / "check.py"), "--guards"], cwd=target,
                          capture_output=True, text=True, encoding="utf-8")


class Template(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def test_fresh_project_is_green(self):
        for forge in ("github", "gitlab"):
            target = self.tmp / forge
            self.assertEqual(generate(target, "--name", "Démo", "--forge", forge, "--mode", "automerge").returncode, 0)
            leftovers = [p for p in target.rglob("*") if p.is_file() and ".git" not in p.parts
                         and "{{" in p.read_text(encoding="utf-8", errors="ignore")]
            self.assertEqual(leftovers, [], "placeholders left")
            self.assertIn("loop-issues: automerge", (target / "CLAUDE.md").read_text(encoding="utf-8"))
            self.assertEqual((target / ".github").exists(), forge == "github")
            self.assertEqual((target / ".gitlab-ci.yml").exists(), forge == "gitlab")
            check = subprocess.run([sys.executable, str(target / "ci" / "check.py")], cwd=target,
                                   capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_project_type_changes_only_its_own_files(self):
        def tree(target):
            return {path.relative_to(target).as_posix(): path.read_bytes() for path in target.rglob("*")
                    if path.is_file() and not {".git", "__pycache__"} & set(path.parts)}

        profile, design = ".claude/loop-issues.json", "DESIGN.md"
        for forge in ("github", "gitlab"):
            args = ("--name", "Démo", "--forge", forge)
            untyped = self.tmp / forge
            self.assertEqual(generate(untyped, *args).returncode, 0)
            before = tree(untyped)
            template = (REPO / "templates" / "project" / design).read_text(encoding="utf-8")
            self.assertEqual(before[design].decode("utf-8"), template.replace("{{PROJECT}}", "Démo"))
            self.assertEqual(json.loads(before[profile])["frontend"], "")

            for project_type, changed in (("web", [profile]), ("app", []), ("headless", [design])):
                with self.subTest(forge=forge, type=project_type):
                    target = self.tmp / f"{forge}-{project_type}"
                    self.assertEqual(generate(target, *args, "--type", project_type).returncode, 0)
                    typed = tree(target)
                    self.assertEqual(sorted(typed), sorted(before))
                    self.assertEqual([name for name in sorted(typed) if typed[name] != before[name]], changed)
                    if project_type == "web":
                        frontend = json.loads(typed[profile])["frontend"]
                        self.assertRegex("src/components/Button.tsx", frontend)
                        self.assertIsNone(re.search(frontend, "backend/models.py"))
                    if project_type == "headless":
                        title = before[design].decode("utf-8").split("\n", 1)[0]
                        self.assertEqual(typed[design].decode("utf-8"), f"{title}\n\nNo interface.\n")
                    check = subprocess.run([sys.executable, str(target / "ci" / "check.py")], cwd=target,
                                           capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

            for project_type in ("web", "headless"):
                self.assertEqual(generate(untyped, *args, "--type", project_type).returncode, 0)
                self.assertEqual(tree(untyped), before, f"{project_type}: an existing file changed")

    def test_unknown_project_type_writes_nothing(self):
        target = self.tmp / "typo"
        result = generate(target, "--type", "desktop")
        self.assertNotEqual(result.returncode, 0)
        for project_type in ("web", "app", "headless"):
            self.assertIn(project_type, result.stderr.split("invalid choice")[1])
        self.assertFalse(target.exists())

    def test_existing_files_are_never_overwritten(self):
        target = self.tmp / "old"
        target.mkdir()
        (target / "README.md").write_text("# Mine\n", encoding="utf-8")
        result = generate(target)
        self.assertEqual(result.returncode, 0)
        self.assertEqual((target / "README.md").read_text(encoding="utf-8"), "# Mine\n")
        self.assertIn("README.md", result.stdout)
        self.assertFalse((target / ".git").exists(), "no git init in an existing directory")

    def test_dry_run_changes_nothing(self):
        target = self.tmp / "dry"
        target.mkdir()
        (target / "README.md").write_text("# Mine\n", encoding="utf-8")
        result = generate(target, "--dry-run")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([p.name for p in target.iterdir()], ["README.md"], "dry run wrote files")
        self.assertIn("+ CLAUDE.md", result.stdout)
        self.assertIn("README.md", result.stdout.split("Already present")[1])

    def test_guards_catch_a_dated_rule(self):
        target = self.tmp / "dated"
        generate(target, "--no-git")
        with open(target / "PRODUCT.md", "a", encoding="utf-8") as f:
            f.write("- Changed on 16/09/2026, see #12.\n")
        check = guards(target)
        self.assertEqual(check.returncode, 1)
        self.assertIn("PRODUCT.md", check.stdout + check.stderr)

    def test_guards_hold_the_adr_lifecycle(self):
        target = self.tmp / "adrs"
        generate(target)
        save = ("git add -A && git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false"
                " commit -q --no-verify -m save")
        adr = target / "docs" / "adr"
        first, second, third, index = "0001-record-architecture-decisions.md", "0002-b.md", "0003-c.md", "README.md"

        (adr / second).write_text("# 0002 — B\n\nStatus: Accepted\n\nSee [gone](gone.md).\n", encoding="utf-8")
        with open(adr / index, "a", encoding="utf-8") as f:
            f.write(f"| [0002]({second}) | B | Accepted |\n")
        subprocess.run(save, shell=True, cwd=target, check=True, capture_output=True)
        check = guards(target)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

        for name in (first, second, index):
            text = (adr / name).read_text(encoding="utf-8")
            (adr / name).write_text(text.replace("Accepted", "Superseded by 0003"), encoding="utf-8")
        (adr / third).write_text("# 0003 — C\n\nStatus: Accepted\n\nSupersedes 0001, 0002\n\nOne reason.\n",
                                 encoding="utf-8")
        with open(adr / index, "a", encoding="utf-8") as f:
            f.write(f"| [0003]({third}) | C | Accepted |\n")

        # 0003 is uncommitted: its Supersedes line is not frozen yet.
        for names, old, new, message in [
            ((first, index), "Superseded by 0003", "Deprecated", f"{first}: status is"),
            ((index,), "Superseded by 0003", "Accepted", f"{first}: its row"),
            ((first, second, index), "Superseded by 0003", "Superseded by 0009", "('0001', '0009')"),
            ((third,), "Supersedes 0001, 0002", "Supersedes 0002", "('0001', '0003')"),
            ((third,), "Supersedes 0001, 0002", "Supersedes 0001, 0002, 0009", "('0009', '0003')"),
            ((third,), "Supersedes 0001, 0002", "Supersedes: 0001, 0002", f"{third}: a \"Supersedes\" line"),
            ((first,), "Agents and humans", "Humans", f"{first}: accepted, its body is frozen"),
            ((first, index), "Superseded by 0003", "Proposed", f"{first}: was accepted"),
            ((third,), "One reason.", "See #12.", "issue or MR number « #12 »"),
            ((third,), "One reason.", "Since 2026-01-02.", "date « 2026-01-02 »"),
        ]:
            with self.subTest(files=names, new=new):
                before = {name: (adr / name).read_text(encoding="utf-8") for name in names}
                for name, text in before.items():
                    (adr / name).write_text(text.replace(old, new), encoding="utf-8")
                check = guards(target)
                for name, text in before.items():
                    (adr / name).write_text(text, encoding="utf-8")
                self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
                self.assertIn(message, check.stdout + check.stderr)

        subprocess.run(save, shell=True, cwd=target, check=True, capture_output=True)
        check = guards(target)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

        text = (adr / first).read_text(encoding="utf-8")
        (adr / first).write_text(text.replace("Agents and humans", "Humans"), encoding="utf-8")
        subprocess.run(save, shell=True, cwd=target, check=True, capture_output=True)
        check = guards(target)
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn(f"{first}: accepted, its body is frozen", check.stdout + check.stderr)

    def test_repo_and_template_share_the_adr_rules(self):
        project = REPO / "templates" / "project"
        for name in ("docs/adr/0000-template.md", "ci/guards/test_repo_rules.py", "docs/adr/README.md"):
            # The rows of the index are each project's own.
            ours, theirs = ((root / name).read_text(encoding="utf-8").split("\n| No. |")[0]
                            for root in (REPO, project))
            self.assertEqual(ours, theirs, f"{name}: differs from templates/project/{name}")


if __name__ == "__main__":
    unittest.main()
