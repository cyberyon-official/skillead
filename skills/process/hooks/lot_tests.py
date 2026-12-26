#!/usr/bin/env python3
"""The lot's own tests; run from the lot's worktree. Exit 2 = refused, reason on stderr.

  lot_tests.py run <contract.md>          runs the `Run` lines of its Tests section;
                                          output in lot-tests.log beside the contract.
                                          Exit 0 all pass, 1 one fails
  lot_tests.py guard <contract.md> <base>
                                          refuses a test file changed since the
                                          `Commit:` of the tests.md beside the contract
"""
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402
import _shell  # noqa: E402
from builder_no_tests import TEXT_PROGRAMS  # noqa: E402

USAGE = "usage: lot_tests.py run <contract.md> | guard <contract.md> <base>"
TEST_FILE = re.compile(
    r"(^|/)(tests?|__tests__|__snapshots__|e2e)/"
    r"|(^|/)tests\.rs$|_(unit|it)\.rs$"
    r"|(^|/)(test_[^/]*|conftest)\.py$"
    r"|_(test|tests|spec)\.[a-z]+$"
    r"|\.(test|spec)\.[a-z]+$"
    r"|Tests?\.(java|kt|cs|swift|scala|php)$")
ENTRY = re.compile(r"- `?(?P<file>[^`:]+?)(?:::(?P<test>[^`]+?))?`?(?: — .*)?")
RUN_LINE = re.compile(r"- Run: (?:`(?P<command>.+)`|none — (?P<reason>\S.*))\s*")
SUITE_WORD = re.compile(r"(?i)(tests?|specs?|check)")  # names a whole suite in a command
TAIL = 40  # lines of output shown per command


def entries(contract, *sections):
    """(file, test name or None) of each bullet of these contract sections."""
    text = L.read_text(contract)
    found = (ENTRY.fullmatch(line.rstrip()) for name in sections for line in L.section(text, name))
    return [(m["file"].strip(), m["test"]) for m in found if m]


def run_lines(contract):
    """The (command, None) or (None, reason) of each `Run` line; Refuse when one is not the lot's own."""
    lines = [line for line in L.section(L.read_text(contract), "Tests") if line.startswith("- Run:")]
    fix = "The Navigator corrects the `Run` lines of the contract's `Tests`: ``- Run: `<command>` `` naming " \
          "the lot's own test files or tests, or `- Run: none — <reason>`."
    if not lines:
        raise L.Refuse(f"Refused: no `Run` line in {contract}. {fix}")
    names = set()
    for file, test in entries(contract, "Tests"):
        path = Path(file)
        names |= {path.name} | ({path.stem} if not SUITE_WORD.fullmatch(path.stem) else set())
        if test:
            names.add(test.split("::")[-1])
    own = re.compile("|".join(rf"(?<![\w-]){re.escape(name)}(?![\w-])" for name in sorted(names)) or r"(?!)")
    patterns = L.load_profile()["test_patterns"]
    parsed = []
    for line in lines:
        m = RUN_LINE.fullmatch(line)
        if not m:
            raise L.Refuse(f"Refused: unreadable `Run` line: {line}. {fix}")
        if m["command"]:
            programs = [" ".join(c.argv) for c in _shell.commands(m["command"]) if c.name not in TEXT_PROGRAMS]
            if not any(map(own.search, programs)):
                raise L.Refuse(f"Refused: this `Run` line names no test of the lot: {line}. {fix}")
            wide = next((p for p in programs if L.first_match(patterns, p) and not own.search(p)), None)
            if wide:
                raise L.Refuse(f"Refused: `{wide}` runs more than the lot's own tests. {fix}")
        parsed.append((m["command"], m["reason"]))
    return parsed


def run_tests(contract):
    log_path = Path(contract).with_name("lot-tests.log")
    log_path.unlink(missing_ok=True)  # a refused run leaves no earlier result
    parsed = run_lines(contract)
    status, tree = L.git("status", "--porcelain"), L.git("rev-parse", "HEAD^{tree}")
    for result in (status, tree):
        if result.returncode != 0:
            raise L.Fail(f"run it from the lot's worktree: {result.stderr.strip()}")
    failed = False
    with open(log_path, "w", encoding="utf-8", newline="\n") as log:
        for command, reason in parsed:
            if reason:
                print(f"not run — {reason}")
                continue
            log.write(f"$ {command}\n")
            log.flush()
            result = L.sh(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            output = result.stdout.decode("utf-8", "replace").splitlines()
            failed |= result.returncode != 0
            verdict = f"{'failed' if result.returncode else 'passed'} `{command}`"
            log.write("".join(line + "\n" for line in [*output, verdict]))
            print("\n".join([verdict, *output[-TAIL:]]))
        code = ", uncommitted changes" if status.stdout.strip() else f" {tree.stdout.strip()}"
        last = ("failed" if failed else "passed") + code
        log.write(last + "\n")
    print(last)
    return int(failed)


def git_bytes(root, *args):
    result = subprocess.run(["git", "--literal-pathspecs", *args], cwd=root, capture_output=True)
    if result.returncode != 0:
        raise L.Fail(f"git {args[0]}: {result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout


def paths(output):
    return {path.decode("utf-8", "surrogateescape") for path in output.split(b"\0") if path}


def guard(contract, base):
    root = L.repo_root()
    if not root:
        raise L.Fail("run it from the lot's worktree: not a git repository")
    named = {file for file, _ in entries(contract, "Tests", "Changed tests")}

    def lot_changes(revision, *target):
        """Test file → what the lot itself changes in it."""
        fork = git_bytes(root, "merge-base", base, revision).decode().strip()
        diff = ("diff", "--no-renames", "--no-ext-diff", "--no-textconv", "--no-color",
                "--src-prefix=a/", "--dst-prefix=b/")
        changed = paths(git_bytes(root, *diff, "--name-only", "-z", fork, *target))
        return {path: [line for line in git_bytes(root, *diff, "-U0", "--binary", fork, *target, "--", path).split(b"\n")
                       if not line.startswith((b"@@", b"index "))]
                for path in changed if TEST_FILE.search(path) or path in named}

    report = Path(contract).with_name("tests.md")
    commit = re.search(r"(?m)^Commit: `?([0-9a-f]{7,64})\b", L.read_text(report)) if report.is_file() else None
    navigator = lot_changes(commit[1], commit[1]) if commit else {}
    current = lot_changes("HEAD")
    touched = {path for path in navigator.keys() | current.keys() if navigator.get(path) != current.get(path)}
    untracked = paths(git_bytes(root, "ls-files", "--others", "--exclude-standard", "-z"))
    touched |= {path for path in untracked if TEST_FILE.search(path) or path in named}
    if touched:
        listed = "".join(f"\n- {path}" for path in sorted(touched)).encode("utf-8", "replace").decode("utf-8")
        raise L.Refuse(f"Refused: test files changed outside a Navigator's turn:{listed}\n"
                       "Only the Navigator adds, changes or removes a test: go back to the Navigator, "
                       "which keeps, corrects or restores each one.")


def main(argv):
    if len(argv) == 2 and argv[0] == "run":
        return run_tests(argv[1])
    if len(argv) == 3 and argv[0] == "guard":
        return guard(argv[1], argv[2])
    raise L.Fail(USAGE)


if __name__ == "__main__":
    L.run(main)
