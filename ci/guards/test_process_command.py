"""The loop starts with /skillead:milestone: no text sends anyone to an old command."""
import re
import unittest

from _repo import assert_listed_exactly, files, rel

OLD_COMMAND = re.compile(r"/skillead:process|skillead:loop-issues|(?<!\w)/loop-issues")

ALLOWED = [
    "skills/process/SKILL.md",  # § Start: what an old command does, and the run it finishes
    "skills/loop-issues/SKILL.md",  # the alias itself
    "README.md",  # the section on both old commands and the permission rules
]


class ProcessCommand(unittest.TestCase):
    def test_only_listed_texts_name_the_old_commands(self):
        # .claude/ file by file: settings.local.json is personal, worktrees/ holds other checkouts.
        globs = [".claude/loop-issues.json", "bin/skillead"]
        for suffix in ("md", "json", "py"):
            globs.append(f"*.{suffix}")
            globs += [f"{folder}/**/*.{suffix}" for folder in (
                ".claude-plugin", ".github", ".claude/skills", "agents", "skills", "docs", "templates")]
        found = [rel(path) for path in files(*globs)
                 if OLD_COMMAND.search(path.read_text(encoding="utf-8", errors="replace"))]
        assert_listed_exactly(self, found, ALLOWED)


if __name__ == "__main__":
    unittest.main()
