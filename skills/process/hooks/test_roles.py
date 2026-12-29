#!/usr/bin/env python3
"""The models a project declares per role: python3 skills/process/hooks/test_roles.py"""
import json
import re
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
import state  # noqa: E402
from test_hooks import HookCase  # noqa: E402

AGENTS = dict(re.findall(r"^\*\*(.+)\*\*:\nThe `(loop-[a-z-]+)` agent",
                         L.read_text(L.PLUGIN_ROOT / "CONTEXT.md"), re.M))  # role -> agent


class Roles(HookCase):
    def start(self, want, profile, **env):
        """Runs Step 0's command on a profile given as an object or as raw text."""
        path = self.tmp / "profile.json"
        L.write_text(path, profile if isinstance(profile, str) else json.dumps(profile))
        environment = {"LOOP_PROFILE": str(path), "COPILOT_AGENT_SESSION_ID": "",
                       "CLAUDE_CODE_SUBAGENT_MODEL": "", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "", **env}
        serving = "claude-opus-{}-{}".format(*state.FLOOR)
        self.expect(want, HOOKS / "state.py", args=["model", str(self.tmp / "state.md"), serving], env=environment)

    def test_every_role_can_be_declared_and_is_listed_with_its_default(self):
        self.assertIn("Reviewer", AGENTS)
        defaults = {role: re.search(r"^model: (\S+)$", L.read_text(L.PLUGIN_ROOT / "agents" / f"{agent}.md"), re.M)[1]
                    for role, agent in AGENTS.items()}
        self.start("pass", {"models": dict.fromkeys(AGENTS, "sonnet")})
        self.assertEqual(self.out.splitlines(),
                         [f"{role}: declared sonnet, default {default}" for role, default in defaults.items()])
        self.start("pass", {"models": {"Reviewer": "haiku"}})
        self.assertEqual(self.out.splitlines(), [f"Reviewer: declared haiku, default {defaults['Reviewer']}"])

    def test_nothing_is_said_without_a_declaration(self):
        for profile in ({}, {"models": {}}):
            for env in ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, {"COPILOT_AGENT_SESSION_ID": "s1"}):
                self.start("pass", profile, **env)
                self.assertEqual((self.out, self.reason), ("", ""))

    def test_a_wrong_declaration_or_profile_stops_the_loop(self):
        faults = [({"Planner": "opus"}, "unknown role 'Planner'"),
                  ({"reviewer": "opus"}, "unknown role 'reviewer'"),
                  ({"Review\u200ber": "opus"}, r"unknown role 'Review\u200ber'"),
                  ({"Orchestrator": "opus"}, "unknown role 'Orchestrator'"),
                  ({"Reviewer": "gpt-5"}, "unknown model 'gpt-5' for 'Reviewer'"),
                  ({"Reviewer": ["opus"]}, "unknown model ['opus'] for 'Reviewer'"),
                  ("sonnet", "'sonnet' is not an object of role to model"),
                  ({"Builder": "sonnet", "Reviewer": "gpt-5"}, "unknown model 'gpt-5' for 'Reviewer'")]
        for models, fault in faults:
            self.start("deny", {"models": models})
            self.assertIn(fault, self.reason)
            self.assertIn("correct or remove the entry", self.reason)
            self.assertCountEqual(re.search(r"Roles: ([^.]+)\.", self.reason)[1].split(", "), AGENTS)
            self.assertIn(f"Models: {', '.join(state.MODELS)}.", self.reason)
            self.assertIn("`/model`", self.reason)
            self.assertEqual(self.out, "")
        truncated = '{"frontend": '
        with self.assertRaises(ValueError) as parse:
            json.loads(truncated)
        for profile, error in ((truncated, str(parse.exception)), ("[]", "not a JSON object")):
            self.start("error", profile)
            self.assertIn(str(self.tmp / "profile.json"), self.reason)
            self.assertIn(error, self.reason)
            self.assertIn("correct this file", self.reason)
            self.assertEqual(self.out, "")

    def test_one_agent_never_gets_two_models(self):
        self.start("deny", {"models": {"Driver": "sonnet", "Builder": "opus"}})
        self.assertIn("Builder and Driver are one agent: declare one model for both", self.reason)
        self.assertEqual(self.out, "")
        for models in ({"Builder": "sonnet", "Driver": "sonnet"}, {"Driver": "sonnet"}):
            self.start("pass", {"models": models})
            self.assertEqual(self.out.splitlines(), [f"{role}: declared sonnet, default opus" for role in models])

    def test_a_forced_model_is_announced(self):
        listed = "Reviewer: declared haiku, default opus"
        notice = ("The declaration has no effect: CLAUDE_CODE_SUBAGENT_MODEL_FORCE runs every subagent on one model. "
                  "Unset it to apply the declaration.")
        for env, expected in (({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1"}, [listed, notice]),
                              ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "True"}, [listed, notice]),
                              ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "0"}, [listed]),
                              ({"CLAUDE_CODE_SUBAGENT_MODEL_FORCE": ""}, [listed]),
                              ({"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet"}, [listed])):
            self.start("pass", {"models": {"Reviewer": "haiku"}}, **env)
            self.assertEqual(self.out.splitlines(), expected)

    def test_copilot_gets_one_line_and_no_check(self):
        line = ("The models this project declares per role are not applied on Copilot CLI: "
                "set your own with `/subagents`.")
        for profile, expected in (({"models": {"Reviewer": "haiku"}}, [line]),
                                  ({"models": {"reviewer": "gpt-5"}}, [line]),
                                  ('{"models": ', [])):
            self.start("pass", profile, COPILOT_AGENT_SESSION_ID="s1")
            self.assertEqual(self.out.splitlines(), expected)
            self.assertEqual(self.reason, "")

    def test_the_readme_lists_the_accepted_models(self):
        page = L.lines(L.PLUGIN_ROOT / "docs" / "user" / "adapt-the-hooks.md")
        row = next((row for row in page if row.startswith("| `models` |")), "")
        aliases = L.backticked(row.partition("Models:")[2].partition(".")[0])
        self.assertEqual(set(aliases), set(state.MODELS))


if __name__ == "__main__":
    unittest.main()
