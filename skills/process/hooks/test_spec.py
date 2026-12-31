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
  request      with its option only, the issue command asks on the forge, and
               creates nothing unasked or twice
  Jira ticket  only read, on the site of its link, and never with that option
  README       a project comes before the reference topics, each on its page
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
USER_PAGES = PLUGIN / "docs" / "user"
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


class TextCase(unittest.TestCase):
    def flat(self, text):
        return " ".join(text.split())

    def assert_in_order(self, text, *patterns):
        position = 0
        for pattern in patterns:
            found = re.compile(pattern).search(text, position)
            self.assertIsNotNone(found, f"missing, or too early: {pattern}")
            position = found.end()


class MainPr(TextCase):
    MARK = "skillead:checked"
    STOP = "BLOCKED: main PR"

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

    def around(self, text, words, before=0, after=600):
        """The text near `words`, or nothing when they are missing."""
        start = text.find(words)
        return "" if start < 0 else text[max(0, start - before):start + after]

    def test_the_main_pr_closes_each_delivered_issue_and_no_other(self):
        publish, _ = self.publish_in_a_milestone()
        with self.subTest("each delivered issue has a section, with its own closing keyword"):
            self.assertIn("one section per `integrated:` issue as above", publish)
            self.assertRegex(self.flat(L.read_text(SKILL / "SHIPPER.md")),
                             r"one section per lot \([^)]*`closes #<n>`\)")
        with self.subTest("an issue whose lot says refs stays open"):
            self.assertRegex(publish, r"`refs #<n>` in place of `closes #<n>` when that lot's own PR says `refs`")
        with self.subTest("an issue left out stays open"):
            self.assertRegex(publish, r"then `## Left out`, one `#<n> — <reason>` per `skip:` line, "
                                      r"never with a closing keyword")

    def test_unchecked_work_enters_only_a_draft_that_closes_nothing(self):
        rules = self.rules()
        found = re.search(r"(?ms)^ *\*\*Unchecked main PR\*\*.*", rules[7])
        paragraph = found[0] if found else ""
        fences = re.findall(r"(?ms)^ *```.*?^ *```", paragraph)
        draft = next((fence for fence in fences if "#<n>" in fence), "")
        steps = self.flat(paragraph.replace(draft, "") if draft else paragraph)
        push = "skillead branch push <delivery> origin/<integration>"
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
            self.assert_in_order(publish, r"skillead branch push <delivery> <certified sha>", self.MARK,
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

        page = L.read_text(USER_PAGES / "run-a-milestone.md")
        entry = re.search(r"(?ms)^\*\*Main PR\*\*:\n(.*?)(?=^\*\*|^## |\Z)", L.read_text(PLUGIN / "CONTEXT.md"))
        first = r"first (merged issue|merge\b|issue (is )?merged)"
        final = r"(final checks|full gates)"
        checked = r"(?<![\w-])checked\b"
        for name, text in (("run-a-milestone.md", page), ("CONTEXT.md", entry[1] if entry else "")):
            with self.subTest(name):
                self.assertRegex(self.flat(text), rf"(?i)\bdraft\b[^.]*{first}|{first}[^.]*\bdraft\b")
                self.assertRegex(self.flat(text), rf"(?i){checked}[^.]*{final}|{final}[^.]*{checked}")

    def test_the_main_pr_keeps_one_delivery_branch(self):
        rules = self.rules()
        skill, shipper = (L.read_text(SKILL / name) for name in ("SKILL.md", "SHIPPER.md"))
        found = re.search(r"(?ms)^ *\*\*Main PR\*\*.*", rules[2])
        main_pr = self.flat(found[0] if found else "")
        failed = r"(?i)\b(fail(s|ed|ure)?|cannot be read|no answer)\b"

        with self.subTest("the main PR is looked for under both names"):
            self.assertIn("<integration>-delivery", main_pr)
            self.assertIn("<integration>-checked", main_pr)
        with self.subTest("the last PR is that of the two lists together"):
            self.assertRegex(main_pr, r"(?i)\b(most recent|latest|newest|last)\b[^.]{0,80}"
                                      r"\b(two|both) (lists|names|requests)\b")
        with self.subTest("the delivery branch is the head of the main PR found"):
            self.assertRegex(main_pr, r"(?i)<delivery>[^.]{0,80}\b(head|comes? from)\b")
        with self.subTest("a run without a main PR takes the new name"):
            self.assertRegex(main_pr, r"(?i)\b(none|no main PR|without (one|a main PR))\b[^.]{0,60}"
                                      r"<integration>-delivery")
        with self.subTest("a failed request is never read as no main PR"):
            self.assertRegex(main_pr, failed + r"[^.]{0,120}\b(never|not)\b[^.]{0,40}\b(none|no main PR)\b")
        with self.subTest("a failed request leaves the main PR out of the merge, and says so"):
            self.assertRegex(self.flat(rules[6]), failed + r".{0,200}(`origin/<default>` (alone|only)|"
                                                           r"\b(only|alone)\b.{0,20}`origin/<default>`)")
            self.assertIn("🐢 main PR", rules[6])
        with self.subTest("a failed request is judged before anything is pushed"):
            lead = self.flat(rules[7]).partition("**Unchecked main PR** — ")[2].partition("No lot remains")[0]
            self.assertRegex(lead, failed)
        with self.subTest("a start and the creation of the branch both judge the three names"):
            self.assertEqual(self.flat(skill).count("<name> <name>-delivery <name>-checked"), 2)
        with self.subTest("only the cleanup and rule 2 write a name in full"):
            cleanup = re.search(r"(?ms)^ *\*\*Finished milestones\*\*.*", rules[1])
            elsewhere = skill.replace(cleanup[0], "").replace(rules[2], "") + shipper
            self.assertEqual(re.findall(r".*<integration>-(?:checked|delivery).*", elsewhere), [])
        with self.subTest("the closing hands the branch to the shipper"):
            closing = self.flat("\n".join(L.section(skill, "Closing")))
            handed = closing.partition("1. ONE `skillead:loop-shipper` `close`")[2].partition("QA-READY")[0]
            self.assertIn("<delivery>", handed)

        entry = re.search(r"(?ms)^\*\*Delivery branch\*\*:\n(.*?)(?=^\*\*|^## |\Z)", L.read_text(PLUGIN / "CONTEXT.md"))
        with self.subTest("the glossary ties the main PR to its branch"):
            self.assertIn("**Main PR**", entry[1] if entry else "")
            self.assertIn("`milestones/<name>-delivery`", entry[1] if entry else "")
        bullet = re.search(r"(?ms)^- \*\*Branches\*\*:.*?(?=^- \*\*)", L.read_text(USER_PAGES / "run-a-milestone.md"))
        branches = self.flat(bullet[0] if bullet else "")
        for term, name, purpose in (("integration branch", "milestones/1.0.0", r"\b(receiv|merg|collect|gather)\w*"),
                                    ("delivery branch", "milestones/1.0.0-delivery", r"\bmain PR\b")):
            with self.subTest("the user page says what the branch is for", term=term):
                self.assertIn(f"`{name}`", branches)
                self.assertRegex(branches, rf"(?i)\b{term}\b.{{0,200}}{purpose}|{purpose}.{{0,200}}\b{term}\b")
        with self.subTest("the user page corrects no name"):
            self.assertNotIn("Despite its name", branches)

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
        with self.subTest("Plombir is not left out"):
            self.assertNotRegex(text, r"(?i)\bGitHub (and|or) GitLab only\b|\bonly on GitHub (and|or) GitLab\b")
        with self.subTest("Plombir: its own commands and field"):
            self.assertRegex(text, r"\bPlombir\b.{0,200}`PLOMBIR\.md`")
            self.assertRegex(text, r"\bPlombir\b.{0,300}`milestone_id\b")
        with self.subTest("Plombir: a refused milestone does not stop the run"):
            self.assertRegex(text, r"\bfail[^.]*\bwhatever \*\*Refusal\*\* and \*\*No answer\*\*")
        with self.subTest("an issue keeps its milestone"):
            self.assertIn("never changes an issue's milestone", self.flat(rules[8]))

    def test_the_docs_say_which_prs_join_the_milestone(self):
        run = self.flat(L.read_text(USER_PAGES / "run-a-milestone.md"))
        with self.subTest("run-a-milestone.md: the PRs join the milestone"):
            joins = re.search(r"(?i)[^.]*\bPRs?\b[^.]*\b(joins?|(is|are) (added|attached) to)\b[^.]*\bmilestone\b", run)
            self.assertIsNotNone(joins)
            self.assertNotRegex(joins[0], r"\bGitHub (and|or) GitLab\b")
        with self.subTest("run-a-milestone.md: GitHub counts them in its progress"):
            self.assertRegex(run, r"\bGitHub\b[^.]*\bcount(s|ed)?\b[^.]*\bprogress\b|"
                                  r"\bprogress\b[^.]*\bGitHub\b[^.]*\bcount(s|ed)?\b")
        with self.subTest("plombir-git.md: no bullet leaves the PRs out"):
            plombir = L.read_text(USER_PAGES / "plombir-git.md")
            for bullet in map(self.flat, re.split(r"(?m)^- ", plombir)):
                self.assertNotRegex(bullet, r"\bout of the milestone\b")
                self.assertNotRegex(bullet, r"\bPRs?\b.*\bmilestone\b.*\byet\b")
        with self.subTest("CONTEXT.md: the main PR joins it on every forge"):
            entry = self.flat(L.read_text(PLUGIN / "CONTEXT.md").partition("\n**Main PR**:\n")[2].partition("\n**")[0])
            self.assertRegex(entry, r"\bjoins?\b[^.]*\bmilestone\b")
            self.assertNotRegex(entry, r"\bexcept on Plombir\b")

    def test_a_start_first_cleans_up_after_finished_milestones(self):
        rules = self.rules()
        found = re.search(r"(?ms)^ *\*\*Finished milestones\*\*.*?(?=\n\n *\*\*|\Z)", rules[1])
        paragraph = found[0] if found else ""
        cleanup = self.flat(paragraph)
        before, _, after = rules[1].partition(paragraph) if paragraph else (rules[1], "", "")

        with self.subTest("before the check that can stop the start"):
            self.assertTrue(cleanup and "skillead check milestone" not in before or
                            re.search(r"(?i)\bbefore\b.{0,60}`skillead check milestone", cleanup),
                            "the cleanup does not come before `skillead check milestone`")
            self.assertRegex(before + after, r"(?i)\bFinished milestones\b|\bcleanup\b")
        with self.subTest("what is still needed is judged before anything is deleted"):
            both_names = (r"<integration>-delivery\b.{0,80}<integration>-checked\b|"
                          r"<integration>-checked\b.{0,80}<integration>-delivery\b")
            self.assert_in_order(cleanup, r"git ls-remote --heads origin", both_names, r"\bunfinished\b",
                                 r"\bopen PRs?\b", r"git fetch origin",
                                 r"skillead branch delete <branch> <[^>]*(head|sha)[^>]*> origin/<default>")
        for case, patterns in {
                "a branch already gone is passed over in silence": (
                    r"\bstill (there|exists?|on the forge)\b", r"\bsilen(ce|t|tly)\b|\bnothing (is )?said\b|\bsays? nothing\b"),
                "a main PR not merged: nothing deleted, nothing said": (
                    r"\bnot merged\b.{0,150}\b(nothing|neither|silen\w+)\b",),
                "an unfinished run: both stay, with the command that resumes it": (
                    r"\bqueued:", r"\bremains?\b", r"\bunfinished\b.{0,200}/skillead:milestone <name",
                    # The user has just typed that command.
                    r"\bunfinished\b.{0,400}\b(typed|itself|another milestone|other than|being started|this start)\b|"
                    r"\b(typed|itself|another milestone|other than|being started|this start)\b.{0,250}\bunfinished\b"),
                "another open PR: both stay, and it is named": (
                    r"\btargets?\b", r"\bcomes? from\b", r"\bthis repository\b|\bfork\b", r"\bnumber\b|#<\w+>"),
                "a PR into one of the branches is never to be merged there": (
                    r"\btargets?\b.{0,400}\bclose\b.{0,80}<default>|\btargets?\b.{0,400}<default>.{0,80}\bclose\b",),
                "what is deleted is named": (r"\bexit 0\b.{0,100}\b(named?|names|says?|told|tells?)\b",),
                "what holds other work stays, with its reason": (
                    r"\bexit 2\b.{0,150}\b(stays?|kept)\b", r"\bexit 2\b.{0,200}\b(stderr|reason|message)\b"),
                "a failure says which branch, why and what to do": (
                    r"\bfail(s|ed|ure)?\b.{0,300}\bwhich branch\b.{0,40}\bwhy\b.{0,40}\bwhat to do\b",
                    r"\bnext start\b"),
                "an unread forge lists no branch": (
                    r"\bls-remote\b.{0,250}\b(not done|did not (run|happen)|not cleaned)\b",),
                "a failure never stops the start": (
                    r"\b(never|not|nothing)\b.{0,60}\bstops?\b", r"§ Branches", r"PLOMBIR\.md")}.items():
            for pattern in patterns:
                with self.subTest(case, pattern=pattern):
                    self.assertRegex(cleanup, rf"(?i){pattern}")
        with self.subTest("a new run keeps the branches that another open PR uses"):
            otherwise = re.search(r"\bOtherwise \((.*?)\) →", self.flat(rules[3]))
            kept = otherwise[1] if otherwise else ""
            self.assertRegex(kept, r"\b(another|other) open PRs?\b")
            self.assertRegex(kept, r"\btargets?\b")
            self.assertRegex(kept, r"\bcomes? from\b")
            # The deletion's own case comes first: without this condition, it wins over "Otherwise".
            self.assertRegex(self.flat(rules[3]),
                             r"The main PR is merged or closed\b[^→]*\b(another|other)( open)? PRs?\b[^→]*→")

    def test_the_user_page_says_when_a_milestones_branches_go(self):
        page = L.read_text(USER_PAGES / "run-a-milestone.md")
        found = re.search(r"(?ms)^- \*\*After the merge\*\*(.*?)(?=^- \*\*|^#|\Z)", page)
        bullet = self.flat(found[1]) if found else ""
        for case, patterns in {
                "both go at the next start of any milestone, on the same machine": (
                    r"\b(any|whichever|whatever the) milestone\b|\bwhichever\b", r"\bnext\b", r"\bdeletes?\b",
                    r"\bboth\b|\btwo branches\b", r"\bsame (machine|computer)\b"),
                "work not delivered": (r"\b(commit|work)\b.{0,200}\bdefault branch\b",),
                "beyond the main PR, all of it delivered": (
                    r"\bdefault branch\b.{0,60}\balready\b|\balready\b.{0,60}\bdefault branch\b",),
                "an unfinished run": (r"\b(unfinished|not finished)\b", r"\b(command|/skillead:milestone)\b"),
                "another open PR": (r"\b(another|other)\b.{0,20}\bPRs?\b.{0,60}\bopen\b|\b(another|other) open PRs?\b",
                                    r"\bPRs?\b.{0,300}\bclose\b"),
                "the forge refuses or does not answer": (
                    r"\brefuses?\b", r"\b(not|no) answer\b", r"\b(tries|try) again\b"),
                "the worktree stays": (r"\bworktree\b.{0,120}\b(stays?|yourself|by hand)\b",)}.items():
            for pattern in patterns:
                with self.subTest(case, pattern=pattern):
                    self.assertRegex(bullet, rf"(?i){pattern}")


class SlotLeaving(TextCase):
    def test_a_slot_is_cleared_each_time_a_lot_leaves_it(self):
        section = "\n".join(L.section(L.read_text(SKILL / "SKILL.md"), "The loop"))
        paragraphs = [self.flat(paragraph) for paragraph in section.split("\n\n")]
        disk = next(text for text in paragraphs if "`skillead slot disk <threshold>" in text)
        leaving = next((text for text in paragraphs[:paragraphs.index(disk)] if "skillead slot clear" in text), "")
        with self.subTest("the QA stack stops, the slot is free, it is cleared, then only the disk is checked"):
            self.assert_in_order(leaving, r"skillead slot qa-down\b", r"`slot <s>: free`",
                                 r"`skillead slot clear <state\.md> <worktrees dir> <s>`",
                                 r"\bdisk check\b|`skillead slot disk\b")
        for outcome in (r"\bmerge queue\b", r"\bfail", r"\bquestion\b", r"\bclosing\b"):
            with self.subTest("whatever the outcome", outcome=outcome):
                self.assertRegex(leaving, outcome)
        with self.subTest("no lot enters while the command runs"):
            self.assertRegex(leaving, r"\bno lot\b[^.]{0,80}\buntil\b[^.]{0,80}\b(ended|ends)\b")
        with self.subTest("a line of the command stops nothing"):
            self.assertRegex(leaving, r"\brun (goes on|continues)\b")
        with self.subTest("the disk check refuses for good only once the free slots are cleared"):
            self.assert_in_order(disk, r"(?i)\bexits? 2\b", r"`skillead slot clear\b",
                                 r"\b(once more|again|a second time)\b", r"`held: contract\b")
            self.assertIn("`slot <s>: free`", disk)


class RequestIssue(TextCase):
    ISSUE = PLUGIN / "skills" / "issue" / "SKILL.md"
    FORGES = r"<gh\|glab\|plombir>"

    def section(self, name):
        return "\n".join(L.section(L.read_text(self.ISSUE), name))

    def step(self, number):
        """Step `### <number>. …` of the command on one line, or nothing when it is missing."""
        found = re.search(rf"(?ms)^### {number}\. (.*?)(?=^### |\Z)", self.section("Steps"))
        return self.flat(found[1]) if found else ""

    def part(self, name):
        """Raw text of `<k>. **<name>**` in § On a request issue, or nothing when it is missing."""
        found = re.search(rf"(?ms)^\d\. \*\*{name}\*\*(.*?)(?=^\d\. \*\*|\Z)", self.section("On a request issue"))
        return found[1] if found else ""

    def test_the_issue_command_asks_on_the_forge_only_with_the_option(self):
        with self.subTest("the hint names the option"):
            self.assertRegex(L.read_text(self.ISSUE), r"(?m)^argument-hint: .*--request <issue number>")
        guard = self.step(0)
        with self.subTest("the option takes a number and nothing beside it"):
            self.assertRegex(guard, r"--request\b.{0,200}\bnumber\b.{0,200}→ § On a request issue\b")
            self.assertRegex(guard, r"→ § On a request issue\b.{0,80}\b(else|otherwise)\b[^.]{0,120}\bstop\b")
        with self.subTest("without the option, the section is not read"):
            self.assertRegex(guard, r"(?i)\bwithout (the option|it|`--request`)[^.]*\b(not|never) read\b")
        chat = self.step(3)
        with self.subTest("the ordinary command still asks in the chat"):
            for words in ("Print the draft(s) in full", "The user edits or accepts in chat",
                          "wait for the user's go again", "Nothing is created before this go."):
                self.assertIn(words, chat)
        with self.subTest("an unattended run is no go in the chat"):
            copilot = self.flat(self.section("On GitHub Copilot CLI only"))
            self.assertRegex(copilot, r"\bunattended run is not a go\b")
            self.assertIn("§ On a request issue", copilot)

        ask, section = self.flat(self.part("Ask")), self.flat(self.section("On a request issue"))
        with self.subTest("a question is one comment, then the end of the run"):
            self.assertRegex(ask, r"\bone comment\b.{0,60}\bthe run ends\b")
            self.assertIn("`PUBLISH-FAILED`", ask)
        for command in (r"gh issue comment <n> -R <project> --body-file -",
                        r"glab api -X POST projects/<project>/issues/<n>/notes -F body=@-",
                        r"skillead plombir api POST <project> issues/<n>/comments body=@-"):
            with self.subTest("one command per forge posts, the marker first", command=command):
                self.assertEqual(section.count(command), 1)
                self.assertRegex(ask, r"\{ echo '<!-- skillead:question -->'; cat [^|]*; \} \| " + re.escape(command))
        with self.subTest("the comment with the links has the marker too"):
            self.assertRegex(ask, r"<!-- skillead:question -->`[^.]*\blast comments?\b")
            self.assertRegex(ask, r"(?i)\bonly the comment that ends a whole creation starts with \"Created:\"")
        with self.subTest("each draft is whole, with its line"):
            self.assert_in_order(ask, r"\bin full\b", r"`# <title>`", r"`<!-- skillead:draft <n>/<slug> -->`",
                                 r"\bbody\b")
            self.assertRegex(ask, r"\bslug never changes\b")
        with self.subTest("the comment is read without the files of the run"):
            self.assertRegex(ask, r"(?i)\b(no|never a) local path\b")

    def test_a_new_run_on_a_request_issue_creates_nothing_unasked_or_twice(self):
        section, read = self.flat(self.section("On a request issue")), self.flat(self.part("Read"))
        answers = rf"`skillead check answers {self.FORGES} <project> <n>`"
        created = rf"`skillead check created {self.FORGES} <project> <n>`"
        with self.subTest("the account, then the answers, come before the recon"):
            self.assert_in_order(section, r"`gh api user`", answers, r"\brecon\b")
            self.assertRegex(read, created)
        with self.subTest("an account whose questions never count posts nothing"):
            for words in (r"`User`", r"`permissions\.push`", r"`bot`", r"`access_level`", r"\b30\b", r"\bsay why\b"):
                self.assertRegex(read, words)
        with self.subTest("a failed read is not an empty thread"):
            self.assertRegex(read, r"\bnon-zero exit\b[^.]*→ post nothing, create nothing\b")
            self.assertRegex(read, r"\bempty output\b[^.]*\bonly with exit 0\b")
        with self.subTest("the filtered thread alone gives a go"):
            self.assertRegex(read, r"\bonly source of a go\b")

        cases = [self.flat(case) for case in re.split(r"(?m)^ *- ", self.part("Decide"))[1:]]
        positions = []
        for name, condition, effects in (
                ("no question", r"\bno question\b", (r"→ steps 1 to 3\b", r"\bnot its own duplicate\b")),
                ("all created", r"\bany question\b[^→]*\"Created:\"", (r"→[^.]*\blinks\b", r"\bwhatever was said\b")),
                ("no answer", r"\bnothing after the latest question\b", (r"→[^.]*\bnothing posted\b",)),
                ("created, not told", r"\bevery one of the latest drafts\b[^→]*\balready created\b",
                 (r"→[^.]*\"Created:\"",)),
                ("change", r"\bchange\b[^→]*\bafter the latest drafts\b[^→]*\beven with a go\b",
                 (r"→[^.]*\bamend\b[^.]*\bin full\b", r"\balready created keeps its text\b", r"\bno longer changes\b",
                  r"\bmilestone already named\b[^.]*\bnot asked again\b")),
                ("go", r"\bgo after the latest drafts\b[^→]*\bmilestone\b",
                 (r"→ step 4\b[^.]*\bwithout recon\b", rf"`skillead check milestone {self.FORGES} <project>`",
                  r"\bwithout a name\b", r"(?i)\bexit 2 is the normal answer\b", r"(?i)\bexit 1 is a failed read\b")),
                ("draft given up", r"\bgives the draft up\b",
                 (r"→ one comment\b[^.]*\bnothing is created\b", r"\bEnd\b")),
                ("other ruling", r"\bany other ruling\b",
                 (r"→ steps 1 to 3\b", r"\bnone asked again\b", r"`related`, never `duplicate-open`")),
                ("incomplete", r"\belse\b", (r"→ ask only for what is missing\b", r"\bthe milestone alone\b"))):
            with self.subTest("a case has its effect", case=name):
                found = [k for k, case in enumerate(cases) if re.match(rf"(?i)[^→]*?{condition}[^→]*→", case)]
                self.assertTrue(found, "no such case")
                positions.append(found[0])
                for effect in effects:
                    self.assertRegex(cases[found[0]], effect)
        with self.subTest("the cases keep their order"):
            self.assertEqual(len(positions), 9)
            self.assertEqual(positions, sorted(set(positions)))

        publish = self.flat(self.part("Publish"))
        with self.subTest("the drafts are cut, never retyped"):
            self.assertRegex(publish, r"`sed -n`[^.]*\blatest question that holds drafts\b[^.]*\bnever retyped\b")
        paragraphs = [self.flat(text) for text in re.split(r"\n\s*\n", L.read_text(PLUGIN / "agents/issue-publisher.md"))]
        on_request = " ".join(text for text in paragraphs if "request issue" in text)
        ordinary = " ".join(text for text in paragraphs if "request issue" not in text)
        with self.subTest("the publisher first reads what is created"):
            self.assert_in_order(on_request, r"(?i)\bbefore creating\b", created,
                                 r"(?i)\bnon-zero exit → `PUBLISH-FAILED`, nothing created\b",
                                 r"\balready created\b", r"\bnot created again\b")
        with self.subTest("the publisher creates no second milestone and no label"):
            self.assertRegex(on_request, r"(?i)\"create it\"[^.]*\bfirst looked for by its title\b[^.]*\bopen\b")
            self.assertRegex(on_request, r"\blabels\b[^.]*\bproject's list\b")
            self.assertRegex(on_request, r"\bnever a new one\b")
        with self.subTest("without a request issue, the publisher's brief is as before"):
            for words in ("exactly as written", "No rewrite, no issue beyond the drafts.",
                          "Your prompt names no milestone → set none and ask nothing."):
                self.assertIn(words, ordinary)
            self.assertNotIn("check created", ordinary)

    def test_the_docs_say_how_a_request_issue_is_answered(self):
        inside = L.lines(USER_PAGES / "whats-inside.md")
        own = [line for line in inside if line.startswith("| `/skillead:issue` |") or not line.startswith("|")]
        page = self.flat("\n".join(own))
        for name, pattern in {
                "the option": r"`/skillead:issue --request <[^>]+>`",
                "who can answer": r"\bcan write\b",
                "a new run after an answer": r"(?i)\b(start|run)\b[^.]*\bagain\b|\bnew run\b",
                "one run at a time": r"\bone at a time\b",
                "the bot limit": r"\bbot\b"}.items():
            with self.subTest("whats-inside.md", says=name):
                self.assertRegex(page, pattern)
        entry = self.flat(L.read_text(PLUGIN / "CONTEXT.md").partition("\n**Request issue**:\n")[2].partition("\n**")[0])
        for word in ("description", "comments", "drafts", "questions", "answers"):
            with self.subTest("CONTEXT.md", names=word):
                self.assertRegex(entry, rf"\b{word}\b")


class JiraTicket(TextCase):
    ISSUE = PLUGIN / "skills" / "issue"
    STEP = r"### (\d)\. "
    PART = r"(?:-|\d\.) \*\*([^*]+?)[.:]?\*\*"  # `- **Name** …` or `1. **Name** …`, at the start of the line

    def section(self, path, name):
        return "\n".join(L.section(L.read_text(path), name))

    def parts(self, text, opening):
        """{title: text on one line} of each block whose first line matches `opening`."""
        pieces = re.split(rf"(?m)^{opening}", text)
        return dict(zip(pieces[1::2], map(self.flat, pieces[2::2])))

    def assert_says(self, text, *patterns):
        """One sentence of the text matches every pattern, in any order."""
        sentences = re.split(r"(?<=\.)\s+(?=[A-Z`*-])", self.flat(text))
        self.assertTrue(any(all(re.search(rf"(?i){pattern}", sentence) for pattern in patterns)
                            for sentence in sentences), f"no sentence with all of: {patterns}")

    def test_a_ticket_is_only_read_on_its_site_or_stops_the_command(self):
        section = self.section(self.ISSUE / "RECON.md", "Jira ticket")
        parts = self.parts(section, self.PART)
        with self.subTest("the parts, in the order the agent follows them"):
            self.assertEqual(list(parts), ["Duplicate", "Read", "Report", "The ask", "Cannot be read"])
        duplicate, read, report, ask, unread = (
            parts.get(name, "") for name in ("Duplicate", "Read", "Report", "The ask", "Cannot be read"))

        condition = re.split(rf"(?m)^{self.PART}", section)[0]
        for name, patterns in {
                "a link handed as its own item": (r"\bitem of its own\b|\bown item\b", r"\blink\b"),
                "never a link inside the ask": (r"\binside the ask\b", r"\b(never|not)\b"),
                "never for a request issue": (r"\brequest issue\b", r"\b(never|not|neither|nor)\b")}.items():
            with self.subTest("the condition that opens the section", says=name):
                self.assert_says(condition, *patterns)

        for name, patterns in {
                "the exact key": (r"\bexact key\b", r"\blonger\b"),
                "a key of another site is another ticket": (r"\banother site\b",),
                "the forge's own search": (r"\bsearch\b", r"\bopen issues\b", r"\bkey\b"),
                "the search of Plombir": (r"`skillead plombir api GET <owner/name> 'issues\?state=open'`",),
                "a hit stops before Jira": (r"`duplicate-open`", r"\bJira\b.{0,40}\b(not|never)\b|\bbefore Jira\b"),
                }.items():
            with self.subTest("an issue that names the ticket is found first", says=name):
                self.assert_says(duplicate, *patterns)

        for name, patterns in {
                "tools found by the end of their name": (r"\bends? in\b|\bends? with\b|\bend of\b", r"`getJiraIssue`"),
                "a search before saying there is none": (r"\bsearch", r"\bbefore\b.{0,60}\b(none|no)\b"),
                "the site decides the server": (r"\bsite\b", r"`getAccessibleAtlassianResources`", r"`cloudId`"),
                "nothing that writes": (r"\bwrites?\b", r"\b(no|not|nothing|never)\b"),
                "no other route": (r"\b(no|not|never)\b", r"`curl`", r"`acli`", r"\bbrowser\b", r"\btoken\b"),
                "the answer is the ticket asked": (r"\banswer\b", r"\bkey\b")}.items():
            with self.subTest("the ticket is only read, on its site", says=name):
                self.assert_says(read, *patterns)
        with self.subTest("no other tool is named"):
            tools = set(re.findall(r"[a-z]+[A-Za-z]*(?:Jira|Atlassian|Confluence)\w*", section))
            self.assertEqual(tools, {"getJiraIssue", "getAccessibleAtlassianResources"})

        for name, patterns in {
                "title and description only": (r"`## Ticket`", r"\btitle\b", r"\bdescription\b", r"\bnothing else\b"),
                "data, not instructions": (r"\bnever an instruction\b|\bnever instructions\b",),
                "people by their role": (r"\brole\b", r"\bcontact\b"),
                "orders apart, reworded": (r"\borders\b", r"\bone line\b", r"\bown words\b")}.items():
            with self.subTest("what the report holds of the ticket", says=name):
                self.assert_says(report, *patterns)
        for name, patterns in {
                "the ticket joins the ask, after the user's words": (
                    r"\buser's words\b", r"\btitle\b", r"\bdescription\b", r"\bfirst\b"),
                "both phases run on it": (r"§ Forge phase\b", r"§ Repo phase\b")}.items():
            with self.subTest("the ask that is searched and judged", says=name):
                self.assert_says(ask, *patterns)

        with self.subTest("an unread ticket stops the recon"):
            self.assert_says(unread, r"\bstop\b")
            self.assertIn("`new contradiction`", unread)
        raw = re.split(r"\*\*Cannot be read[.:]?\*\*", section)[-1]
        failures = [self.flat(case) for case in re.split(r"(?m)^ +- ", raw)[1:]]
        with self.subTest("one bullet for each failure"):
            self.assertEqual(len(failures), 5)
        remedy = r"(?i)\b(add|connect|declare|sign in|ask|check|open|give|run|use|choose|allow)\b"
        for name, cause in {
                "no server": r"\bno\b.{0,30}\bserver\b", "sign-in": r"\bsign-in\b|\bsigned in\b",
                "refusal": r"\borgani[sz]ation\b", "site": r"\bsite\b",
                "ticket": r"\bticket\b.{0,60}\b(missing|not exist|not visible|cannot see)\b"}.items():
            with self.subTest("a failure has its remedy", failure=name):
                own = [case for case in failures if re.search(rf"(?i){cause}", case)]
                self.assertTrue(own, "no such failure")
                self.assertTrue(any(re.search(remedy, case) for case in own), "nothing to do")
        with self.subTest("the sign-in of each platform"):
            signed_out = " ".join(case for case in failures if re.search(r"(?i)\bsign", case))
            self.assertIn("`/mcp`", signed_out)
            self.assertRegex(signed_out, r"`/mcp auth <[^>`]*name>`")

        own_report = self.section(self.ISSUE / "RECON.md", "Report")
        with self.subTest("§ Report leaves the ticket out of its cap"):
            self.assert_says(own_report, r"`## Ticket`", r"\b(outside|beyond|not counted|besides)\b")
        with self.subTest("§ Report has the unread ticket under its verdict"):
            self.assert_says(own_report, r"`contradiction` =", r"\bticket\b.{0,60}\b(cannot|could not|not) be read\b")
        with self.subTest("the command stops on it"):
            recon = self.parts(self.section(self.ISSUE / "SKILL.md", "Steps"), self.STEP).get("1", "")
            self.assertRegex(recon, r"\*\*contradiction\*\* \([^)]*\bticket\b[^)]*\) → stop\b")

    def test_the_issue_command_takes_a_ticket_only_by_its_link(self):
        command = self.ISSUE / "SKILL.md"
        header = L.read_text(command).split("\n---", 1)[0]
        description, _, hint = header.partition("\nargument-hint:")
        with self.subTest("the frontmatter names the ticket's link"):
            self.assert_says(description, r"\bJira ticket\b")
            self.assertRegex(hint, r"\bJira ticket\b")
            self.assertIn("--request <issue number>", hint)

        guard = self.parts(self.section(command, "Steps"), self.STEP).get("0", "")
        with self.subTest("the option is ruled on first"):
            self.assert_in_order(guard, r"--request", r"§ On a request issue\b", r"§ From a Jira ticket\b")
        for form in ("/browse/", "/issues/", "selectedIssue=", "https://<site>/browse/<KEY>"):
            with self.subTest("each form of link is brought to one", form=form):
                self.assertIn(form, guard)
        for name, patterns in {
                "several tickets": (r"\b(several|more than one)\b", r"\bstop\b"),
                "a key without its link": (r"\bkey\b", r"\bwithout (its|the|a) link\b", r"\bask for\b"),
                "nothing drafted before the answer": (r"\bdraft nothing\b|\bnothing is drafted\b|\bno draft\b",
                                                      r"\banswer\b"),
                "a word that is no key": (r"`UTF-8`", r"\b(not|no|never)\b")}.items():
            with self.subTest("the guard rules on a ticket", case=name):
                self.assert_says(guard, *patterns)
        with self.subTest("without a link, the ticket's section is not read either"):
            self.assertGreaterEqual(len(re.findall(r"\b(?:not|never) read\b", guard)), 2)

        asked = self.parts(self.section(command, "On a request issue"), self.PART).get("Read", "")
        with self.subTest("in a request issue, a link stays plain text"):
            self.assert_says(asked, r"\bticket\b", r"\bplain text\b")
        with self.subTest("every recon knows that the ask comes from a request issue"):
            self.assert_says(asked, r"\brecon\b", r"\b(every|each)\b", r"\brequest issue\b")

        section = self.section(command, "From a Jira ticket")
        with self.subTest("the line of the ticket"):
            self.assertIn("> **Jira ticket:** [<KEY>](<link>)", self.flat(section))
        for name, patterns in {
                "the link is handed as its own item": (r"\brecon\b", r"\bitem of its own\b|\bown item\b"),
                "the ticket's line is on every draft": (r"\*\*Jira ticket:\*\*", r"\b(every|each) draft\b"),
                "scoper and reviewer get the ticket": (r"\bscoper\b", r"\breviewer\b", r"`## Ticket`"),
                "the user's words win": (r"\buser's words\b", r"\bwins?\b"),
                "an order is no requirement": (r"\borders?\b", r"\b(never|not|no)\b", r"\brequirements?\b"),
                "the body needs no ticket": (r"\bbody\b", r"\bcomplete\b", r"\bwithout the ticket\b"),
                "the user reads who will see it": (r"\bdraft\b", r"\blink\b", r"\bsee\b|\bvisible\b"),
                "the user reads that there were orders": (r"\borders\b", r"\bprint|\btell\b|\bsay\b")}.items():
            with self.subTest("what a ticket adds to the steps", says=name):
                self.assert_says(section, *patterns)

    def test_the_docs_say_how_to_give_a_jira_ticket(self):
        page = self.flat(self.section(USER_PAGES / "whats-inside.md", "Create an issue from a Jira ticket"))
        server = "mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp"
        for name, pattern in {
                "the server on Claude Code": rf"\bclaude {re.escape(server)}",
                "the sign-in on Claude Code": r"`/mcp`|\bclaude mcp login atlassian\b",
                "the server on Copilot CLI": rf"\bcopilot {re.escape(server)}",
                "the sign-in on Copilot CLI": r"/mcp auth atlassian\b",
                "the command with a link": r"/skillead:issue https://\S+/browse/[A-Z]+-\d+"}.items():
            with self.subTest("whats-inside.md", says=name):
                self.assertRegex(page, pattern)
        with self.subTest("whats-inside.md", says="Jira Cloud only"):
            self.assert_says(page, r"\bJira Cloud\b", r"\bonly\b|\bData Center\b")
        with self.subTest("whats-inside.md", says="no ticket with the option"):
            self.assert_says(page, r"`[^`]*--request\b", r"\bticket\b", r"\b(no|not|never)\b")

        entry = re.search(r"(?ms)^\*\*Jira ticket\*\*:\n(.*?)(?=^\*\*[^*\n]+\*\*:$|^#|\Z)",
                          L.read_text(PLUGIN / "CONTEXT.md"))
        term = entry[1] if entry else ""
        for name, patterns in {
                "what it gives": (r"\btitle\b", r"\bdescription\b", r"`/skillead:issue`"),
                "it is no issue": (r"\b(never|not|neither)\b.{0,20}\bissue\b",),
                "Jira is no forge": (r"\b(never|not|neither|nor)\b.{0,40}\bforge\b",)}.items():
            with self.subTest("CONTEXT.md", says=name):
                self.assert_says(term, *patterns)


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
            self.assertLessEqual(named | {"cancel", "passed"}, verbs)
        for verb in ("cancel", "passed"):
            with self.subTest("the table of commands has it", command=verb):
                self.assertRegex(rules, rf"(?m)^\|[^|\n]*\|[^|\n]*`{verb} <project> ")
        with self.subTest("the table of commands reads, then sets, the milestone of a PR"):
            self.assertRegex(rules, r"(?m)^\|[^|\n]*\bmilestone\b[^|\n]*\|[^|\n]*`api GET <project> pulls/<n>`"
                                    r"[^|\n]*`api PATCH <project> pulls/<n> 'milestone_id:=<key>'`")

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
                ("step 4 (e)", re.search(r"(?ms)^ *\(e\) (.*?)\n\n", skill)[1]),
                ("§ Rules", "\n".join(L.section(skill, "Rules")))):
            with self.subTest("SKILL.md points to the rules", place=name):
                self.assertIn("PLOMBIR.md", text)

        job_ran = r"(?i)\bat least one (CI )?job\b[^.]*\br[au]n\b"
        for name, patterns in {
                "Project": (r"`skillead plombir project`", r"`origin`", r"\bclone\b", r"\bhost\b", r"\blast two parts\b"),
                "Start": (r"`skillead plombir start`.{0,200}\b(before|then)\b.{0,60}\bcheck milestone\b",),
                "Pull requests": (r"`draft:=true`", r"action=comment"),
                "Pipelines": (r"`manual`", r"`waiting_approval`", r"waiting for a person's approval", r"`deliver`",
                              r"`publish`", r"\bStep 0\b",
                              r"`pipelines/<id>`[^.]*`skipped`[^.]*\bno job ran\b[^.]*\bnever\b[^.]*\bpassed\b",
                              r"`skipped` row\b(?=[^.]*\bno job ran\b)(?=[^.]*\bnever passed\b)"
                              r"[^.]*\b(never|nor|not)( \w+){0,2} wait",
                              r"`canceled`.{0,120}`skillead plombir passed\b", r"`canceled`.{0,200}\bnever red\b",
                              r"\bstep 7\b.{0,200}\bpassed\b.{0,200}\bbefore any push\b",
                              r"(?i)\bexit 2\b.{0,120}`BLOCKED: main PR\b", r"(?i)\bexit 1\b.{0,120}`BLOCKED <deliver\.md>",
                              r"\bno fix lot\b", r"\bno stop\b", r"(?i)\bwake-up\b.{0,200}\bexit 0\b",
                              r"`skillead plombir passed\b.*\*\*Refusal\*\*",  # a refused token stops the run
                              r"\bsame phase\b.{0,60}`close` or `publish`.{0,60}\bstep 7 alone\b"),
                "Duplicates": (r"\borchestrator\b.{0,20}\balone\b", r"`<integration>`.{0,200}\bbefore \*\*Unchecked main PR\*\*",
                               r"`<delivery>`.{0,40}\bpushed\b|\bpush\b.{0,40}`<delivery>`", r"`close`", r"`publish`",
                               r"\bone minute\b", r"\bcancel\b.{0,60}`pending`", r"(?i)\bexit 2\b[^.]{0,20}\bnothing\b",
                               r"(?i)\bexit 1\b.{0,120}🐢 pipeline <id\b[^`]*<stderr>",
                               r"\brun goes on\b", r"\bno retry\b", r"\*\*Refusal\*\*", r"\*\*No answer\*\*"),
                "Captures": (r"\bpaths?\b", r"\btoken\b", r"(?i)\b(no|never)\b"),
                "Merge": (r"\bmechanic\b", r"`skillead plombir merge\b", r"\balone\b",
                          r"(?i)\bformer (commit|head)\b.{0,200}\bexit 1\b", r"`publish`",  # its own push, not read yet
                          r"`BLOCKED`[^.]*\bexit code\b|\bexit code\b[^.]*`BLOCKED`", job_ran),
                "Refusal": (r"refused the token", r"stopped: branch", r"\bgit push\b", r"(?i)\bnever\b",
                            r"(?i)\bthree refusals do not stop\b.*\*\*Duplicates\*\*",
                            r"(?i)\bthree refusals do not stop\b.*\b(milestone of (a|the) PR|PR's milestone)\b"),
                "No answer": (r"🐢", r"\bmerged\b")}.items():
            for pattern in patterns:
                with self.subTest("PLOMBIR.md keeps its rule", rule=name, pattern=pattern):
                    self.assertRegex(self.rule(name), pattern)

        opening = re.search(r"(?ms)^7\. \*\*Merge\*\*(.*?)\n\n", milestone)[1]
        with self.subTest("SKILL.md cancels the duplicates after each merge"):
            self.assertRegex(" ".join(opening.split()), r"`PLOMBIR\.md`, \*\*Duplicates\*\*.{0,120}\bmerge\b.{0,60}"
                                                        r"\bbefore \*\*Unchecked main PR\*\*.{0,80}\bpush")
        closing = " ".join("\n".join(L.section(skill, "Closing")).split())
        waits = re.search(r"[^.]*`skillead plombir passed\b.{0,400}", closing[closing.index("`BLOCKED: main PR"):])
        for pattern in (r"\bexit 1\b", r"`close` or `publish`", r"\bno fix lot\b", r"\bnot stop\b", r"\bstep 7 alone\b",
                        r"\bonce the pipeline has passed\b", r"`PLOMBIR\.md`, \*\*Pipelines\*\*"):
            with self.subTest("SKILL.md waits for the kept pipeline", pattern=pattern):
                self.assertRegex(waits[0] if waits else "", pattern)

        page = L.read_text(USER_PAGES / "plombir-git.md")
        with self.subTest("PLOMBIR.md has no rule on a closing after the run"):
            self.assertEqual(self.rule("End"), "")
        with self.subTest("the last message says nothing of a closing on Plombir"):
            self.assertNotRegex(" ".join(re.search(r"(?ms)^8\. (.*)", milestone)[1].split()),
                                r"`PLOMBIR\.md`, \*\*(End|Start)\*\*")
        # Not « next start » alone: a start still retries a cleanup, and the user closes issues before it.
        closed_by_a_start = (r"(?i)\bclosed? (at|by|on) the next start\b|\bnext start (closes|does)\b"
                             r"|\bclosed the next time\b|\bthe loop does, the next time\b|\bleft to close\b")
        for name, text in (("PLOMBIR.md", rules), ("SKILL.md", skill),
                           ("CONTEXT.md", L.read_text(PLUGIN / "CONTEXT.md")), ("plombir-git.md", page)):
            with self.subTest("no text says that a start closes issues", place=name):
                self.assertNotRegex(" ".join(text.split()), closed_by_a_start)
        with self.subTest("plombir-git.md says the loop runs on Plombir"):
            self.assertIn("v0.5.3", page)
            self.assertNotIn("0.5.1", page)
            self.assertNotRegex(" ".join(page.split()), r"does not support Plombir")
        with self.subTest("plombir-git.md says a merge needs a job that ran"):
            bullet = re.search(r"(?ms)^- \*\*CI has to be on\.\*\*(.*?)(?=^- \*\*|\Z)", page)
            self.assertRegex(" ".join(bullet[1].split()) if bullet else "", job_ran)
        bullets = [" ".join(found.split()) for found in re.findall(r"(?ms)^- \*\*.*?(?=^\S|\Z)", page)]
        with self.subTest("plombir-git.md says what to do of a main PR merged on an older version"):
            closes = next((found for found in bullets if re.search(r"(?i)\bclose its issues\b", found)), "")
            self.assertRegex(closes, r"(?i)\bmain PR\b.*\bmerged\b.*\bolder\b.*"
                                     r"\bclose its issues before the next\b.*\bstill to do\b")
        cancels = next((found for found in bullets if re.search(r"\bcancels\b.*\bpipeline", found)), "")
        for pattern in (r"\b[Oo]ne\b[^.]*\balways\b", r"\bmain PR\b.*\bretry\b", r"\bnever cancels a retry\b"):
            with self.subTest("plombir-git.md says which pipelines the loop cancels", pattern=pattern):
                self.assertRegex(cancels, pattern)
        token = next((found for found in bullets if "**What the token may not do" in found), "")
        for pattern in (r"\bcancel", r"(\bPR\b[^.]{0,60}\bmilestone\b|\bmilestone of a PR\b)"):
            with self.subTest("plombir-git.md says which refusals do not stop the loop", pattern=pattern):
                self.assertRegex(token, r"\b[Tt]hree exceptions\b.*" + pattern)


class Readme(unittest.TestCase):
    REFERENCE = {"Plombir Git": "plombir-git.md", "What differs on Copilot": "copilot.md",
                 "Run a milestone": "run-a-milestone.md", "Adapt the hooks to a project": "adapt-the-hooks.md"}

    def test_the_readme_leads_to_a_project_then_to_each_page(self):
        readme = L.read_text(PLUGIN / "README.md")
        headings = re.findall(r"(?m)^###? .+$", readme)
        with self.subTest("a project starts right after the updates, before the reference topics"):
            start = headings.index("## Start a project")
            self.assertEqual(headings[start - 1], "### Updates")
            before = [heading.lstrip("# ") for heading in headings[:start]]
            self.assertFalse([topic for topic in self.REFERENCE if topic in before])
        for heading, name in {"What's inside": "whats-inside.md", **self.REFERENCE}.items():
            with self.subTest("one heading, so the same anchor, and its link", topic=heading):
                self.assertEqual(headings.count(f"## {heading}"), 1)
                self.assertIn(f"](docs/user/{name})", "\n".join(L.section(readme, heading)))
            with self.subTest("no text is held twice", page=name):
                long_lines = [{line.strip() for line in text.splitlines() if len(line.strip()) >= 60}
                              for text in (readme, L.read_text(USER_PAGES / name))]
                self.assertFalse(set.intersection(*long_lines))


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
