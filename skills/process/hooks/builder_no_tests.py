#!/usr/bin/env python3
"""PreToolUse hook (Bash): a loop-builder or a loop-navigator runs only the lot's own tests.

A plugin agent cannot carry its own hooks, so this runs on every Bash call
and acts only when the hook input names one of them as `agent_type`.

Matches the raw command, quoted strings included (`bash -c "…"`). The test
commands come from the project profile (`test_patterns`); `test_allowed`
lists the replays the queue may hand back (a named group `keep` survives).
A lone read of a file named like a test command passes (`READ`).
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402
import _shell  # noqa: E402


TEXT_PROGRAMS = {"echo", "printf", "cat", "grep", "egrep", "fgrep", "rg", "ag", "ack", "ls", "head", "tail",
                 "less", "more", "wc", "git", "gh", "glab", "touch", "mkdir", "diff", "sort", "uniq", "tee", "true",
                 "false", "test", "[", "cd", "pwd", "which", "type", "command"}

# A leading `-` or `@` can add options to a program.
# Bash expands a leading tilde.
WORD = r"[\w./+][\w./~+@-]*"
PLAIN = rf"(?:[A-Za-z]:)?{WORD}"
FILE = rf"""(?:{PLAIN}|'{PLAIN}(?: {WORD})*'|"{PLAIN}(?: {WORD})*")"""
# Claude Code may resend the prefix `slot env` added.
READ = re.compile(
    rf"(?:set -a; \. {PLAIN}\.env; set \+a; )?(?:cd {FILE} && )?"
    r"(?:sed -n (['\"]?)[0-9]+(?:,[0-9]+)?p\1|cmp(?: -s)?|file|python[0-9.]* -m py_compile)"
    rf"(?: {FILE})+(?: 2>&1)?(?: \| (?:head|tail) -[0-9]+)?", re.ASCII)


def main(argv):
    data = L.hook_input()
    if L.bare_agent(data.get("agent_type")) not in ("loop-builder", "loop-navigator"):
        return 0
    command = str(L.tool_input(data).get("command") or "")
    if READ.fullmatch(command.strip()):  # the whole line, before any replay is removed
        return 0
    profile = L.load_profile(data.get("cwd"))
    for allowed in profile["test_allowed"]:
        command = re.sub(allowed, lambda m: m.groupdict().get("keep") or "", command)
    # Each command as the shell would run it (quotes and escapes removed,
    # variables and aliases set in the same text expanded), nested ones
    # included; a program that only handles text (a commit message, a grep
    # pattern, an echo) never counts as a test run.
    candidates = [" ".join(c.argv) for c in _shell.commands(command) if c.name not in TEXT_PROGRAMS]
    if not any(L.first_match(profile["test_patterns"], c) for c in candidates):
        return 0
    hint = profile.get("test_allowed_hint") or ""
    raise L.Refuse(
        "Refused: during a lot, only its own tests run, with `skillead lot_tests run <contract.md>`; "
        "the merge queue and the closing run the others"
        + (f"; only the guard the queue returned may be replayed: {hint}" if hint else "") + ".")


if __name__ == "__main__":
    L.run(main)
