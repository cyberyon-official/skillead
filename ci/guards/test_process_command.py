"""The loop starts with /skillead:process: no text sends anyone to its old name."""
import re
import unittest

from _repo import assert_listed_exactly, counted_sites

OLD_COMMAND = re.compile(r"skillead:loop-issues|(?<!\w)/loop-issues")

ALLOWED = [
    "skills/loop-issues/SKILL.md × 2",  # the alias: its title and its warning
    "README.md × 2",  # the rename note: its title and the permission rules
]


class ProcessCommand(unittest.TestCase):
    def test_only_the_alias_and_the_readme_name_the_old_command(self):
        # .claude/ file by file: settings.local.json is personal, worktrees/ holds other checkouts.
        globs = [".claude/loop-issues.json", "bin/skillead"]
        for suffix in ("md", "json", "py"):
            globs.append(f"*.{suffix}")
            globs += [f"{folder}/**/*.{suffix}" for folder in (
                ".claude-plugin", ".github", ".claude/skills", "agents", "skills", "docs", "templates")]
        found = counted_sites(lambda text: len(OLD_COMMAND.findall(text)), globs)
        assert_listed_exactly(self, found, ALLOWED)


if __name__ == "__main__":
    unittest.main()
