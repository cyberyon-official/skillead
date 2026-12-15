"""Copilot users get exactly the skills the README promises them (ADR 0002)."""
import json
import re
import unittest

from _repo import ROOT, exists, files, read, rel


def paths_by_name(pattern):
    """The files that declare each frontmatter `name`."""
    found = {}
    for path in files(pattern):
        if rel(path).startswith(".claude/worktrees/"):
            continue  # another checkout, not a copy
        name = re.search(r"(?m)^name: *(\S+)", path.read_text(encoding="utf-8"))
        if name:
            found.setdefault(name.group(1), []).append(rel(path))
    return found


class CopilotPackaging(unittest.TestCase):
    def test_copilot_packaging_matches_the_skills(self):
        paths = [path.rstrip("/") for path in json.loads(read(".github/plugin/plugin.json"))["skills"]]
        row = re.search(r"(?m)^\| GitHub Copilot CLI \|([^|]*)\|", read("README.md"))
        self.assertTrue(row, "README.md: the requirements table has a \"GitHub Copilot CLI\" row")
        self.assertEqual(sorted(re.findall(r"`([^`]+)`", row.group(1))),
                         sorted(path.rsplit("/", 1)[-1] for path in paths),
                         "README.md and .github/plugin/plugin.json declare the same skills for Copilot")

        sources = paths_by_name("**/SKILL.md")
        for path in paths:
            self.assertEqual(sources.get(path.rsplit("/", 1)[-1]), [f"{path}/SKILL.md"],
                             f"{path}: the only SKILL.md with that name is the one the Copilot manifest points to")

    def test_copilot_gets_every_role_its_skills_name(self):
        manifest = json.loads(read(".github/plugin/plugin.json"))
        texts = [path.read_text(encoding="utf-8") for skill in manifest["skills"] for path in files(f"{skill}**/*.md")]
        named = set(re.findall(r"skillhead:([a-z-]+)", "\n".join(texts)))
        self.assertEqual(sorted(manifest["agents"]),
                         sorted(f"agents/{name}.md" for name in named if exists(f"agents/{name}.md")),
                         ".github/plugin/plugin.json declares the agents the Copilot skills name")

        sources = paths_by_name("**/*.md")
        for path in manifest["agents"]:
            name = path.rsplit("/", 1)[-1].removesuffix(".md")
            self.assertEqual(sources.get(name), [path], f"{path}: the only file that defines the agent {name}")

    def test_no_hooks_where_copilot_loads_them_by_default(self):
        for name in ("hooks.json", "hooks/hooks.json"):
            self.assertFalse(exists(name), f"{name}: Copilot CLI loads it by default; keep each platform's hooks "
                                           "in its own packaging (ADR 0002)")

    def test_copilot_runs_every_guard_claude_code_runs(self):
        def tools(path):
            entries = json.loads(read(path))["hooks"]["PreToolUse"]
            return {tool.removeprefix("mcp__") for entry in entries for tool in entry["matcher"].split("|")}

        self.assertEqual(tools(".github/plugin/hooks.json"), tools(".claude-plugin/hooks.json"),
                         ".github/plugin/hooks.json sends the adapter every tool Claude Code guards")

    def test_copilot_roles_load_with_the_tools_they_grant(self):
        for path in json.loads(read(".github/plugin/plugin.json"))["agents"]:
            frontmatter = dict(re.findall(r"(?m)^(\w+): *(.*)$", read(path).split("---")[1]))
            for key, value in frontmatter.items():
                self.assertFalse(": " in value and value[0] not in "\"'",
                                 f"{path}: quote {key}, or Copilot rejects the agent: \": \" breaks its YAML")
            tools = [tool.strip() for tool in frontmatter.get("tools", "").split(",")]
            paired = ["execute"] if "Bash" in tools else []
            paired += [tool[len("mcp__"):].replace("__", "/", 1) for tool in tools if tool.startswith("mcp__")]
            self.assertEqual(sorted(tool for tool in tools if tool == "execute" or "/" in tool), sorted(paired),
                             f"{path}: each tool is granted under its Claude Code and its Copilot name (ADR 0004)")


if __name__ == "__main__":
    unittest.main()
