"""Copilot users get exactly the skills the README promises them (ADR 0002)."""
import json
import re
import unittest

from _repo import ROOT, exists, files, read, rel


class CopilotPackaging(unittest.TestCase):
    def test_copilot_packaging_matches_the_skills(self):
        paths = [path.rstrip("/") for path in json.loads(read(".github/plugin/plugin.json"))["skills"]]
        row = re.search(r"(?m)^\| GitHub Copilot CLI \|([^|]*)\|", read("README.md"))
        self.assertTrue(row, "README.md: the requirements table has a \"GitHub Copilot CLI\" row")
        self.assertEqual(sorted(re.findall(r"`([^`]+)`", row.group(1))),
                         sorted(path.rsplit("/", 1)[-1] for path in paths),
                         "README.md and .github/plugin/plugin.json declare the same skills for Copilot")

        sources = {}
        for path in files("**/SKILL.md"):
            if rel(path).startswith(".claude/worktrees/"):
                continue  # another checkout, not a copy
            name = re.search(r"(?m)^name: *(\S+)", path.read_text(encoding="utf-8"))
            if name:
                sources.setdefault(name.group(1), []).append(rel(path.parent))
        for path in paths:
            self.assertEqual(sources.get(path.rsplit("/", 1)[-1]), [path],
                             f"{path}: the only SKILL.md with that name is the one the Copilot manifest points to")

    def test_no_hooks_where_copilot_loads_them_by_default(self):
        for name in ("hooks.json", "hooks/hooks.json"):
            self.assertFalse(exists(name), f"{name}: Copilot CLI loads it by default; keep each platform's hooks "
                                           "in its own packaging (ADR 0002)")


if __name__ == "__main__":
    unittest.main()
