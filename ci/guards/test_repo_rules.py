"""Guards on the repo's own docs — the rules CLAUDE.md states, checked by machine."""
import os
import re
import subprocess
import unittest

from _repo import ROOT, exists, files, path_like, prose_lines, read, rel

CLAUDE_MD_CEILING = 5000  # bytes

# Docs that hold rules: they speak in the present, history lives in Git.
RULE_DOCS = ["CLAUDE.md", "AGENTS.md", "CODING_STANDARDS.md", "CONTEXT.md", "PRODUCT.md", "DESIGN.md",
             "docs/agents/**/*.md", "docs/ux-writing/**/*.md", "docs/review-checklist.md",
             "docs/testing.md", "docs/tests-e2e.md", "docs/adr/*.md"]
HISTORY = [
    (re.compile(r"\b\d{4}-\d{2}-\d{2}\b"), "date"),
    (re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"), "date"),
    (re.compile(r"(?<![\w&/])[#!]\d+\b"), "issue or MR number"),
    (re.compile(r"\b(MR|PR|merge request|pull request)\s*#?\d+\b", re.I), "MR number"),
]
SUPERSEDE = ("\nTo supersede: write a new accepted ADR from docs/adr/0000-template.md, with a line "
             "\"Supersedes NNNN[, NNNN]\" naming each ADR it replaces; in each of those, change only the status line, "
             "to \"Superseded by\" the new number; update docs/adr/README.md: "
             "a row for the new ADR, the status of the others.")


def git(*args):
    """Output of git at the repo root, empty without a repository or a commit."""
    if not any((folder / ".git").exists() for folder in (ROOT, *ROOT.parents)):
        return ""
    try:
        result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                env={**os.environ, "LC_ALL": "C"})
    except OSError as error:
        raise AssertionError(f"git did not start ({error}), so no accepted ADR was compared with its earlier version. "
                             "Install git or add it to the PATH, then run the guards again.") from None
    if result.returncode and "does not have any commits yet" not in result.stderr:
        raise AssertionError("git could not answer, so no accepted ADR was compared with its earlier version. "
                             f"Correct what git reports, then run the guards again:\n{result.stderr}")
    return result.stdout


class ClaudeMd(unittest.TestCase):
    def test_claude_md_ceiling(self):
        for name in ("CLAUDE.md", "AGENTS.md"):
            if exists(name):
                size = len(read(name).encode("utf-8"))
                self.assertLess(size, CLAUDE_MD_CEILING,
                                f"{name} is {size} bytes: move rules to the file its table points to")

    def test_pointers_resolve(self):
        missing = []
        for name in ("CLAUDE.md", "AGENTS.md", "CODING_STANDARDS.md"):
            if not exists(name):
                continue
            for number, line in prose_lines(read(name)):
                for span in re.findall(r"`([^`]+)`", line):
                    for token in span.split():
                        path = path_like(token)
                        if path and not exists(path):
                            missing.append(f"{name}:{number}: {path}")
        for path in files("**/*.md"):
            # An accepted ADR is frozen, dead links included.
            if ".git" in path.parts or re.match(r"docs/adr/\d{4}-", rel(path)):
                continue
            for number, line in prose_lines(path.read_text(encoding="utf-8")):
                for target in re.findall(r"\]\(([^)#\s]+)", line):
                    if "://" not in target and not target.startswith("mailto:") \
                            and not (path.parent / target).exists():
                        missing.append(f"{rel(path)}:{number}: {target}")
        self.assertFalse(missing, "pointers to nothing:\n" + "\n".join(missing))


class RuleDocs(unittest.TestCase):
    def test_rules_have_no_history(self):
        found = []
        for path in files(*RULE_DOCS):
            text = path.read_text(encoding="utf-8")
            status = re.search(r"(?m)^Status: (.*)", text)
            if re.match(r"docs/adr/\d{4}-", rel(path)) and status and status.group(1).startswith("Superseded by "):
                continue
            for number, line in prose_lines(text):
                for pattern, kind in HISTORY:
                    m = pattern.search(line)
                    if m:
                        found.append(f"{rel(path)}:{number}: {kind} « {m.group(0)} »")
        self.assertFalse(found, "Git keeps the history, the rule speaks in the present:\n" + "\n".join(found)
                         + "\nRemove each one: correct it in place. But an ADR already committed as Accepted is "
                           "frozen: leave its text, supersede it with an ADR that cites none." + SUPERSEDE)

    def test_standards_index_matches_guides(self):
        if not exists("CODING_STANDARDS.md"):
            self.skipTest("no CODING_STANDARDS.md")
        listed = set(re.findall(r"`(docs/agents/[^`]+\.md)`", read("CODING_STANDARDS.md")))
        present = {rel(p) for p in files("docs/agents/*.md")}
        self.assertEqual(sorted(present - listed), [], "guides missing from CODING_STANDARDS.md")
        self.assertEqual(sorted(listed - present), [], "CODING_STANDARDS.md lists missing guides")

    def test_review_checklist_is_numbered(self):
        if not exists("docs/review-checklist.md"):
            self.skipTest("no checklist")
        numbers = [int(m.group(1)) for _, line in prose_lines(read("docs/review-checklist.md"))
                   for m in [re.match(r"(\d+)\. ", line)] if m]
        self.assertEqual(numbers, list(range(1, len(numbers) + 1)),
                         "numbers are stable: retire a rule by striking it, never renumber")

    def test_glossary_terms_are_unique(self):
        if not exists("CONTEXT.md"):
            self.skipTest("no CONTEXT.md")
        terms = [m.group(1).strip().lower() for _, line in prose_lines(read("CONTEXT.md"))
                 for m in [re.match(r"\*\*(.+?)\*\*\s*:", line)] if m]
        duplicates = sorted({t for t in terms if terms.count(t) > 1})
        self.assertFalse(duplicates, f"one concept, one entry: {duplicates}")


class Adrs(unittest.TestCase):
    def test_adrs_are_indexed(self):
        adrs = [p for p in files("docs/adr/[0-9][0-9][0-9][0-9]-*.md") if not p.name.startswith("0000")]
        numbers = [int(p.name[:4]) for p in adrs]
        self.assertEqual(numbers, list(range(1, len(adrs) + 1)), "ADR numbers run from 0001 without gaps")
        index = read("docs/adr/README.md") if exists("docs/adr/README.md") else ""
        settled = set()  # accepted, or replaced by an ADR that is
        superseded, supersedes = set(), set()  # (old, new) pairs, as each side tells them
        for path in adrs:
            text = path.read_text(encoding="utf-8")
            line = re.search(r"(?m)^Status: (.*)", text)
            self.assertTrue(line, f"{rel(path)}: has a \"Status:\" line")
            status = line.group(1)
            self.assertRegex(status, r"^(Proposed|Accepted|Superseded by \d{4})$",
                             f"{rel(path)}: status is Proposed, Accepted or Superseded by NNNN")
            self.assertRegex(index, rf"(?m)^\|.*{re.escape(path.name)}\).*\| *{status} *\| *$",
                             f"{rel(path)}: its row in docs/adr/README.md ends with its status")

            # Raw format keeps the parents a partial fetch cut.
            statuses = "^Status: " if status == "Proposed" else "^Status: (Accepted|Superseded by )"
            if "\nparent " in git("log", "--max-parents=0", "-G", statuses, "--format=raw", "--", rel(path)):
                self.fail(f"{rel(path)}: this checkout has only part of the history, so the accepted version to "
                          "compare with may be missing. Fetch the whole history, then run the guards again: "
                          "git fetch --unshallow\n"
                          "In CI: \"fetch-depth: 0\" for actions/checkout, GIT_DEPTH: \"0\" for GitLab.")
            # Not HEAD: a committed edit is already in it.
            accepted = git("log", "--reverse", "-G", "^Status: Accepted", "--format=%H", "--", rel(path)).split()
            if accepted:
                self.assertNotEqual(status, "Proposed", f"{rel(path)}: was accepted, never goes back to Proposed")
                body, frozen = (re.sub(r"(?m)^Status: .*", "", version, count=1)
                                for version in (text, git("show", f"{accepted[0]}:./{rel(path)}")))
                self.assertEqual(body, frozen,
                                 f"{rel(path)}: accepted, its body is frozen, only its status line may change. "
                                 "Copy your new text elsewhere, then restore the accepted one:\n"
                                 f"git checkout {accepted[0]} -- \"{rel(path)}\"\n"
                                 "If the ADR was superseded, put its status line back; "
                                 "otherwise supersede it with an ADR that holds your new text." + SUPERSEDE)

            number = path.name[:4]
            if status == "Accepted":
                settled.add(number)
            lines = [line for _, line in prose_lines(text) if re.match(r"Supersedes\b", line)]
            well_formed = [line for line in lines if re.fullmatch(r"Supersedes \d{4}(, \d{4})*", line)]
            supersedes.update((old, number) for line in well_formed for old in re.findall(r"\d{4}", line))
            if status.startswith("Superseded by "):
                superseded.add((number, status[-4:]))
            else:
                malformed = [line for line in lines if line not in well_formed]
                if not text.startswith(f"# {number} "):
                    malformed.append(text.split("\n", 1)[0])
                self.assertEqual(malformed, [],
                                 f"{rel(path)}: a \"Supersedes\" line reads Supersedes NNNN[, NNNN], prose never "
                                 f"starts a line with that word, and the title starts with \"# {number} \": ADRs are "
                                 "linked by these numbers. Correct it in place. But an ADR already committed as "
                                 "Accepted is frozen: leave its text, supersede it. If another ADR says "
                                 f"\"Superseded by {number}\" because of a malformed \"Supersedes\" line, "
                                 "supersede it too." + SUPERSEDE)
        self.assertEqual(superseded, supersedes,
                         "(old, new) pairs: \"Superseded by\" in the old ADR, \"Supersedes\" in the new one. "
                         "If the new ADR lacks its \"Supersedes\" line, add it. But if that ADR is already committed "
                         "as Accepted, it is frozen: write a new ADR that supersedes both the old one "
                         "and the ADR now in force." + SUPERSEDE)
        for _ in superseded:
            settled.update(old for old, new in superseded if new in settled)
        unsettled = [f"{old} -> {new}" for old, new in sorted(superseded) if old not in settled]
        self.assertFalse(unsettled, "a superseded ADR leads to an accepted one, never back to itself:\n"
                         + "\n".join(unsettled)
                         + "\nIf the last ADR is Proposed, accept it, or set the ADR it replaces back to Accepted and "
                           "remove that number from its \"Supersedes\" line. In a loop, set the ADR in force back to "
                           "Accepted and remove its number from the \"Supersedes\" line that names it. "
                           "Update docs/adr/README.md to match.")


if __name__ == "__main__":
    unittest.main()
