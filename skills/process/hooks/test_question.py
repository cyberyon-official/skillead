#!/usr/bin/env python3
"""Checks how the loop holds an issue on a question: python3 skills/process/hooks/test_question.py

Stdlib unittest, Linux/macOS/Windows. The forge CLI is faked: no network.
"""
import argparse
import contextlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qsl, urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
from test_hooks import SECTIONS, HookCase  # noqa: E402

FORGES = ("gh", "glab")
PROJECT = {"gh": "g/p", "glab": "g%2Fp"}
ISSUE_URL = {"gh": "https://github.com/g/p/issues/", "glab": "https://gitlab.com/g/p/-/issues/"}
MISSING = {"gh": "GraphQL: Could not resolve to an issue or pull request with the number of {n}. (repository.issue)",
           "glab": "glab: 404 Not found (HTTP 404)"}
MODES = ([], ["--blockers"], SECTIONS)
TEMPLATE = "".join(f"**{name}:**\nx\n" for name in SECTIONS)
OUTAGE = (1, "", "HTTP 502: Bad gateway")

API = argparse.ArgumentParser(allow_abbrev=False)
API.add_argument("path")
API.add_argument("-X", "--method")
API.add_argument("-H", "--header", action="append")
API.add_argument("-f", "-F", "--field", "--raw-field", dest="fields", action="append", default=[])


class ForgeCli:
    """`gh` and `glab` on one project: issues, comments, members, reactions.

    A request it does not know raises AssertionError, never a forge error.
    """

    def __init__(self, forge):
        self.forge = forge
        self.issues = {}
        self.comments = {}  # issue number → its comments, oldest first
        self.marked = []  # id of the comment of each 👀 sent
        self.broken = {}  # request kind → (exit code, stdout, stderr) of a failing call
        self.people = {"ann": {"writes": True}, "loop-user": {"writes": True}, "reader": {"writes": False},
                       "helper[bot]": {"writes": True, "bot": True}}  # not listed → an outsider
        self.ids = {name: 70 + k for k, name in enumerate([*self.people, "outsider"])}

    def issue(self, n, body="", labels=(), opened=True, author="ann", **more):
        """A new issue; body None: the forge's `null`; more: other fields of its entry in the list."""
        self.issues[n] = {"body": body if body is None else f"{body}\n{TEMPLATE}", "labels": list(labels),
                          "open": opened, "author": author, "more": more}

    def comment(self, n, author, body, eyes=False, system=False):
        """The id and the URL of a new comment on issue n; author None: GitHub's `user: null`."""
        number = 1001 + sum(map(len, self.comments.values()))
        self.comments.setdefault(n, []).append(
            {"id": number, "author": author, "body": body, "eyes": eyes, "system": system})
        return number, ISSUE_URL[self.forge] + f"{n}#{'issuecomment-' if self.forge == 'gh' else 'note_'}{number}"

    def question(self, n, text="Which color?", author="loop-user"):
        return self.comment(n, author, f"{check.QUESTION}\n{text}")

    def run(self, argv, **_):
        if argv[0] != self.forge:
            raise AssertionError(f"unknown command: {argv}")
        if argv[1:3] == ["issue", "view"] and self.forge == "gh":
            kind, answer = f"issue {argv[3]}", self.view(argv)
        elif argv[1] == "api":
            kind, answer = self.api(argv)
        else:
            raise AssertionError(f"unknown command: {argv}")
        failure = self.broken.get(kind)
        if failure is None and answer is None:
            failure = (1, "", MISSING[self.forge].format(n=kind.split()[-1]))
        return subprocess.CompletedProcess(argv, *(failure or (0, json.dumps(answer), "")))

    def view(self, argv):
        n = int(argv[3])
        if argv[argv.index("-R") + 1] != PROJECT["gh"]:
            raise AssertionError(f"unknown project: {argv}")
        if n not in self.issues:
            return None
        issue = self.issues[n]
        shown = {"number": n, "body": issue["body"], "state": "OPEN" if issue["open"] else "CLOSED",
                 "labels": [{"name": name} for name in issue["labels"]], "url": f"{ISSUE_URL['gh']}{n}"}
        return {name: shown[name] for name in argv[argv.index("--json") + 1].split(",")}

    def api(self, argv):
        """(request kind, answer) of `gh api` or `glab api`."""
        request = API.parse_args(argv[2:])
        address = urlsplit(request.path)
        fields = dict(parse_qsl(address.query), **dict(f.split("=", 1) for f in request.fields))
        method = request.method or ("POST" if request.fields else "GET")
        root = f"{'repos' if self.forge == 'gh' else 'projects'}/{PROJECT[self.forge]}/"
        path = address.path.lstrip("/")
        route = [method, *(path[len(root):] if path.startswith(root) else path).split("/")]
        gitlab = self.forge == "glab"
        if gitlab and route[:2] == ["GET", "users"] and len(route) == 3:
            name = next(name for name, number in self.ids.items() if str(number) == route[2])
            return "users", {"id": int(route[2]), "username": name, "bot": self.people.get(name, {}).get("bot", False)}
        if path.startswith(root):
            if route == ["GET", "issues"]:
                state = fields.get("state", "all" if gitlab else "open")
                shown = [self.listed(n) for n in sorted(self.issues, reverse=True)]
                return "issues", self.page([i for i in shown if state in ("all", i["state"])], fields)
            if gitlab and route[:2] == ["GET", "issues"] and len(route) == 3:
                return f"issue {route[2]}", self.gitlab_issue(int(route[2]))
            if route[:2] == ["GET", "issues"] and route[3:] == ["notes" if gitlab else "comments"]:
                shown = [self.shown(entry) for entry in self.comments.get(int(route[2]), [])]
                if gitlab and fields.get("sort") != "asc":
                    shown.reverse()
                return "comments", self.page(shown, fields)
            if route == (["GET", "members", "all"] if gitlab else ["GET", "collaborators"]):
                return "members", self.page([self.member(name) for name in self.people], fields)
            if route[1] == "issues" and route[-1] == ("award_emoji" if gitlab else "reactions"):
                entry = self.reacted(route, gitlab)
                if method == "GET":
                    name = {"name": "eyes"} if gitlab else {"content": "eyes"}
                    return "reactions", self.page([name] if entry["eyes"] else [], fields)
                if method == "POST" and fields.get("name" if gitlab else "content") == "eyes":
                    if "reactions" not in self.broken:
                        self.marked.append(entry["id"])
                        entry["eyes"] = True
                    return "reactions", {"id": 1}
        raise AssertionError(f"unknown request: {argv}")

    def gitlab_issue(self, n):
        if n not in self.issues:
            return None
        issue = self.issues[n]
        return {"iid": n, "description": issue["body"], "state": "opened" if issue["open"] else "closed",
                "labels": issue["labels"], "web_url": f"{ISSUE_URL['glab']}{n}"}

    def listed(self, n):
        """Issue n as an entry of the forge's list; its `id` is not its number."""
        issue, author = self.issues[n], self.issues[n]["author"]
        if self.forge == "glab":
            return {**self.gitlab_issue(n), "id": 5000 + n, "author": {"id": self.ids[author], "username": author},
                    **issue["more"]}
        return {"id": 5000 + n, "number": n, "body": issue["body"], "state": "open" if issue["open"] else "closed",
                "html_url": f"{ISSUE_URL['gh']}{n}",
                "user": author and {"id": self.ids[author], "login": author, "type": self.kind(author)},
                **issue["more"]}

    def reacted(self, route, gitlab):
        """The comment a reaction request names."""
        owner, number = (route[2], route[4]) if gitlab else (None, route[3])
        if route[3 if gitlab else 2] != ("notes" if gitlab else "comments") or len(route) != (6 if gitlab else 5):
            raise AssertionError(f"unknown reaction request: {route}")
        return next(entry for n, entries in self.comments.items() for entry in entries
                    if entry["id"] == int(number) and owner in (None, str(n)))

    def shown(self, entry):
        """A comment as the forge answers it; a GitLab note has no URL."""
        author = entry["author"]
        if self.forge == "glab":
            return {"id": entry["id"], "body": entry["body"], "system": entry["system"],
                    "author": {"id": self.ids[author], "username": author, "state": "active"}}
        n = next(n for n, entries in self.comments.items() if entry in entries)
        return {"id": entry["id"], "body": entry["body"], "reactions": {"eyes": int(entry["eyes"])},
                "html_url": f"{ISSUE_URL['gh']}{n}#issuecomment-{entry['id']}",
                "user": author and {"id": self.ids[author], "login": author, "type": self.kind(author)}}

    def member(self, name):
        writes = self.people[name]["writes"]
        if self.forge == "glab":
            return {"id": self.ids[name], "username": name, "state": "active", "access_level": 30 if writes else 20}
        return {"id": self.ids[name], "login": name, "type": self.kind(name),
                "permissions": {"pull": True, "push": writes}}

    def kind(self, name):
        return "Bot" if self.people.get(name, {}).get("bot") else "User"

    @staticmethod
    def page(entries, fields):
        size, page = int(fields.get("per_page", 20)), int(fields.get("page", 1))
        return entries[(page - 1) * size:page * size]


class WaitingIssue(HookCase):
    @contextlib.contextmanager
    def project_on(self, forge):
        """A new empty project, the forge's CLI in place of the real one."""
        cli = ForgeCli(forge)
        with self.subTest(forge=forge), mock.patch.object(subprocess, "run", cli.run):
            yield cli

    def issue_verdict(self, cli, n, want, reason=None, modes=MODES):
        for mode in modes:
            with self.subTest(issue=n, mode=mode):
                got = self.call(check.main, ["issue", cli.forge, PROJECT[cli.forge], str(n), *mode])
                self.assertEqual(got, want, self.reason)
                if reason is not None:
                    self.assertEqual(self.reason, reason)

    def answers(self, cli, n, want="pass"):
        """The lines `check answers` prints, blank ones left out."""
        got = self.call(check.main, ["answers", cli.forge, PROJECT[cli.forge], str(n)])
        self.assertEqual(got, want, self.reason)
        return [line for line in self.out.splitlines() if line.strip()]

    def test_a_question_holds_the_issue_with_its_link(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                for n, label in ((1, "blocked-waiting"), (2, "Blocked-Waiting")):
                    cli.issue(n, labels=["bug", label])
                    cli.comment(n, "ann", "Please hurry.")
                    _, url = cli.question(n)
                    self.issue_verdict(cli, n, "deny", f"waiting issue, no answer yet — {url}")
                self.assertEqual(cli.marked, [])

    def test_issues_behind_a_waiting_one_wait(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(1, labels=["blocked-waiting"])
                _, url = cli.question(1)
                cli.issue(2, "Blocked by #1")
                cli.issue(3, "Blocked by #2")
                cli.issue(4, "Blocked by #5")
                cli.issue(5, "Blocked by #4")
                cli.issue(6, "Blocked by #98")
                cli.issue(7)
                cli.issue(8, labels=["blocked-waiting"])
                cli.issue(9, "Blocked by #8")
                cli.issue(10, "Blocked by #404")
                cli.issue(404)
                cli.broken["issue 404"] = (1, "", "HTTP 502: Bad gateway, issue 404")
                behind = f"blocked by #1, a waiting issue — {url}"
                for n in (2, 3):
                    self.issue_verdict(cli, n, "deny", behind)
                self.issue_verdict(cli, 9, "deny",
                                   'blocked by #8, on hold by label "blocked-waiting" — remove the label on #8')
                for n in (4, 6, 7):
                    self.issue_verdict(cli, n, "pass", modes=[[]])
                self.issue_verdict(cli, 7, "pass")
                self.issue_verdict(cli, 4, "deny", "blocked by #5", modes=MODES[1:])
                self.issue_verdict(cli, 6, "error", modes=MODES[1:])
                self.issue_verdict(cli, 10, "error", "HTTP 502: Bad gateway, issue 404")
                with mock.patch.dict(os.environ, {"LOOP_INTEGRATED": "1"}):
                    self.issue_verdict(cli, 2, "pass")
                    self.issue_verdict(cli, 3, "pass", modes=[[]])
                cli.comment(1, "ann", "Blue.")
                for n in (2, 3):
                    self.issue_verdict(cli, n, "deny", behind)
                self.assertEqual(cli.marked, [])

    def test_an_answer_frees_the_issue(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                printed, answers = {}, {}
                for n in (1, 2):
                    cli.issue(n, labels=["blocked-waiting"])
                    printed[n] = ["## Comments"]
                    for k in range(120):
                        _, url = cli.comment(n, "ann", f"Older {k}")
                        printed[n] += [f"### Comment of ann — {url}", f"Older {k}"]
                    _, question = cli.question(n)
                    answers[n], answer = cli.comment(n, "ann", "Blue.")
                    printed[n] += [f"### Question of the loop — {question}", "Which color?",
                                   f"### Answer of ann — {answer}", "Blue."]
                    self.issue_verdict(cli, n, "pass")
                self.assertEqual(cli.marked, [])
                self.assertEqual(self.answers(cli, 1), printed[1])
                self.assertEqual(cli.marked, [answers[1]])

    def test_an_answer_already_marked_still_decides(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(1, labels=["blocked-waiting"])
                _, question = cli.question(1)
                _, answer = cli.comment(1, "ann", "Blue.", eyes=True)
                for labels in (["blocked-waiting"], []):
                    with self.subTest(labels=labels):
                        cli.issues[1]["labels"] = labels
                        self.issue_verdict(cli, 1, "pass")
                        self.assertEqual(self.answers(cli, 1), [
                            "## Comments", f"### Question of the loop — {question}", "Which color?",
                            f"### Answer of ann — {answer}", "Blue."])
                if cli.forge == "glab":  # GitHub accepts the same reaction twice
                    self.assertEqual(cli.marked, [])

    def test_a_new_question_waits_for_its_own_answer(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(1, labels=["blocked-waiting"])
                _, first_question = cli.question(1)
                first, first_answer = cli.comment(1, "ann", "Blue.")
                _, second_question = cli.question(1, "Which blue?")
                self.issue_verdict(cli, 1, "deny", f"waiting issue, no answer yet — {second_question}")
                printed = ["## Comments", f"### Question of the loop — {first_question}", "Which color?",
                           f"### Answer of ann — {first_answer}", "Blue.",
                           f"### Question of the loop — {second_question}", "Which blue?"]
                self.assertEqual(self.answers(cli, 1), printed)
                self.assertEqual(cli.marked, [first])
                second, second_answer = cli.comment(1, "ann", "Navy.")
                self.issue_verdict(cli, 1, "pass")
                self.assertEqual(self.answers(cli, 1), [*printed, f"### Answer of ann — {second_answer}", "Navy."])
                self.assertEqual(set(cli.marked), {first, second})

    def test_only_people_who_can_write_answer(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                ignored = [("outsider", {}, "Red."), ("reader", {}, "Red."), ("helper[bot]", {}, "Red."),
                           ("loop-user", {}, f"{check.LOOP_NOTE}\nRed.")]
                if cli.forge == "glab":
                    ignored.append(("ann", {"system": True}, "added ~bug label"))
                else:
                    ignored.append((None, {}, "Red."))
                for n, (author, more, body) in enumerate(ignored, 1):
                    with self.subTest(author=author, body=body):
                        cli.issue(n, labels=["blocked-waiting"])
                        _, question = cli.question(n)
                        cli.comment(n, author, body, **more)
                        self.issue_verdict(cli, n, "deny", f"waiting issue, no answer yet — {question}")
                        self.assertEqual(self.answers(cli, n), [
                            "## Comments", f"### Question of the loop — {question}", "Which color?"])
                self.assertEqual(cli.marked, [])

                cli.issue(10)
                cli.comment(10, "outsider", "Red.")
                self.assertEqual(self.answers(cli, 10), [])

                cli.issue(11, labels=["blocked-waiting"])
                _, question = cli.question(11)
                answered, answer = cli.comment(11, "ann", "Blue.")
                cli.question(11, "Any news?", author="outsider")
                self.issue_verdict(cli, 11, "pass")
                self.assertEqual(self.answers(cli, 11), [
                    "## Comments", f"### Question of the loop — {question}", "Which color?",
                    f"### Answer of ann — {answer}", "Blue."])
                self.assertEqual(cli.marked, [answered])

                cli.issue(12, labels=["blocked-waiting"])
                cli.question(12)
                quoting, answer = cli.comment(12, "ann", f"> {check.QUESTION}\n> Which color?\n\nBlue.")
                self.issue_verdict(cli, 12, "pass")
                self.assertIn(f"### Answer of ann — {answer}", self.answers(cli, 12))
                self.assertEqual(cli.marked, [answered, quoting])

    def test_removing_the_label_frees_the_issue(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(1)
                _, first_question = cli.question(1)
                self.issue_verdict(cli, 1, "pass")
                printed = self.answers(cli, 1)
                self.assertEqual(printed, ["## Comments", f"### Question of the loop — {first_question}", "Which color?"])
                cli.issues[1]["labels"] = ["blocked-waiting"]
                self.issue_verdict(cli, 1, "deny", f"waiting issue, no answer yet — {first_question}")
                _, second_question = cli.question(1, "Which blue?")
                self.issue_verdict(cli, 1, "deny", f"waiting issue, no answer yet — {second_question}")
                self.assertNotIn(second_question, "\n".join(printed))
                self.assertEqual(cli.marked, [])

    def test_another_hold_is_not_lifted_by_an_answer(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                message = 'on hold by label "{}" — remove the label, then start the loop again'
                for n, labels in ((1, ["blocked-waiting", "blocked-external"]),
                                  (2, ["blocked-external", "blocked-waiting"])):
                    cli.issue(n, labels=labels)
                    cli.question(n)
                    cli.comment(n, "ann", "Blue.")
                    self.issue_verdict(cli, n, "deny", message.format("blocked-external"))
                cli.issue(3, labels=["blocked-waiting"])
                cli.comment(3, "ann", "Blue.")
                self.issue_verdict(cli, 3, "deny", message.format("blocked-waiting"))

    def test_a_forge_error_is_never_a_verdict(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(1, labels=["blocked-waiting"])
                cli.question(1)
                cli.comment(1, "ann", "Blue.")
                unreadable, incomplete = (0, "<html>", ""), (0, '{"message": "x"}', "")
                reads = ("comments", "members") if cli.forge == "gh" else ("comments", "members", "users")
                cases = [(kind, answer) for kind in reads for answer in (OUTAGE, unreadable, incomplete)]
                for kind, answer in [*cases, ("reactions", OUTAGE), ("reactions", unreadable)]:
                    with self.subTest(kind=kind, answer=answer):
                        cli.broken = {kind: answer}
                        reason = "HTTP 502" if answer == OUTAGE else "unreadable"
                        if kind != "reactions":
                            self.issue_verdict(cli, 1, "error")
                            self.assertIn(reason, self.reason)
                        self.answers(cli, 1, "error")
                        self.assertIn(reason, self.reason)

    def created(self, cli, want="pass"):
        """The lines `check created` prints for request issue 7."""
        got = self.call(check.main, ["created", cli.forge, PROJECT[cli.forge], "7"])
        self.assertEqual(got, want, self.reason)
        return self.out.splitlines()

    def test_only_a_draft_published_by_a_writer_counts_as_created(self):
        line = "<!-- skillead:draft 7/{} -->\n**Category:** bug".format
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(3, "\n" + line("export-csv"), opened=False, author="loop-user")
                for n in range(7, 108):  # the list shows the newest first: issue 3 is on its second page
                    cli.issue(n)
                cli.issue(110, "Copied:\n" + line("in-the-middle"))
                cli.issue(111, "<!-- skillead:draft 70/other-request -->")
                cli.issue(112, None)
                cli.broken = {"members": OUTAGE}  # nobody to judge: the members are not read
                cli.issues[3]["body"], kept = None, cli.issues[3]["body"]
                self.assertEqual(self.created(cli), [])

                cli.broken, cli.issues[3]["body"] = {}, kept
                cli.issue(120, line("import-csv"))
                strangers = ["reader", "outsider", "helper[bot]", *([None] if forge == "gh" else [])]
                for n, author in enumerate(strangers, 121):
                    cli.issue(n, line("export-csv"), author=author)
                if forge == "gh":  # its list of issues holds the pull requests
                    cli.issue(130, line("pull-request"), pull_request={"url": "https://api.github.com/x"})
                self.assertEqual(sorted(self.created(cli)), [f"export-csv #3 {ISSUE_URL[forge]}3",
                                                             f"import-csv #120 {ISSUE_URL[forge]}120"])

    def test_an_unread_list_of_issues_is_never_an_empty_one(self):
        for forge in FORGES:
            with self.project_on(forge) as cli:
                cli.issue(3, "<!-- skillead:draft 7/export-csv -->")
                for kind in ("issues", "members"):
                    with self.subTest(kind=kind):
                        cli.broken = {kind: OUTAGE}
                        self.assertEqual(self.created(cli, "error"), [])
                        self.assertIn("HTTP 502", self.reason)


if __name__ == "__main__":
    unittest.main(verbosity=1)
