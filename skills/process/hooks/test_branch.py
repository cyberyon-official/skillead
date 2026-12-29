#!/usr/bin/env python3
"""The loop acts on its own branches only: python3 skills/process/hooks/test_branch.py

Each test has a bare repository as `origin` and a clone, where `skillead branch` runs.
"""
import itertools
import re
import subprocess
import sys
import textwrap
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
from test_hooks import HAS_SHELL, HookCase, git  # noqa: E402

RUN = "milestones/1.0.0"
CHECKED = f"{RUN}-checked"


class Branches(HookCase):
    script = HOOKS / "branch.py"

    def setUp(self):
        super().setUp()
        self.numbers = itertools.count(1)
        self.fresh()

    def fresh(self):
        """A new forge and a new clone: colliding names never meet on a case-blind disk."""
        home = self.tmp / f"case-{next(self.numbers)}"
        self.origin, self.repo = home / "origin.git", home / "repo"
        for args in (("init", "-q", "--bare", "-b", "main", str(self.origin)),
                     ("clone", "-q", str(self.origin), str(self.repo))):
            subprocess.run(["git", *args], check=True, capture_output=True)
        git(self.repo, "config", "core.autocrlf", "false")
        L.write_text(self.repo / "app.txt", "code\n")
        git(self.repo, "add", "app.txt")
        git(self.repo, "commit", "-q", "-m", "base")
        git(self.repo, "push", "-q", "origin", "HEAD:refs/heads/main")
        self.base = self.read(self.repo, "rev-parse", "HEAD")

    def read(self, where, *args):
        result = L.git("-c", "user.name=t", "-c", "user.email=t@t", *args, cwd=where)
        self.assertEqual(result.returncode, 0, f"git {args}: {result.stderr}")
        return result.stdout.strip()

    def commit(self, where, *parents):
        """A new commit in one repository only; made in `origin`, the clone lacks it."""
        given = [part for parent in parents for part in ("-p", parent)]
        return self.read(where, "commit-tree", f"{parents[0]}^{{tree}}", *given, "-m", f"commit {next(self.numbers)}")

    def put(self, where, name, commit):
        """Someone else's branch: no `skillead branch` ran."""
        git(where, "update-ref", f"refs/heads/{name}", commit)

    def drop(self, where, name):
        git(where, "update-ref", "-d", f"refs/heads/{name}")

    def heads(self, where):
        listed = self.read(where, "for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/heads")
        return dict(line.split(" ") for line in listed.splitlines())

    def tip(self, name):
        return self.heads(self.origin).get(name, "")

    def branch(self, want, *args, cwd=None):
        self.expect(want, self.script, args=args, cwd=cwd or self.repo)

    def branches(self):
        return self.heads(self.origin), self.heads(self.repo)

    def denied(self, name, *args):
        """Exit 2, and the message gives this very name."""
        self.branch("deny", *args)
        self.assertRegex(self.reason, rf"(?<![\w-]){re.escape(name)}(?![\w/-])", args)

    def refused(self, name, *args):
        """Denied, and no branch moved anywhere."""
        before = self.branches()
        self.denied(name, *args)
        self.assertEqual(self.branches(), before, args)

    def pushed(self, name, commit, cwd=None):
        self.branch("pass", "push", name, commit, cwd=cwd)
        self.assertEqual(self.tip(name), self.read(cwd or self.repo, "rev-parse", commit), name)

    def test_a_milestone_starts_only_on_a_free_name(self):
        names = ("issues/", RUN, CHECKED)
        self.branch("pass", "free", *names)
        self.pushed(RUN, "origin/main")

        for blocking, kind in ((RUN, "forge"), (RUN, "loop"), (CHECKED, "forge"), ("Milestones/1.0.0", "forge"),
                               (f"{RUN}/x", "forge"), (RUN, "local"), ("milestones", "forge"), ("issues", "forge")):
            with self.subTest(blocking=blocking, kind=kind):
                self.fresh()
                where = self.repo if kind == "local" else self.origin
                if kind == "loop":
                    self.pushed(blocking, "origin/main")
                else:
                    self.put(where, blocking, self.base)
                git(self.repo, "fetch", "-q", "origin")  # the clone remembers the branch
                for _ in range(2):
                    self.refused(blocking, "free", *names)
                    for way_out in ("rename", "delete", *(["machine"] if "/" in blocking else [])):
                        self.assertIn(way_out, self.reason.lower())
                self.drop(where, blocking)
                self.branch("pass", "free", *names)
                self.pushed(RUN, "origin/main")
                git(self.repo, "fetch", "-q", "origin")

        git(self.repo, "remote", "set-url", "origin", str(self.tmp / "nowhere"))
        for args in (("free", *names), ("push", RUN, self.base), ("delete", RUN)):
            self.branch("error", *args)
            self.assertTrue(self.reason, args)
            self.assertNotIn("protection", self.reason.lower(), args)

    def test_a_persons_issue_branch_is_never_taken(self):
        names = ("issues/42", "issues/42-t1", "issues/closing", "issues/closing-fix-1")
        for kind in ("local", "forge", "at the default branch", "made anew", "commit on top", "under"):
            self.fresh()
            blocking = {name: f"{name}/x" if kind == "under" else name for name in names}
            for name in names:
                own = self.commit(self.repo, self.base)
                if kind in ("made anew", "commit on top"):
                    self.pushed(name, own)
                if kind == "made anew":
                    self.drop(self.origin, name)
                    self.put(self.origin, "main", self.commit(self.origin, self.tip("main"), own))
                    theirs = self.tip("main")
                elif kind == "at the default branch":
                    theirs = self.base
                elif kind == "local":
                    theirs = self.commit(self.repo, self.base)
                else:
                    theirs = self.commit(self.origin, own if kind == "commit on top" else self.base)
                self.put(self.repo if kind == "local" else self.origin, blocking[name], theirs)
            git(self.repo, "fetch", "-q", "origin", "main")
            lot = self.commit(self.repo, "origin/main")

            before = self.branches()
            for name in names:
                with self.subTest(kind=kind, name=name):
                    self.denied(blocking[name], "free", name)
                    if kind in ("local", "under"):  # no such branch on the forge: nothing to delete
                        self.branch("pass", "delete", name)
                    else:
                        self.denied(name, "delete", name)
                    if kind != "local":
                        self.denied(blocking[name], "push", name, lot)
            self.assertEqual(self.branches(), before, kind)
            self.branch("pass", "free", "issues/43")

            for name in names:
                self.drop(self.repo if kind == "local" else self.origin, blocking[name])
            self.branch("pass", "free", *names)
            self.pushed(names[0], lot)

    def test_the_loops_own_branch_is_pushed_again_and_deleted(self):
        slot = self.repo.parent / "slot-1"
        git(self.repo, "worktree", "add", "-q", "--detach", str(slot))
        git(slot, "commit", "-q", "--allow-empty", "-m", "the lot")
        self.branch("pass", "push", "issues/42", cwd=slot)
        self.assertEqual(self.tip("issues/42"), self.read(slot, "rev-parse", "HEAD"))
        self.pushed("issues/closing", self.commit(self.repo, self.base, self.commit(self.repo, self.base)))
        self.put(self.origin, "agent/issue-41", self.commit(self.origin, self.base))

        for name in ("issues/42", "issues/closing", "agent/issue-41"):
            with self.subTest(name=name):
                moved = self.commit(self.repo, self.base)
                merged = [self.commit(self.repo, self.base)] if name == "issues/closing" else []
                rebased = self.commit(self.repo, moved, *merged)
                self.pushed(name, rebased, cwd=slot)

                # The merge queue adds its merge by hand, from another clone.
                by_hand = self.commit(self.origin, rebased, self.commit(self.origin, self.base))
                self.put(self.origin, name, by_hand)
                if name.startswith("issues/"):
                    self.branch("pass", "free", name)
                git(self.repo, "fetch", "-q", "origin")
                fixed = self.commit(self.repo, by_hand)
                self.pushed(name, fixed, cwd=slot)

                git(self.repo, "update-ref", "-d", f"refs/skillead/{name}")
                self.pushed(name, fixed, cwd=slot)
                self.put(self.origin, name, self.commit(self.origin, fixed, self.commit(self.origin, self.base)))
                if name.startswith("issues/"):
                    self.branch("pass", "free", name)
                for _ in range(2):
                    self.branch("pass", "delete", name)
                    self.assertEqual(self.tip(name), "")

        # The project's own protection refuses: the name is not taken, and waiting changes nothing.
        self.pushed("issues/42", self.commit(self.repo, self.base))
        for rule in ("receive.denyNonFastForwards", "receive.denyDeletes"):
            git(self.origin, "config", rule, "true")
        before = self.branches()
        for args in (("push", "issues/42", self.commit(self.repo, self.base)), ("delete", "issues/42")):
            with self.subTest(refused_by_the_forge=args[0]):
                self.branch("error", *args)
                self.assertEqual(self.branches(), before)
                for told in ("git push", "issues/42", "protection", "pre-push"):
                    self.assertIn(told, self.reason.lower())

    def test_a_delivered_run_deletes_only_its_own_branches(self):
        for run, checked_is_gone, default_merged_later in (
                (RUN, False, False), (RUN, True, True),
                ("loop/2026-10-15-0800-milestone-7", True, False), ("loop/2026-10-15-0800-milestone-7", False, True)):
            with self.subTest(run=run, checked_is_gone=checked_is_gone, default_merged_later=default_merged_later):
                self.fresh()
                checked = f"{run}-checked"
                integrated = self.commit(self.origin, self.base)
                squash = self.commit(self.origin, self.base)
                self.put(self.origin, "main", squash)
                self.put(self.origin, run, self.commit(self.origin, integrated, squash) if default_merged_later
                         else integrated)
                git(self.repo, "fetch", "-q", "origin")
                main_pr_head = self.commit(self.origin, integrated)
                if not checked_is_gone:
                    self.put(self.origin, checked, main_pr_head)
                self.assertNotEqual(L.git("cat-file", "-e", main_pr_head, cwd=self.repo).returncode, 0)

                for name in (run, checked):
                    self.branch("pass", "delete", name, main_pr_head, "origin/main")
                    self.assertEqual(self.tip(name), "")

                self.pushed(run, "origin/main")
                self.refused(run, "delete", run, main_pr_head, "origin/main")
                self.pushed(run, self.commit(self.repo, "origin/main"))
                self.refused(run, "delete", run, main_pr_head, "origin/main")
                before = self.heads(self.origin)
                self.branch("error", "delete", run, "1" * 40, "origin/main")
                self.assertEqual(self.heads(self.origin), before)

    def test_a_kept_milestone_branch_says_why(self):
        for name in (RUN, CHECKED):
            self.fresh()
            main_pr_head = self.commit(self.origin, self.base)
            merged = self.commit(self.origin, self.base, main_pr_head)
            self.put(self.origin, "main", self.commit(self.origin, merged))
            git(self.repo, "fetch", "-q", "origin")

            with self.subTest("a commit that nobody else has", name=name):
                self.put(self.origin, name, self.commit(self.origin, main_pr_head))
                self.refused(name, "delete", name, main_pr_head, "origin/main")
                for told in (r"\bmain PR\b", r"origin/main|`main`|\bdefault branch\b", r"\b(merge|move)\b",
                             r"\bdelete\b"):
                    self.assertRegex(self.reason, rf"(?i){told}")
                self.assertNotRegex(self.reason, r"(?i)\balready\b")
            with self.subTest("beyond the main PR, all of it in the default branch", name=name):
                self.put(self.origin, name, self.tip("main"))
                self.refused(name, "delete", name, main_pr_head, "origin/main")
                for told in (r"\bmain PR\b", r"\balready\b", r"origin/main|`main`|\bdefault branch\b", r"\bdelete\b"):
                    self.assertRegex(self.reason, rf"(?i){told}")
                self.assertNotRegex(self.reason, r"(?i)\bundelivered\b|\bneither\b")

    def test_a_persons_commit_on_the_main_pr_is_merged_before_the_next_push(self):
        for name in (f"{RUN}-delivery", CHECKED):
            with self.subTest(name):
                self.fresh()
                certified = self.commit(self.repo, self.base)
                self.pushed(name, certified)
                certified_again = self.commit(self.repo, certified)
                theirs = self.commit(self.origin, certified)
                # Then the same commit, brought by a merge: it must not read as the merge queue's.
                for added in (theirs, self.commit(self.origin, certified, theirs)):
                    self.put(self.origin, name, added)
                    self.refused(name, "push", name, certified_again)

                git(self.repo, "fetch", "-q", "origin")
                self.pushed(name, self.commit(self.repo, certified_again, added))
                self.read(self.origin, "merge-base", "--is-ancestor", added, name)

    @unittest.skipUnless(HAS_SHELL, "needs a POSIX shell")
    def test_the_builders_recipe_leaves_every_local_branch_alone(self):
        build = L.read_text(HOOKS.parent / "BUILDER.md").split("## Phase `build")[1]
        recipe = textwrap.dedent(re.search(r"```bash\n(.*?)^ *```", build, re.S | re.M)[1])
        for placeholder, value in (("<integration>", RUN), ("<repo>", self.repo.name), ("<s>", "1"), ("<n>", "42")):
            recipe = recipe.replace(placeholder, value)
        slot = self.repo.parent / f"{self.repo.name}-worktrees" / "slot-1"
        self.put(self.repo, "issues/42", self.commit(self.repo, self.base))

        for _ in range(2):
            integrated = self.commit(self.origin, self.base)
            self.put(self.origin, RUN, integrated)
            before = self.heads(self.repo)
            result = L.sh("set -e\n" + recipe, cwd=self.repo, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
            self.assertEqual(self.read(slot, "rev-parse", "HEAD"), integrated)
            self.assertEqual(self.heads(self.repo), before)
            self.assertEqual(self.read(slot, "branch", "--show-current"), "")
            self.assertEqual(self.read(slot, "status", "--porcelain"), "")

            # Another lot leaves its files, and a person's branch, in the slot.
            git(slot, "switch", "-q", "-c", f"theirs-{next(self.numbers)}")
            L.write_text(slot / "app.txt", "changed\n")
            L.write_text(slot / "new.txt", "new\n")


if __name__ == "__main__":
    unittest.main()
