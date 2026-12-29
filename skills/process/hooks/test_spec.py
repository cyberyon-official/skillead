#!/usr/bin/env python3
"""The loop's written contracts match the code that reads them.

  STATE.md     its example parses with state.py (tick, count) line for line
  SKILL.md     every agent of § Agents is a file of agents/, with a budget;
               step 3 has a row for each last line of a Builder or a Navigator
  briefs       every `FILE.md § Heading` reference names an existing heading;
               `skillead branch` alone acts on an `issues/` branch
  way in       only the milestone command starts a run; what is the user's
               (main PR, default branch, an issue's milestone) stays theirs
  main PR      a draft that closes nothing until the final checks pass on it
  Plombir      PLOMBIR.md keeps its rules, and every agent is handed them
"""
import ast
import re
import shutil
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
SKILL = HOOKS.parent
PLUGIN = SKILL.parents[1]
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
import state  # noqa: E402


def example_lines():
    text = (SKILL / "STATE.md").read_text(encoding="utf-8")
    block = text[text.index("## Example"):]
    return block.split("```")[1].strip("\n").splitlines()


class StateSpec(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_every_example_line_is_a_documented_kind(self):
        text = (SKILL / "STATE.md").read_text(encoding="utf-8")
        kinds = set(re.findall(r"^\| `([a-z]+)[: ]", text, re.M))
        for line in example_lines():
            self.assertIn(line.split(":")[0].split(" ")[0], kinds, line)

    def test_tick_reads_the_example_slots(self):
        lines = example_lines()
        busy = [l for l in lines if " since " in l]
        self.assertTrue(busy, "the example shows a running phase")
        for line in busy:
            self.assertIsNotNone(state.SLOT.match(line), f"tick cannot read: {line}")
        # A phase started long ago is marked over budget, with its plugin-scoped agent.
        old = (L.now() - timedelta(hours=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
        path = self.tmp / "state.md"
        L.write_text(path, "\n".join(re.sub(r"since \S+", f"since {old}", l) for l in lines) + "\n")
        (self.tmp / "r").mkdir()
        L.write_text(path, L.read_text(path).replace("/r/issue-42", str(self.tmp / "r")))
        state.tick(str(path))
        self.assertIn("\U0001F422", L.read_text(path), "an overdue phase is not marked")

    def test_count_reads_the_example(self):
        path = self.tmp / "state.md"
        L.write_text(path, "\n".join(example_lines()) + "\n")
        self.assertIsNone(state.count(str(path)))


class AgentsTable(unittest.TestCase):
    def test_every_agent_row_has_a_file_and_a_budget_or_none(self):
        rows = re.findall(r"^\|[^|]*\| `(?:skillead:)?([a-z-]+)` \|", (SKILL / "SKILL.md").read_text(encoding="utf-8"), re.M)
        self.assertTrue(rows, "no agent rows in SKILL.md § Agents")
        files = {p.stem for p in (PLUGIN / "agents").glob("*.md")}
        for name in rows:
            self.assertIn(name, files, f"SKILL.md names agent {name}, agents/ has no {name}.md")
        self.assertGreater(state.budget("skillead:loop-builder"), 0)
        self.assertEqual(state.budget("skillead:loop-builder"), state.budget("loop-builder"))


class StepTable(unittest.TestCase):
    def test_every_last_line_of_a_turn_has_its_next_step(self):
        text = L.read_text(SKILL / "SKILL.md")
        table = text[text.index("| Agent, phase | Result | Next |"):].split("\n\n")[0]
        rows, agent = [], ""
        for line in table.splitlines()[2:]:
            cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
            agent = cells[0] or agent
            rows.append((agent, cells[1]))
        for name in ("loop-builder", "loop-navigator"):
            last_lines = L.read_text(PLUGIN / "agents" / f"{name}.md").split("End with ONE line: ")[1]
            verdicts = re.findall(r"`([A-Z-]+) [^`]*<[^`]*>`", last_lines)
            self.assertIn("FAILED", verdicts, name)
            for verdict in verdicts:
                self.assertTrue(any(name in agent and re.search(rf"\b{verdict}\b", result) for agent, result in rows),
                                f"SKILL.md step 3 has no row for {verdict} of {name}")


class IssueBranches(unittest.TestCase):
    def test_only_skillead_branch_touches_an_issue_branch(self):
        for name in ("SKILL.md", "BUILDER.md", "SHIPPER.md"):
            text = L.read_text(SKILL / name)
            fence = re.compile(r"```.*?```", re.S)
            commands = [line for block in fence.findall(text) for line in block.splitlines()]
            commands += [" ".join(span.split()) for span in re.findall(r"`[^`]+`", fence.sub("", text))]
            for command in commands:
                self.assertNotRegex(command, r"(git (-C \S+ )?push|switch .*-C|branch -D)\b.*\bissues/", name)

        skill = " ".join(L.read_text(SKILL / "SKILL.md").split())
        draft_skip = skill.split("Draft mode: skip candidates")[1].split("on the skip list")[0]
        selection = skill.split("## Milestone ")[1].split(" 4. **Selection**")[1].split(" 5. **")[0]
        for place in (draft_skip, selection):
            for branch in ("issues/<n>", "agent/issue-<n>"):
                self.assertIn(f"`{branch}`", place)


class OneWayIn(unittest.TestCase):
    MILESTONE = "/skillead:milestone"

    def frontmatter(self, skill):
        header = L.read_text(PLUGIN / "skills" / skill / "SKILL.md").split("---\n")[1]
        return dict(line.split(": ", 1) for line in header.splitlines())

    def test_an_old_command_shows_the_command_to_type(self):
        fields = {skill: self.frontmatter(skill) for skill in ("process", "loop-issues", "milestone")}
        for skill, field in fields.items():
            self.assertNotEqual(field.get("user-invocable"), "false", f"{skill} can no longer be typed")
        self.assertNotEqual(fields["process"].get("disable-model-invocation"), "true",
                            "the milestone command can no longer load the loop")

        text = L.read_text(SKILL / "SKILL.md")
        headings = [title.split(" — ")[0] for title in re.findall(r"^## (.+)$", text, re.M)]
        self.assertIn("Start", headings)
        self.assertLess(headings.index("Start"), headings.index("Step 0"))
        start = " ".join("\n".join(L.section(text, "Start")).split())
        self.assertIn(self.MILESTONE, start)
        self.assertRegex(start, r"bypass\w* of § Agents", "§ Start stops a direct fix once the skill is loaded")
        for skill in ("process", "loop-issues"):
            self.assertIn(self.MILESTONE, fields[skill]["description"], skill)
        self.assertIn("15 lines", fields["process"]["description"])
        for name in ("skills/loop-issues/SKILL.md", "agents/loop-orchestrator.md"):
            self.assertIn("§ Start", L.read_text(PLUGIN / name), name)

    def test_a_run_leaves_to_the_user_what_is_theirs(self):
        text = L.read_text(SKILL / "SKILL.md")
        verify = ".claude/skills/verify/SKILL.md"
        for path in (SKILL / "SKILL.md", PLUGIN / verify, PLUGIN / "templates" / "project" / verify):
            self.assertNotRegex(L.read_text(path), r"(?i)\bslot[\s-]+0\b", str(path))

        creating = [block for block in re.split(r"\n\s*\n", text) if "skillead:issue-publisher" in block]
        self.assertEqual(len(creating), 1, "the audit alone creates issues")
        self.assertIn("**Registry and audit.**", creating[0])

        red = re.search(r"^- \*\*Red default branch\*\*.*?(?=^- \*\*|^## )", text, re.M | re.S)
        self.assertIsNotNone(red, "no bullet on a red default branch")
        self.assertIn("patch milestone", " ".join(red[0].split()))

        milestone = " ".join("\n".join(L.section(text, "Milestone")).split())
        selection = milestone.split(" 4. **Selection**")[1].split(" 5. **")[0]
        reason = re.search(r"`skip: #<n> — its PR is open, <url>([^`]*)`", selection)
        self.assertIsNotNone(reason, "the skip line of an open PR has no link")
        for action in ("merge it", "close it"):
            self.assertIn(action, reason[1])

        end = milestone.split(" 8. **End**")[1]
        for limit in ("never merges the main PR", "in autonomous mode too", "never changes an issue's milestone"):
            self.assertIn(limit, end)

    def test_an_issue_is_created_in_its_milestone_in_one_call(self):
        text = L.read_text(PLUGIN / "skills" / "issue" / "RECON.md")
        table = [[cell.strip() for cell in line.strip().strip("|").split(" | ")]
                 for line in text.splitlines() if line.startswith("| ")]
        rows = [row for row in table if re.match(r"create\b.*\bin a milestone", row[0])]
        self.assertEqual(len(rows), 1, "no single row creates an issue in a milestone")
        cells = dict(zip((title.split(" ")[0] for title in table[0]), rows[0]))
        self.assertIn("--milestone", cells["GitHub"])
        self.assertIn("milestone_id=", cells["GitLab"])
        self.assertRegex(cells["Plombir"], r"`create .*--milestone")
        self.assertNotRegex(text, r"gh issue edit|-X PUT")


class MainPr(unittest.TestCase):
    MARK = "skillead:checked"
    STOP = "BLOCKED: main PR"

    def flat(self, text):
        return " ".join(text.split())

    def rules(self):
        """Raw text of each numbered rule of § Milestone."""
        text = "\n".join(L.section(L.read_text(SKILL / "SKILL.md"), "Milestone"))
        parts = re.split(r"(?m)^(\d+)\. (?=\*\*)", text)
        return dict(zip(map(int, parts[1::2]), parts[2::2]))

    def publish_in_a_milestone(self):
        phases = re.split(r"(?m)^## ", L.read_text(SKILL / "SHIPPER.md"))
        publish = next(phase for phase in phases if phase.startswith("Phase `publish`"))
        others = "".join(phase for phase in phases if phase is not publish)
        step = publish.partition("**A milestone run**")[2].partition("\n8. ")[0]
        return self.flat(step), others

    def assert_in_order(self, text, *patterns):
        position = 0
        for pattern in patterns:
            found = re.compile(pattern).search(text, position)
            self.assertIsNotNone(found, f"missing, or too early: {pattern}")
            position = found.end()

    def around(self, text, words, before=0, after=600):
        """The text near `words`, or nothing when they are missing."""
        start = text.find(words)
        return "" if start < 0 else text[max(0, start - before):start + after]

    def test_unchecked_work_enters_only_a_draft_that_closes_nothing(self):
        rules = self.rules()
        found = re.search(r"(?ms)^ *\*\*Unchecked main PR\*\*.*", rules[7])
        paragraph = found[0] if found else ""
        fences = re.findall(r"(?ms)^ *```.*?^ *```", paragraph)
        draft = next((fence for fence in fences if "#<n>" in fence), "")
        steps = self.flat(paragraph.replace(draft, "") if draft else paragraph)
        push = "skillead branch push <integration>-checked origin/<integration>"
        before, _, after = steps.partition(push)

        with self.subTest("the PR is a draft, read back, before the push"):
            self.assertIn(push, steps)
            self.assert_in_order(before, r"\bclosed\b", r"\bdraft\b", r"\bread (it |them )?back\b", r"git fetch origin")
        with self.subTest("a PR opens after the push only, as a draft"):
            self.assert_in_order(after, r"(?i)\bno (main )?PR is open\b|\bno open (main )?PR\b", r"\bDRAFT\b")
        with self.subTest("a fetch or a push that fails opens nothing"):
            self.assertRegex(after, r"(?i)\b(fail|refus)")
            self.assertRegex(after, r"(?i)\bnothing is opened\b|\bopens? (nothing|no PR)\b|\bno PR (is opened|opens)\b")
            self.assertRegex(after, r"(?i)\bnext merge or (the next )?(re)?start\b")
        with self.subTest("a failure does not stop the run"):
            failure = self.around(steps, "🐢 main PR —", before=200, after=400)
            self.assertRegex(failure, r"(?i)\b(goes on|continues)\b")
            self.assertIn("`integrated:`", failure)
        with self.subTest("the text of an unchecked PR"):
            self.assertIn("#<n>", draft)
            self.assertRegex(self.flat(draft), r"(?i)\bnot (yet )?checked\b")
            self.assertNotIn(self.MARK, draft)
            self.assertNotRegex(draft, r"(?i)\b(clos(e[sd]?|ing)|fix(e[sd]|ing)?|resolv(e[sd]?|ing)|"
                                       r"implement(s|ed|ing)?):?\s+(issues?\s+)?(\S*[#!]|https?:)")
        with self.subTest("the main PR skips no queued issue"):
            self.assertRegex(self.flat(rules[4]), r"any other open PR whose text closes|main PR[^.]{0,40} skips no\b|"
                                                  r"\b(but|except|save) the main PR\b")

    def test_only_the_final_checks_make_a_pr_checked(self):
        publish, others = self.publish_in_a_milestone()
        with self.subTest("publish alone writes the mark, then marks the PR ready"):
            self.assertNotIn(self.MARK, others)
            self.assert_in_order(publish, r"skillead branch push <integration>-checked <certified sha>", self.MARK,
                                 r"\bread (it |them )?back\b", r"\bready\b")
        with self.subTest("a refused push of publish is no main PR stop"):
            self.assertIn(self.STOP, publish)
            self.assertIn("`BLOCKED <deliver.md>`", publish)
            cause = re.split(r"[.;] ", publish.partition(self.STOP)[0])[-1]
            cause = re.sub(r"\b(after|but|not|except|save) (for )?the push\b", "", cause)
            self.assertNotRegex(cause, r"\bpush\b")
        with self.subTest("a main PR stop is the branch stop, without a fix lot"):
            closing = self.flat("\n".join(L.section(L.read_text(SKILL / "SKILL.md"), "Closing")))
            stop = self.around(closing, self.STOP)
            self.assertRegex(stop, r"\b(no|never a|without a) fix lot\b")
            self.assertIn("stopped: branch — main PR —", stop)

        readme = "\n".join(L.section(L.read_text(PLUGIN / "README.md"), "Run a milestone"))
        entry = re.search(r"(?ms)^\*\*Main PR\*\*:\n(.*?)(?=^\*\*|^## |\Z)", L.read_text(PLUGIN / "CONTEXT.md"))
        first = r"first (merged issue|merge\b|issue (is )?merged)"
        final = r"(final checks|full gates)"
        checked = r"(?<![\w-])checked\b"
        for name, text in (("README.md", readme), ("CONTEXT.md", entry[1] if entry else "")):
            with self.subTest(name):
                self.assertRegex(self.flat(text), rf"(?i)\bdraft\b[^.]*{first}|{first}[^.]*\bdraft\b")
                self.assertRegex(self.flat(text), rf"(?i){checked}[^.]*{final}|{final}[^.]*{checked}")

    def test_work_remains_until_it_is_merged_or_checked(self):
        rules = {number: self.flat(rule) for number, rule in self.rules().items()}
        with self.subTest("checked means the mark names the head's sha"):
            definition = self.around(rules[2], self.MARK, before=250, after=250)
            self.assertRegex(definition, r"(?i)\bchecked\*\*")
            self.assertRegex(definition, r"\bhead\b")
        for number in (1, 3, 8):
            with self.subTest("what remains decides", rule=number):
                self.assertRegex(rules[number], r"\bremains?\b")
                self.assertNotRegex(rules[number], r"\bissue (is )?(not )?delivered\b")
        with self.subTest("what remains goes to the closing"):
            self.assertRegex(rules[8], r"\bremains?\b[^.;]*→ the closing\b")
        for number in (3, 8):
            with self.subTest("the user learns what was merged unchecked", rule=number):
                self.assertRegex(rules[number], r"\bmerged unchecked\b.{0,300}\bstill open\b")
        with self.subTest("a start does not redo what it reports as merged unchecked"):
            self.assertRegex(rules[3], r"\bmerged unchecked\b.{0,200}\b(out of|not in) `queue:`|"
                                       r"`queue:`.{0,100}\b(minus|without)\b.{0,100}\bmerged unchecked\b")

    def test_every_pr_of_a_milestone_run_joins_its_milestone(self):
        rules = self.rules()
        found = re.search(r"(?ms)^ *\*\*Milestone of the PRs\*\*.*?(?=^ *\*\*Unchecked main PR\*\* —)", rules[7])
        text = self.flat(found[0]) if found else ""
        github = "-X PATCH repos/<project>/issues/<pr>"
        gitlab = "-X PUT projects/<project>/merge_requests/<mr>"

        with self.subTest("GitHub: the PR's own route is read before the write"):
            self.assert_in_order(text, r"gh api repos/<project>/pulls/<pr>",
                                 rf"gh api {github} -F milestone=<key>")
        with self.subTest("GitLab: the PR's own route is read before the write"):
            self.assert_in_order(text, r"glab api projects/<project>/merge_requests/<mr>",
                                 rf"glab api {gitlab} -F milestone_id=<key>")
        with self.subTest("nothing else is written"):
            self.assertEqual({github, gitlab}, set(re.findall(r"-X \w+ [^\s`]+", text)))
        with self.subTest("a milestone that a person chose stays"):
            self.assertRegex(text, r"`milestone` is null → set it\b")
            self.assertRegex(text, r"\bNot null → write nothing\b")
        with self.subTest("the key outlives a closed milestone"):
            self.assertRegex(text, r"`<key>`[^.]*<report-root>.{0,200}\bclosed\b")
        for moment, pattern in {
                "a lot's PR, once delivered": r"`deliver`[^.]*`DELIVERED`[^.]*\bmerge queue\b",
                "the main PR, at each of its moments": r"\beach time \*\*Unchecked main PR\*\* is due\b",
                "even when no lot remains": r"(?i)\bno lot remains\b",
                "the main PR, after the final checks": r"(?i)\b(once|after|when)\b[^.]*`close`[^.]*`publish`"}.items():
            with self.subTest("each opened PR has its moment", moment=moment):
                self.assertRegex(text, pattern)
        with self.subTest("a failure is told and does not stop the run"):
            self.assertRegex(text, r"\bA request fails, or the answer's `milestone` is still null → [^.]*"
                                   r"🐢 main PR — <what failed>[^.]*🐢 <the PR> — <what failed>")
            self.assertRegex(text, r"\bby hand\b")
            self.assertRegex(text, r"(?i)\brun (goes on|continues)\b")
        with self.subTest("Plombir is left out"):
            self.assertRegex(text, r"(?i)\bGitHub (and|or) GitLab only\b|\bonly on GitHub (and|or) GitLab\b|"
                                   r"\b(never|not|nothing) on Plombir\b|\bon Plombir, (nothing|never|no)\b")
        with self.subTest("an issue keeps its milestone"):
            self.assertIn("never changes an issue's milestone", self.flat(rules[8]))

    def test_the_docs_say_which_prs_join_the_milestone(self):
        readme = L.read_text(PLUGIN / "README.md")
        run = self.flat("\n".join(L.section(readme, "Run a milestone")))
        with self.subTest("README.md: the PRs join the milestone"):
            self.assertRegex(run, r"(?i)\bPRs?\b[^.]*\b(joins?|(is|are) (added|attached) to)\b[^.]*\bmilestone\b")
        with self.subTest("README.md: GitHub counts them in its progress"):
            self.assertRegex(run, r"\bGitHub\b[^.]*\bcount(s|ed)?\b[^.]*\bprogress\b|"
                                  r"\bprogress\b[^.]*\bGitHub\b[^.]*\bcount(s|ed)?\b")
        with self.subTest("README.md: Plombir does not allow it yet"):
            plombir = readme.partition("\n### Plombir Git\n")[2].partition("\n##")[0]
            bullets = [self.flat(bullet) for bullet in re.split(r"(?m)^- ", plombir)]
            self.assertTrue(any(re.search(r"\bPRs?\b", bullet) and re.search(r"\bmilestone\b", bullet) and
                                re.search(r"\byet\b", bullet) for bullet in bullets),
                            "no bullet says that a PR cannot join the milestone yet")
        with self.subTest("CONTEXT.md: the main PR joins it, except on Plombir"):
            entry = self.flat(L.read_text(PLUGIN / "CONTEXT.md").partition("\n**Main PR**:\n")[2].partition("\n**")[0])
            self.assertRegex(entry, r"\bjoins?\b[^.]*\bmilestone\b")
            self.assertRegex(entry, r"\bmilestone\b[^.]*\bPlombir\b|\bPlombir\b[^.]*\bmilestone\b")


class OnPlombir(unittest.TestCase):
    def rule(self, name):
        """PLOMBIR.md's rule `- **<name>** …` on one line, or nothing when it is missing."""
        text = L.read_text(SKILL / "PLOMBIR.md")
        found = re.search(rf"(?ms)^- \*\*{name}\*\*(.*?)(?=^- \*\*|^#|\Z)", text)
        return " ".join(found[1].split()) if found else ""

    def test_on_plombir_the_loop_follows_its_own_rules(self):
        skill, rules = L.read_text(SKILL / "SKILL.md"), L.read_text(SKILL / "PLOMBIR.md")
        usage = ast.get_docstring(ast.parse(L.read_text(HOOKS / "plombir.py")))
        verbs = set(re.findall(r"^\s*plombir\.py ([a-z]+)", usage, re.M))
        named = set(re.findall(r"`skillead plombir ([a-z]+)", rules + skill))
        with self.subTest("each command named exists"):
            self.assertLessEqual({"api", "start", "merge", "project"}, named)
            self.assertLessEqual(named, verbs)

        with self.subTest("SKILL.md hands the rules to every spawn"):
            step = skill[skill.index("## Step 0 "):]
            forge = " ".join(re.search(r"(?ms)^- \*\*Forge\*\*(.*?)(?=^- \*\*)", step)[1].split())
            self.assertIn("PLOMBIR.md", forge)
            self.assertRegex(forge, r"\b(every|each) spawn\b")
            self.assertNotIn("<gh|glab>", skill)
        with self.subTest("a self-hosted GitHub or GitLab reads the line to add"):
            self.assertIn("- Forge: gitlab", forge)
            self.assertIn("- Forge: github", forge)
        for name, text in (("PLOMBIR.md", rules), ("RECON.md", L.read_text(PLUGIN / "skills" / "issue" / "RECON.md"))):
            with self.subTest("a text that starts with @ is not read as a file", place=name):
                self.assertRegex(" ".join(text.split()), r"starts with `@`.{0,200}:='\"@")
        milestone = "\n".join(L.section(skill, "Milestone"))
        for name, text in (
                ("§ Milestone, rule 1", re.search(r"(?ms)^1\. (.*?)^2\. ", milestone)[1]),
                ("§ Milestone, rule 8", re.search(r"(?ms)^8\. (.*)", milestone)[1]),
                ("step 4 (e)", re.search(r"(?ms)^ *\(e\) (.*?)\n\n", skill)[1]),
                ("§ Rules", "\n".join(L.section(skill, "Rules")))):
            with self.subTest("SKILL.md points to the rules", place=name):
                self.assertIn("PLOMBIR.md", text)

        job_ran = r"(?i)\bat least one (CI )?job\b[^.]*\br[au]n\b"
        for name, patterns in {
                "Project": (r"`skillead plombir project`", r"`origin`", r"\bclone\b", r"\bhost\b", r"\blast two parts\b"),
                "Start": (r"\bstart\b.{0,200}\b(before|then)\b.{0,60}\bcheck milestone\b", r"left to close",
                          r"LOOP_INTEGRATED"),
                "Pull requests": (r"`draft:=true`", r"action=comment"),
                "Pipelines": (r"`manual`", r"`waiting_approval`", r"waiting for a person's approval", r"`deliver`",
                              r"`publish`", r"\bStep 0\b",
                              r"`pipelines/<id>`[^.]*`skipped`[^.]*\bno job ran\b[^.]*\bnever\b[^.]*\bpassed\b"),
                "Captures": (r"\bpaths?\b", r"\btoken\b", r"(?i)\b(no|never)\b"),
                "Merge": (r"\bmechanic\b", r"`skillead plombir merge\b", r"\balone\b",
                          r"(?i)\bformer (commit|head)\b.{0,200}\bexit 1\b", r"`publish`",  # its own push, not read yet
                          r"`BLOCKED`[^.]*\bexit code\b|\bexit code\b[^.]*`BLOCKED`", job_ran),
                "Refusal": (r"refused the token", r"stopped: branch", r"\bgit push\b", r"(?i)\bnever\b"),
                "No answer": (r"🐢", r"\bmerged\b", r"\bclosed\b"),
                "End": (r"/skillead:milestone", r"\bclosed\b", r"\bnext\b", r"\blast message\b")}.items():
            for pattern in patterns:
                with self.subTest("PLOMBIR.md keeps its rule", rule=name, pattern=pattern):
                    self.assertRegex(self.rule(name), pattern)

        glossary = re.search(r"(?ms)^\*\*Main PR\*\*:\n(.*?)(?=^\*\*|^## |\Z)", L.read_text(PLUGIN / "CONTEXT.md"))[1]
        with self.subTest("CONTEXT.md says who closes the issues"):
            self.assertRegex(glossary, r"\bPlombir\b[^.]*\bnext start\b|\bnext start\b[^.]*\bPlombir\b")
        readme = L.read_text(PLUGIN / "README.md")
        section = re.search(r"(?ms)^### Plombir Git\n(.*?)(?=^##)", readme)[1]
        with self.subTest("README.md says the loop runs on Plombir"):
            self.assertIn("v0.5.1", section)
            self.assertNotRegex(" ".join(section.split()), r"does not support Plombir")
        with self.subTest("README.md says a merge needs a job that ran"):
            bullet = re.search(r"(?ms)^- \*\*CI has to be on\.\*\*(.*?)(?=^- \*\*|\Z)", section)[1]
            self.assertRegex(" ".join(bullet.split()), job_ran)


class SectionReferences(unittest.TestCase):
    REF = re.compile(r"\b([A-Z][A-Z-]*\.md) § ([^\s,.;)`]+(?: [^\s,.;)`]+)?)")

    def headings(self, path):
        """Heading titles; a phase heading (`## Phase `close` — …`) is also its phase name."""
        titles = []
        for h in re.findall(r"^#{2,3} .+$", path.read_text(encoding="utf-8"), re.M):
            title = re.sub(r"^#+\s*", "", h).strip().lower()
            titles.append(title)
            phase = re.match(r"phase `([a-z-]+)", title)
            if phase:
                titles.append(phase.group(1))
        return titles

    def test_cross_file_references_resolve(self):
        broken = []
        for source in list(SKILL.glob("*.md")) + list((PLUGIN / "agents").glob("*.md")):
            for number, line in enumerate(source.read_text(encoding="utf-8").splitlines(), 1):
                for name, ref in self.REF.findall(line):
                    target = SKILL / name
                    if not target.exists():
                        continue
                    first = ref.split()[0].lower()
                    if not any(h == ref.lower() or h.startswith(ref.lower()) or h.split()[0] == first or
                               ref.lower().startswith(h) for h in self.headings(target)):
                        broken.append(f"{source.name}:{number}: {name} § {ref}")
        self.assertFalse(broken, "references to missing headings:\n" + "\n".join(broken))


if __name__ == "__main__":
    unittest.main()
