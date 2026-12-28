#!/usr/bin/env python3
"""Checks skills/setup/new_project.py and the template: python3 templates/test_template.py"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "ci"))
sys.path.insert(0, str(REPO / "skills" / "setup"))
from check import shell_argv  # noqa: E402
from new_project import PROJECT_OWNED  # noqa: E402

REFERENCE_LINE = re.compile(r"(?m)^- Set up with skillead .*$")


def generate(target, *args):
    return subprocess.run([sys.executable, str(REPO / "skills" / "setup" / "new_project.py"), str(target), *args],
                          capture_output=True, text=True, encoding="utf-8")


def guards(target):
    return subprocess.run([sys.executable, str(target / "ci" / "check.py"), "--guards"], cwd=target,
                          capture_output=True, text=True, encoding="utf-8")


def save(target):
    subprocess.run("git add -A && git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false"
                   " commit -q --no-verify -m save", shell=True, cwd=target, check=True, capture_output=True)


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
            instructions = (target / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn("loop-issues: automerge", instructions)
            self.assertIn("`/skillead:milestone`", instructions)
            self.assertEqual((target / ".github").exists(), forge == "github")
            self.assertEqual((target / ".gitlab-ci.yml").exists(), forge == "gitlab")
            ci, setting = {"github": (".github/workflows/ci.yml", "fetch-depth: 0"),
                           "gitlab": (".gitlab-ci.yml", 'GIT_DEPTH: "0"')}[forge]
            self.assertIn(setting, (target / ci).read_text(encoding="utf-8"), "the ADR guard needs the history")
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

    def test_rerun_tells_identical_files_from_different_ones(self):
        target = self.tmp / "rerun"
        options = ("--name", "Démo", "--forge", "gitlab", "--type", "web", "--mode", "automerge",
                   "--default-branch", "dev", "--no-git")
        generate(target, *options)
        names = {path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()}
        for name in names:
            (target / name).write_bytes((target / name).read_bytes().replace(b"\n", b"\r\n"))
        for edited in (set(), {"docs/testing.md"}):
            for name in edited:
                with open(target / name, "ab") as f:
                    f.write(b"- Mine.\r\n")
            before = {name: (target / name).read_bytes() for name in names}
            for dry_run in ((), ("--dry-run",)):
                with self.subTest(edited=edited, dry_run=dry_run):
                    identical, _, different = generate(target, *options, *dry_run).stdout.partition("different from")
                    self.assertEqual(set(re.findall(r"(?m)^  (\S+)$", identical)), names - edited)
                    self.assertEqual(set(re.findall(r"(?m)^  (\S+)$", different)), edited)
                    self.assertEqual({path.relative_to(target).as_posix(): path.read_bytes()
                                      for path in target.rglob("*") if path.is_file()}, before)

    def test_only_the_selected_absent_files_are_written(self):
        target = self.tmp / "only"
        generate(target, "--forge", "gitlab")
        accepted, refused, edited = (target / name for name in ("docs/testing.md", "docs/tests-e2e.md", "README.md"))
        accepted.unlink()
        refused.unlink()
        edited.write_text("# Mine\n", encoding="utf-8")

        typo = generate(target, "--forge", "gitlab", "--only", "docs/testing.md", "--only", "docs/nope.md")
        self.assertNotEqual(typo.returncode, 0)
        self.assertIn("docs/testing.md", typo.stderr)
        self.assertFalse(accepted.exists())

        other = generate(target, "--forge", "gitlab", "--only", "docs/testing.md", "--only", ".github/workflows/ci.yml")
        self.assertNotEqual(other.returncode, 0)
        self.assertIn("--only .github/workflows/ci.yml: the chosen forge is gitlab", other.stderr)
        self.assertFalse(accepted.exists())

        generate(target, "--forge", "gitlab", "--only", "docs/testing.md", "--only", "README.md")
        self.assertTrue(accepted.exists())
        self.assertFalse(refused.exists())
        self.assertEqual(edited.read_text(encoding="utf-8"), "# Mine\n")

        generate(target, "--forge", "gitlab")
        self.assertTrue(refused.exists())
        self.assertFalse((target / ".github").exists())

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
        adr = target / "docs" / "adr"
        first, second, third, index = "0001-record-architecture-decisions.md", "0002-b.md", "0003-c.md", "README.md"

        (adr / second).write_text("# 0002 — B\n\nStatus: Accepted\n\nSee [gone](gone.md).\n", encoding="utf-8")
        with open(adr / index, "a", encoding="utf-8") as f:
            f.write(f"| [0002]({second}) | B | Accepted |\n")
        save(target)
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

        save(target)
        check = guards(target)
        self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

        text = (adr / first).read_text(encoding="utf-8")
        (adr / first).write_text(text.replace("Agents and humans", "Humans"), encoding="utf-8")
        save(target)
        check = guards(target)
        self.assertEqual(check.returncode, 1, check.stdout + check.stderr)
        self.assertIn(f"{first}: accepted, its body is frozen", check.stdout + check.stderr)

    def test_adr_guard_says_when_it_cannot_compare(self):
        def status(old, new):
            for name in ("0001-record-architecture-decisions.md", "README.md"):
                path = origin / "docs" / "adr" / name
                path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")

        def add_second(target):
            adr = target / "docs" / "adr"
            (adr / "0002-b.md").write_text("# 0002 — B\n\nStatus: Accepted\n\nSupersedes 0001\n" if target == origin
                                           else "# 0002 — B\n\nStatus: Accepted\n", encoding="utf-8")
            with open(adr / "README.md", "a", encoding="utf-8") as f:
                f.write("| [0002](0002-b.md) | B | Accepted |\n")

        def commit(number):
            (origin / "note.txt").write_text(str(number), encoding="utf-8")
            save(origin)

        def clone(name, depth):
            subprocess.run(["git", "clone", "-q", "--depth", str(depth), origin.as_uri(), str(self.tmp / name)],
                           check=True, capture_output=True)
            return self.tmp / name

        def expect(target, *words):
            check = guards(target)
            output = check.stdout + check.stderr
            self.assertEqual(check.returncode, 1 if words else 0, output)
            for word in words:
                self.assertIn(word, output)

        generate(self.tmp / "no-git", "--no-git")
        expect(self.tmp / "no-git")

        origin = self.tmp / "origin"
        generate(origin)
        expect(origin)  # no commit yet
        status("| Accepted", "| Proposed")
        status("Status: Accepted", "Status: Proposed")
        commit(1)
        commit(2)
        partial = "0001-record-architecture-decisions.md: this checkout has only part of the history"
        expect(clone("proposed", 1), partial, "git fetch --unshallow")
        status("| Proposed", "| Accepted")
        status("Status: Proposed", "Status: Accepted")
        commit(3)
        expect(origin)  # no remote
        holding = clone("holding", 2)
        add_second(holding)
        expect(holding)

        commit(4)
        expect(clone("accepted", 1), partial, "git fetch --unshallow")
        status("| Accepted", "| Superseded by 0002")
        status("Status: Accepted", "Status: Superseded by 0002")
        add_second(origin)
        commit(5)
        superseded = clone("superseded", 1)
        expect(superseded, partial)
        subprocess.run(["git", "fetch", "-q", "--unshallow"], cwd=superseded, check=True, capture_output=True)
        expect(superseded)

        with mock.patch.dict(os.environ, {"PATH": ""}):
            expect(origin, "git did not start", "no accepted ADR was compared", "Install git")

        with open(origin / ".git" / "config", "a", encoding="utf-8") as f:
            f.write("[\n")
        expect(origin, "git could not answer", "bad config", "run the guards again")

    def test_unreadable_template_file_stops_before_any_write(self):
        plugin, target = self.tmp / "plugin", self.tmp / "target"
        for folder in ("skills/setup", "templates/project"):
            shutil.copytree(REPO / folder, plugin / folder, ignore=shutil.ignore_patterns("__pycache__"))
        (plugin / "templates/project/zz.bin").write_bytes(b"\xff\x00")
        result = subprocess.run([sys.executable, str(plugin / "skills/setup/new_project.py"), str(target)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("zz.bin: not a UTF-8 text", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertFalse(target.exists())

    def test_the_reference_is_written_once_and_offered_when_it_differs(self):
        target = self.tmp / "project"
        generate(target)
        instructions = target / "CLAUDE.md"
        fresh = instructions.read_text(encoding="utf-8")
        version = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        found = REFERENCE_LINE.findall(fresh)
        self.assertEqual(len(found), 1, "a new project has one reference")
        installed = found[0]
        self.assertRegex(installed, rf"^- Set up with skillead {re.escape(version)} \([0-9a-f]{{8}}\)\.$")
        self.assertEqual(fresh.rstrip("\n").splitlines()[-1], installed, "the last line of the Agent loop section")

        for label, text, offered in (("up to date", fresh, False),
                                     ("missing", fresh.replace(installed + "\n", ""), True),
                                     ("older", fresh.replace(installed, "- Set up with skillead 0.1.0 (00000000)."),
                                      True)):
            with self.subTest(reference=label):
                instructions.write_text(text, encoding="utf-8")
                result = generate(target, "--dry-run")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(installed in result.stdout, offered, result.stdout)
                self.assertEqual(instructions.read_text(encoding="utf-8"), text)
                check = guards(target)
                self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

        existing = self.tmp / "existing"
        existing.mkdir()
        own = b"# Mine\n\nCaf\xe9.\n"
        (existing / "CLAUDE.md").write_bytes(own)
        for options in (("--dry-run",), ()):
            with self.subTest("a repository with its own CLAUDE.md", options=options):
                result = generate(existing, *options)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertIn(installed, result.stdout)
                self.assertEqual((existing / "CLAUDE.md").read_bytes(), own)

    def test_an_older_plugin_writes_nothing_in_a_newer_project(self):
        target = self.tmp / "newer"
        generate(target, "--no-git")
        instructions = target / "CLAUDE.md"
        text = REFERENCE_LINE.sub("", instructions.read_text(encoding="utf-8")).rstrip("\n")
        instructions.write_text(f"{text}\n- Set up with skillead 999.0.0 (00000000).\n", encoding="utf-8")
        (target / "docs" / "testing.md").unlink()
        before = {path: path.read_bytes() for path in target.rglob("*") if path.is_file()}
        version = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        for options in (("--dry-run",), ()):
            with self.subTest(options=options):
                result = generate(target, *options)
                output = result.stdout + result.stderr
                self.assertNotEqual(result.returncode, 0, output)
                for word in ("999.0.0", version, "update"):
                    self.assertIn(word, output.lower())
                self.assertNotIn("docs/testing.md", output)
                self.assertNotIn("Traceback", output)
                self.assertEqual({path: path.read_bytes() for path in target.rglob("*") if path.is_file()}, before)

    def test_the_files_setup_never_proposes_are_the_ones_its_skill_names(self):
        skill = (REPO / "skills" / "setup" / "SKILL.md").read_text(encoding="utf-8")
        row = re.search(r"(?m)^ *\| (`ci/gates\.json`[^|]*)\|", skill)
        self.assertIsNotNone(row, "setup's table has no row for the project's own files")
        # The row also names the numbered ADRs, "from `0001` on".
        self.assertEqual(PROJECT_OWNED, set(re.findall(r"`([^`]+)`", row[1])) - {"0001"})
        for name in PROJECT_OWNED:
            self.assertTrue((REPO / "templates" / "project" / name).is_file(), name)

    def test_old_adrs_have_a_way_back_to_green(self):
        dated, clean = "Since 2026-01-02, see #12.", "One reason."
        example = "```\nSupersedes 0002\n\nSupersedes NNNN\n\nSupersedes 0001\n```"
        malformed = "Supersedes: 0002\n\nSupersedes the earlier habit."

        def write(target, number, status, body, title=" — X"):
            """Writes the ADR and its row in the index."""
            adr = target / "docs" / "adr"
            (adr / f"{number}-x.md").write_text(f"# {number}{title}\n\nStatus: {status}\n\n{body}\n", encoding="utf-8")
            rows = [row for row in (adr / "README.md").read_text(encoding="utf-8").splitlines()
                    if f"({number}-x.md)" not in row]
            rows.append(f"| [{number}]({number}-x.md) | X | {status} |")
            (adr / "README.md").write_text("\n".join(rows) + "\n", encoding="utf-8")

        def red(target, guard, words):
            check = guards(target)
            output = check.stdout + check.stderr
            self.assertEqual(check.returncode, 1, output)
            self.assertIn(guard, output)
            self.assertIn(words, output)
            return output

        history, indexed = "test_rules_have_no_history", "test_adrs_are_indexed"
        # label, ADRs, committed, correction ("edited" or "committed"), guard or line it quotes, words,
        # ADRs the message asks for
        for label, adrs, committed, correction, guard, words, fix in [
            ("two dated", [("0002", "Accepted", dated), ("0003", "Accepted", dated)], True, None,
             history, "supersede it",
             [("0002", "Superseded by 0004", dated), ("0003", "Superseded by 0004", dated),
              ("0004", "Accepted", f"Supersedes 0002, 0003\n\n{clean}")]),
            ("corrected", [("0002", "Accepted", dated)], True, "edited", indexed, "its body is frozen",
             [("0002", "Superseded by 0003", dated), ("0003", "Accepted", f"Supersedes 0002\n\n{clean}")]),
            ("correction committed", [("0002", "Accepted", dated)], True, "committed", indexed, "its body is frozen",
             [("0002", "Superseded by 0003", dated), ("0003", "Accepted", f"Supersedes 0002\n\n{clean}")]),
            ("frozen without its line", [("0002", "Superseded by 0003", clean), ("0003", "Accepted", clean)], True,
             None, indexed, "supersedes both",
             [("0002", "Superseded by 0004", clean), ("0003", "Superseded by 0004", clean),
              ("0004", "Accepted", f"Supersedes 0002, 0003\n\n{clean}")]),
            ("uncommitted without its line", [("0002", "Superseded by 0003", clean), ("0003", "Accepted", clean)],
             False, None, indexed, "add it", [("0003", "Accepted", f"Supersedes 0002\n\n{clean}")]),
            ("accepted, uncommitted", [("0002", "Accepted", dated)], False, None,
             history, "correct it in place", [("0002", "Accepted", clean)]),
            ("proposed", [("0002", "Proposed", dated)], True, None,
             history, "correct it in place", [("0002", "Proposed", clean)]),
            ("malformed line", [("0002", "Accepted", "Supersedes: 0001")], True, "edited", indexed,
             "its body is frozen",
             [("0002", "Superseded by 0003", "Supersedes: 0001"),
              ("0003", "Accepted", f"Supersedes 0002\n\n{clean}")]),
            ("malformed title", [("0002", "Superseded by 0003", clean),
                                 ("0003", "Accepted", "Supersedes 0002", ": X")], True, None, indexed,
             "Correct it in place. But an ADR already committed as Accepted is frozen: leave its text, supersede it.",
             [("0003", "Superseded by 0004", "Supersedes 0002", ": X"),
              ("0004", "Accepted", f"Supersedes 0003\n\n{clean}")]),
            ("malformed link", [("0002", "Superseded by 0003", clean), ("0003", "Accepted", malformed)], True, None,
             "Supersedes: 0002", "supersede it too",
             [("0002", "Superseded by 0004", clean), ("0003", "Superseded by 0004", malformed),
              ("0004", "Accepted", f"Supersedes 0002, 0003\n\n{clean}")]),
            ("proposed successor", [("0002", "Superseded by 0003", clean),
                                    ("0003", "Superseded by 0004", "Supersedes 0002"),
                                    ("0004", "Proposed", "Supersedes 0003")], True, None,
             "0002 -> 0003\n0003 -> 0004", "accept it", [("0004", "Accepted", "Supersedes 0003")]),
            ("own successor", [("0002", "Superseded by 0002", "Supersedes 0002")], True, None,
             "0002 -> 0002", "in force", [("0002", "Accepted", clean)]),
            ("loop", [("0002", "Superseded by 0003", "Supersedes 0003"),
                      ("0003", "Superseded by 0002", "Supersedes 0002")], True, None,
             "0002 -> 0003\n0003 -> 0002", "in force", [("0002", "Superseded by 0003", clean),
                                                       ("0003", "Accepted", "Supersedes 0002")]),
            ("fenced link", [("0002", "Superseded by 0003", clean), ("0003", "Accepted", example)], False, None,
             indexed, "('0002', '0003')", [("0003", "Accepted", f"Supersedes 0002\n\n{example}")]),
        ]:
            with self.subTest(start=label):
                target = self.tmp / label.replace(" ", "-")
                generate(target)
                for adr in adrs:
                    write(target, *adr)
                if committed:
                    save(target)
                if correction:
                    write(target, "0002", "Accepted", clean)
                if correction == "committed":
                    save(target)
                output = red(target, guard, words)
                if correction:
                    printed = re.search(r'git checkout ([0-9a-f]+) -- "(.+)"', output)
                    self.assertIsNotNone(printed, output)
                    subprocess.run(["git", "checkout", printed[1], "--", printed[2]],
                                   cwd=target, check=True, capture_output=True)
                    red(target, "is frozen: leave its text", "supersede it")
                for adr in fix:
                    write(target, *adr)
                check = guards(target)
                self.assertEqual(check.returncode, 0, check.stdout + check.stderr)

    def test_gate_lines_are_delivered_before_the_next_command_runs(self):
        target = self.tmp / "display"
        generate(target, "--no-git")
        red_command = "cp output.txt second.txt && echo $((40 + 2)) && exit 3"
        (target / "ci" / "gates.json").write_text(json.dumps({"steps": [
            {"name": "first", "run": "cp output.txt first.txt"},
            {"name": "lint", "run": ""},
            {"name": "second", "run": red_command},
        ]}), encoding="utf-8")
        # Copies at import: unittest flushes the output after the first test.
        (target / "ci" / "guards" / "test_probe.py").write_text(
            "import shutil\nshutil.copy('output.txt', 'guards.txt')\n", encoding="utf-8")
        env = {name: value for name, value in os.environ.items() if name != "PYTHONUNBUFFERED"}
        with open(target / "output.txt", "wb") as output:
            check = subprocess.run([sys.executable, str(target / "ci" / "check.py")], cwd=target, env=env,
                                   stdout=output, stderr=subprocess.STDOUT)

        first, second, at_guards, final = ((target / f"{name}.txt").read_text(encoding="utf-8")
                                           for name in ("first", "second", "guards", "output"))
        self.assertIn("→ first\n", first)
        self.assertNotIn("✓ first", first)
        self.assertRegex(second, r"(?s)✓ first .*→ second\n")
        self.assertRegex(at_guards, r"(?s)✗ second .*— guards")
        self.assertIn("· lint: no command", final)
        self.assertNotIn("→ lint", final)
        self.assertRegex(final, r"✗ second \(exit 3, \d+ s\): " + re.escape(red_command) + r"\n    42\n")
        self.assertIn("RED: second", final)
        self.assertEqual(check.returncode, 1, final)

    def test_plombir_project_gets_a_pipeline_that_follows_the_merge_gate(self):
        target, tools = self.tmp / "plombir", self.tmp / "bin"
        result = generate(target, "--forge", "plombir", "--no-git")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Forge: plombir.", (target / "CLAUDE.md").read_text(encoding="utf-8"))
        self.assertFalse((target / ".github").exists())
        self.assertFalse((target / ".gitlab-ci.yml").exists())

        # In the job's container, .git points to a folder that is not mounted.
        (target / ".git").write_text(f"gitdir: {(self.tmp / 'missing').as_posix()}\n", encoding="utf-8")
        tools.mkdir()
        python3 = tools / "python3"
        python3.write_bytes(f'#!/bin/sh\nexec "{Path(sys.executable).as_posix()}" "$@"\n'.encode("utf-8"))
        python3.chmod(0o755)
        env = {**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"}
        pipeline = (target / ".plombir-git-ci.yml").read_text(encoding="utf-8")
        script = "\n".join(["set -e", *re.findall(r"(?m)^    - (.+)$", pipeline)])

        def run_pipeline():
            job = subprocess.run(shell_argv(script), cwd=target, env=env, capture_output=True,
                                 text=True, encoding="utf-8")
            return job.returncode, job.stdout + job.stderr

        code, output = run_pipeline()
        self.assertEqual(code, 0, output)

        (target / "ci" / "gates.json").write_text(
            json.dumps({"steps": [{"name": "broken-step", "run": "exit 1"}]}), encoding="utf-8")
        code, output = run_pipeline()
        self.assertNotEqual(code, 0, output)
        self.assertIn("RED: broken-step", output)

    def test_repo_and_template_share_their_files(self):
        project = REPO / "templates" / "project"
        for name in ("docs/adr/0000-template.md", "ci/guards/test_repo_rules.py", "docs/adr/README.md",
                     "ci/check.py"):
            # The rows of the index are each project's own.
            ours, theirs = ((root / name).read_text(encoding="utf-8").split("\n| No. |")[0]
                            for root in (REPO, project))
            self.assertEqual(ours, theirs, f"{name}: differs from templates/project/{name}")


if __name__ == "__main__":
    unittest.main()
