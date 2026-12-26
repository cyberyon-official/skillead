#!/usr/bin/env python3
"""The lot's own tests, run and guarded: python3 skills/process/hooks/test_lot_tests.py"""
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
from test_hooks import HAS_SHELL, HookCase, git  # noqa: E402

PYTHON = f'"{Path(sys.executable).as_posix()}"'
NUMBERED = "".join(f"line {number}\n" for number in range(30))


class LotTests(HookCase):
    script = HOOKS / "lot_tests.py"

    def setUp(self):
        super().setUp()
        self.repo, self.report = self.tmp / "repo", self.tmp / "report"
        self.repo.mkdir()
        self.report.mkdir()
        self.contract = self.report / "contract.md"
        subprocess.run(["git", "init", "-q", "-b", "main", str(self.repo)], check=True)
        for key, value in (("core.autocrlf", "false"), ("user.name", "t"), ("user.email", "t@t")):
            git(self.repo, "config", key, value)
        self.write("app.py", "print('code')\n")
        self.write("tests/test_kept.py", NUMBERED)
        self.write("tests/test_other.py", NUMBERED)
        self.write("samples/order.txt", "one\n")
        self.commit("base")
        git(self.repo, "switch", "-q", "-c", "lot")

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(exist_ok=True)
        L.write_text(target, text)

    def commit(self, message):
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", message)

    def revision(self, name):
        return L.git("rev-parse", name, cwd=self.repo).stdout.strip()

    def write_contract(self, *run_lines):
        L.write_text(self.contract, "\n".join([
            "## Tests", *run_lines,
            "- `tests/test_new.py::test_total` — unit — a wrong total — doubles: none — (N1)", "",
            "## Changed tests", "- `samples/order.txt` — the order gains a line", ""]))

    def run_lot_tests(self, want):
        self.expect(want, self.script, args=["run", str(self.contract)], cwd=self.repo)

    def last_line(self):
        return L.lines(self.report / "lot-tests.log")[-1]

    @unittest.skipUnless(HAS_SHELL, "needs a POSIX shell")
    def test_only_the_lots_own_tests_run(self):
        self.write("tests/test_new.py", "open('ran', 'w').close()\n")
        self.write("tests/test_total.py", "raise AssertionError('expected 3, got 0')\n")
        self.commit("tests")
        ran = self.repo / "ran"
        passing, suite = f"{PYTHON} tests/test_new.py", "pytest"
        tree = self.revision("HEAD^{tree}")
        for run_line, want, last in (
                (f"- Run: `{passing}`", "pass", f"passed {tree}"),
                (f"- Run: `{PYTHON} tests/test_total.py`", "error", f"failed {tree}"),
                ("- Run: none — needs the QA stack", "pass", f"passed {tree}")):
            with self.subTest(run=run_line):
                self.write_contract(run_line)
                self.run_lot_tests(want)
                self.assertEqual((self.last_line(), self.out.splitlines()[-1]), (last, last))
                self.assertEqual("expected 3, got 0" in self.out, want == "error")
                self.assertEqual(ran.exists(), passing in run_line)
                ran.unlink(missing_ok=True)
        self.assertIn("needs the QA stack", self.out)
        for run_lines in ([f"- Run: `{suite}`"], [f"- Run: `{passing} && {suite}`"], []):
            with self.subTest(run=run_lines):
                self.write_contract(*run_lines)
                self.run_lot_tests("deny")
                self.assertIn("Navigator", self.reason)
                self.assertFalse(ran.exists())
                self.assertFalse((self.report / "lot-tests.log").exists())

    @unittest.skipUnless(HAS_SHELL, "needs a POSIX shell")
    def test_a_green_result_belongs_to_the_code_it_ran_on(self):
        self.write_contract(f"- Run: `{PYTHON} tests/test_new.py`")
        self.write("tests/test_new.py", "")
        self.commit("tests")
        self.write("app.py", "print('done')\n")
        self.commit("code")
        self.run_lot_tests("pass")
        self.assertEqual(self.last_line(), f"passed {self.revision('HEAD^{tree}')}")

        git(self.repo, "reset", "-q", "--soft", "main")
        self.commit("squash")
        self.assertEqual(self.last_line(), f"passed {self.revision('HEAD^{tree}')}")

        self.write("app.py", "print('edited')\n")
        self.run_lot_tests("pass")
        self.assertEqual(self.last_line(), "passed, uncommitted changes")
        self.commit("edit")
        self.run_lot_tests("pass")
        self.write("app.py", "print('later')\n")
        self.commit("code nobody tested")
        self.assertNotEqual(self.last_line(), f"passed {self.revision('HEAD^{tree}')}")

    def test_a_test_touched_after_the_navigator_is_named(self):
        def named(*files):
            self.expect("deny" if files else "pass", self.script, args=["guard", str(self.contract), "main"],
                        cwd=self.repo)
            self.assertEqual([line[2:] for line in self.reason.splitlines() if line.startswith("- ")], list(files))
            self.assertEqual("go back to the Navigator" in self.reason, bool(files))

        self.write_contract("- Run: none — this test runs nothing")
        self.write("tests/test_new.py", "new\n")
        self.write("tests/test_kept.py", NUMBERED.replace("line 25\n", "lot 25\n"))
        self.commit("the Navigator's tests")
        L.write_text(self.report / "tests.md", f"Commit: {self.revision('HEAD')}\n")
        named()

        for path, text in (("tests/test_new.py", "bent\n"), ("tests/test_added.py", "added\n"),
                           ("tests/test_other.py", None), ("samples/order.txt", "two\n")):
            with self.subTest(path=path):
                if text is None:
                    (self.repo / path).unlink()
                else:
                    self.write(path, text)
                named(path)
                git(self.repo, "reset", "-q", "--hard")
                git(self.repo, "clean", "-fdq")

        self.write("app.py", "print('done')\n")
        named()
        self.commit("code")
        named()
        git(self.repo, "reset", "-q", "--soft", "main")
        self.commit("squash")
        named()

        git(self.repo, "switch", "-q", "main")
        based = "a new first line\n" + NUMBERED.replace("line 3\n", "base 3\n")
        self.write("tests/test_kept.py", based)
        self.write("tests/test_other.py", based)
        self.commit("the base changes both files")
        git(self.repo, "switch", "-q", "lot")
        git(self.repo, "rebase", "-q", "main")
        named()
        self.write("tests/test_other.py", based + "bent\n")
        self.commit("a test edited after the rebase")
        named("tests/test_other.py")

        (self.report / "tests.md").unlink()
        named("tests/test_kept.py", "tests/test_new.py", "tests/test_other.py")


if __name__ == "__main__":
    unittest.main()
