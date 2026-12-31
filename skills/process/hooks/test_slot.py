#!/usr/bin/env python3
"""A free slot loses its build output, and nothing else: python3 skills/process/hooks/test_slot.py

Each test has a throwaway main repository, its linked worktrees `slot-1`,
`slot-2` and `loop-2026-01-01`, and a folder outside them all.
"""
import contextlib
import itertools
import json
import os
import shutil
import stat
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
import slot  # noqa: E402
from test_hooks import HAS_SHELL, HookCase, git  # noqa: E402

WINDOWS = os.name == "nt"
LOOP = "loop-2026-01-01"
DISK_REFUSAL = "disk: 1 GB free < 20 GB"


def long(path):
    """The path in the form that Windows accepts past 260 characters."""
    return "\\\\?\\" + os.path.abspath(path) if WINDOWS else str(path)


def put(path, content="kept\n"):
    os.makedirs(long(path.parent), exist_ok=True)
    with open(long(path), "wb") as file:
        file.write(content if isinstance(content, bytes) else content.encode())


def link(path, target):
    """A link to a folder; on Windows a junction, which needs no privilege."""
    if WINDOWS:
        subprocess.run(["cmd", "/c", "mklink", "/J", str(path), str(target)], check=True, capture_output=True)
    else:
        path.symlink_to(target, target_is_directory=True)


@contextlib.contextmanager
def undeletable(folder):
    """The folder's `out.txt` cannot be deleted inside the block."""
    if WINDOWS:
        with open(folder / "out.txt", "rb"):
            yield
        return
    folder.chmod(0o555)
    try:
        yield
    finally:
        folder.chmod(0o755)


class SlotClear(HookCase):
    script = HOOKS / "slot.py"

    def setUp(self):
        super().setUp()
        self.numbers = itertools.count(1)
        self.fresh("target")

    def tearDown(self):
        def retry_writable(function, path, _):
            os.chmod(path, stat.S_IRWXU)
            function(path)

        shutil.rmtree(long(self.tmp), onerror=retry_writable)
        super().tearDown()

    def fresh(self, *declared):
        """New worktrees, slot 1 free, these folders declared."""
        self.home = self.tmp / f"case-{next(self.numbers)}"
        self.repo, self.wts, self.outside = (self.home / name for name in ("repo", "wts", "outside"))
        self.state, self.slot = self.home / "state.md", self.wts / "slot-1"
        self.wts.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True, capture_output=True)
        git(self.repo, "config", "core.autocrlf", "false")
        git(self.repo, "config", "core.longpaths", "false")
        put(self.repo / ".gitignore", "target/\ndist/\ncache/\nlinked\n*.log\n")
        git(self.repo, "add", ".gitignore")
        git(self.repo, "commit", "-q", "-m", "base")
        for name in ("slot-1", "slot-2", LOOP):
            git(self.repo, "worktree", "add", "-q", "--detach", str(self.wts / name))
            put(self.wts / name / "target" / "out.txt")
        put(self.outside / "inner" / "file.txt")
        self.declare(build_output=list(declared))
        L.write_text(self.state, "slot 1: free\n")

    def declare(self, **profile):
        put(self.repo / ".claude" / L.PROFILE_NAME, json.dumps(profile))

    def clear(self, want, number="1"):
        self.expect(want, self.script, args=("clear", str(self.state), str(self.wts), number), cwd=self.repo)

    def files(self, but=None):
        """{path: content} of the case's files, Git's own and the folder `but` left out."""
        found = {}
        for folder, folders, names in os.walk(long(self.home)):
            folders[:] = [name for name in folders
                          if name != ".git" and (but is None or os.path.join(folder, name) != long(but))]
            for name in names:
                path = os.path.join(folder, name)
                with open(path, "rb") as file:
                    found[os.path.relpath(path, long(self.home))] = file.read()
        return found

    def assert_gone(self, folder):
        self.assertFalse(os.path.lexists(folder), f"{folder.name} is still there")

    def refused(self, path, rule):
        """The one refusal line names the path and its rule."""
        self.assertEqual(len(self.reason.splitlines()), 1, self.reason)
        self.assertIn(path, self.reason.replace("\\", "/"))
        self.assertRegex(self.reason, rf"(?i){rule}")

    def test_a_free_slot_loses_its_build_output_and_no_other_worktree_does(self):
        self.fresh("target/", "dist", "cache/sub")
        target = self.slot / "target"
        put(target / "read-only.txt")
        os.chmod(target / "read-only.txt", stat.S_IREAD)
        put(target / ("a" * 100) / ("b" * 100) / ("c" * 100) / "deep.txt")
        link(target / "elsewhere", self.outside)
        put(self.slot / "cache" / "not-declared.txt")
        L.write_text(self.state, "slot 1: free\nslot 11: #5 build-1\n")
        kept = self.files(but=target)
        # Git ignores all of `cache`: deleting `cache/sub` must not take its neighbours.
        put(self.slot / "cache" / "sub" / "out.txt")

        self.clear("pass")

        self.assertEqual((self.out, self.reason), ("", ""))
        self.assert_gone(target)
        self.assert_gone(self.slot / "cache" / "sub")
        self.assertEqual(self.files(but=target), kept)

    def test_each_refused_path_is_left_untouched_with_its_rule(self):
        def linked():
            link(self.slot / "linked", self.outside)

        def tracked():
            put(self.slot / "cache" / "tracked.txt")
            put(self.slot / "cache" / "ignored.txt")
            git(self.slot, "add", "-f", "cache/tracked.txt")

        def nothing():
            pass

        outside = object()  # its absolute path exists only once the case does
        for name, path, rule, arrange in (
                ("absolute, without a drive", "/x", "absolute", nothing),
                ("relative to a drive", "C:x", "absolute", nothing),
                ("absolute, an existing folder", outside, "absolute", nothing),
                ("another slot's", "../slot-2/target", "leaves the worktree", nothing),
                ("the worktree itself", "", "track", nothing),
                ("a link", "linked", r"\blink\b", linked),
                ("under a linked parent", "linked/inner", r"\blink\b", linked),
                ("a file", "notes.log", "not a (folder|directory)", lambda: put(self.slot / "notes.log")),
                ("holds a tracked file", "cache", "track", tracked),
                ("not ignored", "sources", "ignore", lambda: put(self.slot / "sources" / "file.txt"))):
            with self.subTest(name):
                self.fresh()
                path = self.outside.as_posix() if path is outside else path
                self.declare(build_output=[path, "target"])
                arrange()
                target = self.slot / "target"
                kept = self.files(but=target)

                self.clear("deny")

                self.refused(path, rule)
                self.assertEqual(self.files(but=target), kept)
                self.assertEqual(os.path.lexists(self.slot / "linked"), arrange is linked)
                self.assert_gone(target)

        with self.subTest("the slot itself is a link to the integration worktree"):
            self.fresh("target")
            link(self.wts / "slot-3", self.wts / LOOP)
            L.write_text(self.state, "slot 3: free\n")
            kept = self.files()
            self.clear("deny", "3")
            self.refused("target", r"\blink\b")
            self.assertEqual(self.files(), kept)

        if (self.slot / "TARGET").exists():
            with self.subTest("another case, on a disk that ignores case"):
                self.fresh("Target")
                kept = self.files()
                self.clear("deny")
                self.refused("Target", "spelling")
                self.assertNotIn("tries again", self.reason + self.out)
                self.assertEqual(self.files(), kept)

            with self.subTest("a parent in another case, above a tracked file"):
                self.fresh("Src/cache")
                put(self.slot / "src" / "cache" / "tracked.txt")
                put(self.slot / "src" / "cache" / "ignored.txt")
                git(self.slot, "add", "-f", "src/cache/tracked.txt")
                kept = self.files()
                self.clear("deny")
                self.assertEqual(self.files(), kept)
                self.refused("Src/cache", "track")

        with self.subTest("a slot that lost its .git, inside another repository"):
            self.fresh("target")
            put(self.slot / "target" / "tracked.txt")
            git(self.slot, "add", "-f", "target/tracked.txt")
            (self.slot / ".git").unlink()
            subprocess.run(["git", "init", "-q", str(self.home)], check=True, capture_output=True)
            kept = self.files()
            self.clear("deny")
            self.assertEqual(self.files(), kept)
            self.assertRegex(self.reason, "slot.1")

    def test_nothing_is_deleted_unless_the_slot_is_free(self):
        for name, text in (("a lot in the slot", "slot 1: #4 build-1 skillead:loop-builder a1 since "
                                                 "2026-01-01T08:00:00Z — /r/issue-4\n"),
                           ("another slot is free", "slot 11: free\n"),
                           ("no state", None)):
            with self.subTest(name):
                self.state.unlink(missing_ok=True)
                if text:
                    L.write_text(self.state, text)
                before = self.files()
                self.clear("deny")
                self.assertRegex(self.reason, "a lot holds the slot")
                self.assertEqual(self.files(), before)

        with self.subTest("a slot that is no number"):
            L.write_text(self.state, f"slot ../{LOOP}: free\n")
            before = self.files()
            self.clear("error", f"../{LOOP}")
            self.assertIn("usage:", self.reason)
            self.assertEqual(self.files(), before)

        with self.subTest("a declaration that is no list"):
            L.write_text(self.state, "slot 1: free\n")
            self.declare(build_output="target")
            before = self.files()
            self.clear("deny")
            self.assertIn("build_output", self.reason)
            self.assertEqual(self.files(), before)

    @unittest.skipUnless(HAS_SHELL, "needs a POSIX shell")
    def test_without_a_declaration_nothing_is_deleted_and_the_disk_refusal_names_the_largest_folder(self):
        self.declare()
        for name, megabytes in (("target", 3), ("cache", 1), ("big", 5)):
            put(self.slot / name / "random.bin", os.urandom(megabytes * 2 ** 20))
        put(self.wts / "slot-1.env")
        (self.wts / "slot-2" / ".git").unlink()
        profile = self.repo / ".claude" / L.PROFILE_NAME

        def disk_refusal():
            with mock.patch.dict(os.environ, LOOP_PROFILE=str(profile)), \
                    mock.patch.object(slot, "free_gb", lambda _: 1):
                self.assertEqual(self.call(slot.disk, "20", str(self.wts), "-", []), "deny", self.reason)
            return self.reason

        kept = self.files()
        self.clear("pass")
        self.assertEqual(self.files(), kept)

        with self.subTest("nothing declared"):
            refusal = disk_refusal()
            self.assertEqual(len(refusal.splitlines()), 1, refusal)
            self.assertTrue(refusal.startswith(DISK_REFUSAL), refusal)
            self.assertRegex(refusal, r"\bslot-1/target/? \(3 MB\)")
            self.assertIn("build_output", refusal)
            self.assertEqual(self.files(), kept)
        with self.subTest("a malformed profile"):
            put(profile, "{")
            self.assertEqual(disk_refusal(), DISK_REFUSAL)
        with self.subTest("declared"):
            self.declare(build_output=["target"])
            self.assertEqual(disk_refusal(), DISK_REFUSAL)
            self.clear("pass")
            self.assert_gone(self.slot / "target")

    @unittest.skipIf(not WINDOWS and os.geteuid() == 0, "root deletes from a read-only folder")
    def test_a_folder_in_use_is_named_and_goes_at_the_next_clear(self):
        self.fresh("target", "dist")
        target, dist = self.slot / "target", self.slot / "dist"
        put(dist / "out.txt")

        with undeletable(target):
            self.clear("pass")

        self.assertEqual(len(self.out.splitlines()), 1, f"one line expected: {self.out!r}")
        self.assertRegex(self.out, r"\btarget\b.*tries again when the next lot leaves the slot")
        self.assertEqual(self.reason, "")
        self.assert_gone(dist)

        self.clear("pass")
        self.assertEqual((self.out, self.reason), ("", ""))
        self.assert_gone(target)

    def test_a_lot_sent_back_is_taken_up_from_its_pushed_branch(self):
        def read(*args):
            result = L.git(*args, cwd=self.slot)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

        origin = self.home / "origin.git"
        subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True, capture_output=True)
        git(self.repo, "remote", "add", "origin", str(origin))
        base = read("rev-parse", "HEAD").strip()
        put(self.slot / "lot.txt")
        git(self.slot, "add", "lot.txt")
        git(self.slot, "commit", "-q", "-m", "lot")
        git(self.slot, "push", "-q", "origin", "HEAD:refs/heads/issues/4")
        lot = read("rev-parse", "HEAD")
        put(self.slot / "lot.txt", "not committed\n")
        put(self.slot / "draft.txt")
        before = lot, read("status", "--porcelain")

        self.clear("pass")

        self.assertEqual((read("rev-parse", "HEAD"), read("status", "--porcelain")), before)
        # Another lot used the slot since; then the recipe of BUILDER.md § build.
        git(self.slot, "switch", "-q", "--detach", "--discard-changes", base)
        self.assertFalse((self.slot / "lot.txt").exists())
        git(self.repo, "fetch", "origin", "issues/4")
        git(self.slot, "reset", "-q", "--hard")
        git(self.slot, "clean", "-fdq")
        git(self.slot, "switch", "-q", "--detach", "origin/issues/4")
        self.assertEqual(read("rev-parse", "HEAD"), lot)
        self.assertEqual((self.slot / "lot.txt").read_text(encoding="utf-8"), "kept\n")
        self.assert_gone(self.slot / "target")


if __name__ == "__main__":
    unittest.main()
