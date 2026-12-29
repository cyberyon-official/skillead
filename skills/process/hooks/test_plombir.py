#!/usr/bin/env python3
"""Plombir issues, against a fake instance: python3 skills/process/hooks/test_plombir.py"""
import json
import re
import socketserver
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.dont_write_bytecode = True
HOOKS = Path(__file__).resolve().parent
sys.path.insert(0, str(HOOKS))
import _lib as L  # noqa: E402
from test_hooks import ISSUE_GUARD, HookCase, git  # noqa: E402

PLOMBIR = HOOKS / "plombir.py"
CHECK = HOOKS / "check.py"
TOKEN = "fake-token-for-tests"
REPOSITORY = "/api/v1/repos/g/p/"
REQUESTS_MAX = 1000  # ends a client that pages through a list without pages
CUT = None  # a reply: the connection closes without an answer
ECHO = {"error": {"code": "refused", "message": f"bad token {TOKEN}"}}
MERGE_SHA = "e" * 40
MERGING = "a merge is under way: look at the branch, then set the state of the pull request"


def refusal(status, message, reason=None):
    return status, {}, {"error": {"code": "REFUSED", "message": message, **({"reason": reason} if reason else {})}}


class Answer(BaseHTTPRequestHandler):
    def respond(self):
        server, path, query = self.server, urlsplit(self.path).path, parse_qs(urlsplit(self.path).query)
        length = int(self.headers.get("Content-Length") or 0)
        sent = json.loads(self.rfile.read(length)) if length else None
        server.requests.append((self.command, path, self.headers["Authorization"], sent))
        route = (self.command, path.removeprefix(REPOSITORY))
        if len(server.requests) > REQUESTS_MAX:
            reply = refusal(500, "too many requests")
        elif route in server.replies:
            reply = server.replies[route]
        elif server.reply and path != "/health":
            reply = server.reply
        else:
            reply = self.usual_reply(path, query, sent)
        if reply is CUT:
            self.close_connection = True
            return
        status, headers, answer = reply
        text = answer if isinstance(answer, str) else json.dumps(answer)
        self.send_response(status)
        for name, value in {**headers, "Content-Length": str(len(text.encode()))}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(text.encode())

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = respond

    def usual_reply(self, path, query, sent):
        """What the instance answers, its state changed by a write."""
        server = self.server
        if path == "/health":
            return server.health
        if path == REPOSITORY.rstrip("/"):
            return 200, {}, server.repository
        if path.startswith("/api/v1/orgs/g/"):
            return self.organization_reply(path.removeprefix("/api/v1/orgs/g/").split("/"))
        if not path.startswith(REPOSITORY):
            return refusal(404, "repository not found")
        match [self.command, *path.removeprefix(REPOSITORY).split("/")]:
            case ["GET", ("issues" | "pulls" | "pipelines") as name]:
                return 200, {}, self.paged(self.filtered(getattr(server, name), query), query)
            case ["GET", ("milestones" | "labels" | "collaborators") as name]:
                return 200, {}, self.filtered(getattr(server, name), query)
            case ["GET", "issues", number, "comments"]:
                comments = server.comments.get(int(number), [])
                if query.keys() & {"page", "per_page"}:  # every comment when none is given
                    size, page = int(query.get("per_page", ["20"])[0]), int(query.get("page", ["1"])[0])
                    comments = comments[(page - 1) * size:page * size]
                return 200, {}, comments
            case ["GET", ("issues" | "pulls") as name, number]:
                return self.changed(name, number, {})
            case ["GET", "pipelines", number]:
                for pipeline in server.pipelines:
                    if str(pipeline["id"]) == number:
                        stages = [{"stage": {"name": f"stage {order}"}, "jobs": [{"status": status}]}
                                  for order, status in enumerate(server.jobs[pipeline["id"]])]
                        return 200, {}, {"pipeline": pipeline, "stages": stages}
                return refusal(404, "pipeline not found")
            case ["PATCH", "issues", number]:
                labels = {"labels": json.dumps(sent["labels"])} if "labels" in sent else {}
                return self.changed("issues", number, {**sent, **labels})
            case ["PATCH", "pulls", number]:
                draft = {"is_draft": sent["draft"]} if "draft" in sent else {}
                return self.changed("pulls", number, {**sent, **draft})
            case ["POST", "pulls", number, "merge"]:
                return self.merge_reply(server.found("pulls", number), sent)
            case ["POST", "pipelines", number, "cancel"]:
                return self.cancel_reply(number)
            case ["POST", "issues", "comments", comment, "reactions"]:
                known = [c["id"] for comments in server.comments.values() for c in comments]
                if int(comment) not in known or sent != {"content": "eyes"}:
                    return refusal(404, "comment not found")
                already = int(comment) in server.eyes
                server.eyes.append(int(comment))
                return (200 if already else 201), {}, {"id": 1, "content": "eyes"}
            case ["POST", "issues"]:
                link = {"html_url": f"{server.external_url}{path}/7"} if server.external_url else {}
                return 201, {}, {"number": 7, "state": "open", "title": sent["title"],
                                 "milestone_id": sent.get("milestone_id"), **link}
            case ["POST", ("pulls" | "milestones" | "labels")] | ["POST", "issues", _, "comments"] \
                    | ["POST", "pulls", _, "reviews"]:
                return 201, {}, {"id": 41, "number": 8, "state": "open", **sent}
        return refusal(404, "not found")

    def organization_reply(self, names):
        teams = self.server.teams
        match names:
            case ["members"]:
                return 200, {}, self.server.members
            case ["teams"]:
                return 200, {}, [{"id": team, "name": f"team {team}", "permission": permission}
                                 for team, (permission, _) in teams.items()]
            case ["teams", team, "members"]:
                return 200, {}, teams[int(team)][1]
        return refusal(404, "not found")

    @staticmethod
    def filtered(entries, query):
        # The oldest release compares any `state`, `all` included.
        return [entry for entry in entries if "state" not in query or entry["state"] == query["state"][0]]

    def paged(self, entries, query):
        page, size = int(query.get("page", ["1"])[0]), self.server.page_size
        return {"data": entries[(page - 1) * size:page * size], "pagination": {"has_next": page * size < len(entries)}}

    def changed(self, name, number, changes):
        entry = self.server.found(name, number)
        if entry is None:
            return refusal(404, "issue not found" if name == "issues" else "pull request not found")
        entry.update(changes)
        return 200, {}, entry

    def merge_reply(self, pull, sent):
        event = self.server.at_merge.get(pull["number"])
        if pull["state"] == "merging":
            return refusal(409, MERGING)
        if event == "head moves":
            pull["head_sha"] = "d" * 40
        if event == "cut before":
            return CUT
        if pull["is_draft"] or event == "conflict":
            return refusal(409, "the pull request cannot be merged")
        if sent.get("head_sha") != pull["head_sha"]:
            return refusal(409, "the head has moved", "head_moved")
        pull.update({"state": "merging"} if event == "stays merging" else
                    {"state": "merged", "merge_commit_sha": MERGE_SHA})
        return CUT if event == "cut after" else (200, {}, {"merge_commit_sha": MERGE_SHA})

    def cancel_reply(self, number):
        """As the real route: it cancels a running pipeline too."""
        pipeline = next((entry for entry in self.server.pipelines if str(entry["id"]) == number), None)
        if pipeline is None:
            return refusal(404, "pipeline not found")
        event = self.server.at_cancel.get(pipeline["id"])
        if event == "cut before":
            return CUT
        if event == "a person first":
            pipeline["status"] = "canceled"
        if pipeline["status"] in ("success", "failed", "canceled"):
            return refusal(409, "pipeline is not active")
        pipeline["status"] = "canceled"
        return CUT if event == "cut after" else (200, {}, {"id": pipeline["id"], "status": "canceled"})

    def log_message(self, *_):
        pass


class FakePlombir(socketserver.ThreadingTCPServer):
    """A Plombir instance: records its requests, holds what a write changes."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Answer)
        self.address = f"http://127.0.0.1:{self.server_address[1]}"
        self.external_url = ""
        self.page_size = 1  # of issues, pulls and pipelines, whatever `per_page` asks
        self.health = (200, {}, {"status": "ok", "version": "0.5.1"})
        self.repository = {"id": 1, "name": "p", "owner_id": 50, "default_branch": "trunk"}
        self.labels = [{"name": "bug"}, {"name": "ready-for-agent"}]
        self.issues, self.pulls, self.pipelines, self.milestones = [], [], [], []
        self.jobs = {}      # pipeline id → the status of each job, one job per stage; the list never shows them
        self.comments = {}  # issue number → its comments, oldest first
        self.eyes = []      # id of the comment of each 👀 sent
        self.collaborators, self.members = [], []
        self.teams = {}     # team id → (permission, its members)
        self.at_merge = {}  # pull request number → what happens when it is merged
        self.at_cancel = {}  # pipeline id → what happens when it is cancelled
        self.requests = []  # (method, path, Authorization, sent JSON)
        self.reply = None   # (status, headers, answer) in place of the usual one, /health apart
        self.replies = {}   # (method, path in the repository) → the reply of that route

    def found(self, name, number):
        return next((entry for entry in getattr(self, name) if str(entry["number"]) == number), None)

    def writes(self):
        """(method, path in the repository, sent JSON) of each request that is no read."""
        return [(method, path.removeprefix(REPOSITORY), sent)
                for method, path, _, sent in self.requests if method != "GET"]


class Plombir(HookCase):
    def setUp(self):
        super().setUp()
        self.instance = self.start_instance()
        self.declare(self.instance.address)

    def start_instance(self):
        instance = FakePlombir()
        threading.Thread(target=instance.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True).start()
        self.addCleanup(instance.server_close)
        self.addCleanup(instance.shutdown)
        return instance

    def declare(self, address, token=TOKEN):
        declaration = self.tmp / ".skillead" / "plombir.json"
        declaration.parent.mkdir(exist_ok=True)
        declaration.write_text(json.dumps({"address": address, "token": token}), encoding="utf-8")

    def repository(self, **remotes):
        """A new repository with these remotes: `origin="https://…"`."""
        folder = self.tmp / f"repository-{len(list(self.tmp.iterdir()))}"
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        for name, url in remotes.items():
            git(folder, "remote", "add", name, url)
        return folder

    def draft(self, text):
        path = self.tmp / "draft.md"
        path.write_text(text, encoding="utf-8")
        return str(path)

    def test_approved_draft_is_created_unchanged_and_reported(self):
        body = "\n> **Blocked by #12** — l'été\n\n```python\nprint(\"é\")\n```\n"
        draft = self.draft("# Créer l'export\n" + body)
        self.instance.external_url = "https://git.example.com"
        self.expect("pass", PLOMBIR, args=["create", "g/p", draft, "bug", "ready-for-agent"])
        self.assertEqual(self.out.strip(), "#7 https://git.example.com/api/v1/repos/g/p/issues/7")
        self.instance.external_url = ""
        self.expect("pass", PLOMBIR, args=["create", "g/p", draft])
        self.assertEqual(self.out.strip(), f"#7 on {self.instance.address}")
        issue = {"title": "Créer l'export", "body": body}
        self.assertEqual(self.instance.requests, [
            ("POST", "/api/v1/repos/g/p/issues", f"Bearer {TOKEN}", {**issue, "labels": ["bug", "ready-for-agent"]}),
            ("POST", "/api/v1/repos/g/p/issues", f"Bearer {TOKEN}", issue)])

    def test_issues_of_every_page_and_state_are_listed(self):
        link = "https://git.example.com/g/p/issues/3"
        self.instance.issues = [{"number": 3, "state": "open", "title": "Export CSV", "html_url": link},
                                {"number": 5, "state": "closed", "title": "Exporter en été"}]
        self.expect("pass", PLOMBIR, args=["issues", "g/p"])
        self.assertEqual(self.out.splitlines(), [f"#3 {link} open Export CSV",
                                                 f"#5 on {self.instance.address} closed Exporter en été"])

    def test_project_is_recognised_by_the_declared_host_only(self):
        address = self.instance.address
        for remotes in [{"origin": f"{address}/git/g/p.git"},
                        {"origin": "ssh://git@127.0.0.1:2222/g/p.git"},
                        {"origin": "git@127.0.0.1:g/p.git"},
                        {"origin": "https://github.com/o/r.git", "upstream": f"{address}/git/g/p.git"}]:
            self.expect("pass", PLOMBIR, args=["project"], cwd=self.repository(**remotes))
            self.assertEqual(self.out.splitlines(), ["g/p", "bug", "ready-for-agent"])

        self.declare("https://gitlab.example.com", token="")
        self.expect("error", PLOMBIR, args=["project"],
                    cwd=self.repository(origin="https://gitlab.example.com/git/g/p.git"))
        self.assertTrue(self.reason.startswith("Plombir: no access token"), self.reason)

        self.declare(address)
        self.instance.requests.clear()
        declaration = self.tmp / ".skillead" / "plombir.json"
        form = '{"address": "https://git.example.com", "token": "<access token>"}'
        for url, declared in [("https://github.com/o/r.git", True),
                              ("https://user:fake-password@git.example.org/g/p.git", True),
                              (f"{address}/git/g/p.git", False)]:
            if not declared:
                declaration.unlink()
            self.expect("error", PLOMBIR, args=["project"], cwd=self.repository(origin=url))
            self.assertIn(str(declaration), self.reason)
            self.assertIn(form, self.reason)
            self.assertFalse(self.reason.startswith("Plombir:"), self.reason)
            self.assertNotIn("fake-password", self.reason + self.out)
        self.assertEqual(self.instance.requests, [])

    def test_each_failure_says_its_cause_and_never_the_token(self):
        draft = self.draft("# Export\nbody\n")
        project = self.repository(origin=f"{self.instance.address}/git/g/p.git")
        echo = {"error": {"code": "refused", "message": f"bad token {TOKEN}"}}
        verbs = {"project": ["project"], "create": ["create", "g/p", draft]}

        def failure(verb, cause):
            self.expect("error", PLOMBIR, args=verbs[verb], cwd=project)
            self.assertTrue(self.reason.startswith("Plombir:"), self.reason)
            self.assertIn(cause, self.reason)
            self.assertNotIn("Traceback", self.reason)
            self.assertNotIn(TOKEN, self.reason + self.out)

        for verb in verbs:
            for token, reply, cause in [("", None, "no access token"),
                                        (TOKEN + "\nx", None, "no usable answer"),
                                        (TOKEN, (401, {}, echo), "refused the token"),
                                        (TOKEN, (400, {}, echo), "status 400"),
                                        (TOKEN, (500, {}, ""), "status 500"),
                                        (TOKEN, (200, {}, "<html></html>"), "no usable answer")]:
                self.declare(self.instance.address, token)
                self.instance.reply = reply
                failure(verb, cause)
                refused = verb == "create" and reply is not None and 400 <= reply[0] < 500
                self.assertEqual("Nothing was created" in self.reason, refused, self.reason)
        self.declare(self.instance.address)
        self.instance.reply = (200, {}, {"data": [{"name": "bug"}]})
        failure("project", "no usable answer")
        self.instance.reply = (201, {}, {"id": 3})
        failure("create", "no usable answer")
        self.assertIn("Look at the project's issues before retrying", self.reason)
        self.assertNotIn("Nothing was created", self.reason)

        self.instance.shutdown()
        self.instance.server_close()
        for verb in verbs:
            failure(verb, "no usable answer")
            self.assertNotIn("Nothing was created", self.reason)

        latin = self.tmp / "latin.md"
        latin.write_bytes("# Été\n".encode("latin-1"))
        for unreadable in [str(latin), str(self.tmp / "missing.md")]:
            verbs["create"] = ["create", "g/p", unreadable]
            failure("create", f"the draft {unreadable} cannot be read")
            self.assertIn("Nothing was created", self.reason)

    def test_token_reaches_the_declared_address_only(self):
        other = self.start_instance()
        draft = self.draft("# Export\nbody\n")
        project = self.repository(origin=f"{self.instance.address}/git/g/p.git")
        proxy = {"HTTP_PROXY": other.address, "HTTPS_PROXY": other.address, "NO_PROXY": ""}
        for args in [["project"], ["create", "g/p", draft]]:
            self.instance.reply = None
            self.expect("pass", PLOMBIR, args=args, cwd=project, env=proxy)
            self.instance.reply = (307, {"Location": other.address + "/"}, "")
            self.expect("error", PLOMBIR, args=args, cwd=project, env=proxy)
            self.assertIn("status 307", self.reason)
        self.assertEqual(len(self.instance.requests), 4)
        self.assertEqual(other.requests, [])

    def new_instance(self):
        """Another instance, empty, declared in place of the former one."""
        self.instance = self.start_instance()
        self.declare(self.instance.address)
        return self.instance

    def issue(self, number, body="", state="open", labels=None, milestone=None, author=(50, "owner"), **more):
        """A new issue; author = (account id, name)."""
        self.instance.issues.append({"id": 900 + number, "number": number, "title": f"Issue {number}", "body": body,
                                     "state": state, "labels": labels, "milestone_id": milestone,
                                     "author_id": author[0], "author": author[1], "original_author": None, **more})

    def comment(self, number, author, text, **more):
        """The id of a new comment on an issue; author = (account id, name)."""
        comment = 700 + sum(map(len, self.instance.comments.values()))
        self.instance.comments.setdefault(number, []).append(
            {"id": comment, "author_id": author[0], "author": author[1], "original_author": None, "body": text,
             "attachments": [], "reactions": [], **more})
        return comment

    def pull(self, number, **more):
        """A new open pull request; its head's sha is its number in 40 digits."""
        pull = {"id": 800 + number, "number": number, "title": f"PR {number}", "body": "", "state": "open",
                "is_draft": False, "head_branch": f"issues/{number}", "base_branch": "milestones/1.0",
                "head_sha": f"{number:040x}", "head_repo_id": None, "merge_commit_sha": None, **more}
        self.instance.pulls.append(pull)
        return pull

    def pipeline(self, sha, status, ref="refs/heads/issues/1", trigger="push", jobs=("success",)):
        """A new pipeline, first of the list as the newest one."""
        number = 300 + len(self.instance.pipelines)
        self.instance.jobs[number] = jobs
        self.instance.pipelines.insert(0, {
            "id": number, "commit_sha": sha, "status": status, "ref_name": ref, "trigger_type": trigger,
            "html_url": f"https://git.example.com/g/p/pipelines?pipeline={number}"})

    def printed(self):
        """The JSON the last command printed."""
        self.assertTrue(self.out.strip(), "nothing was printed")
        return json.loads(self.out)

    def test_a_milestone_queues_its_open_issues_only(self):
        instance = self.instance
        instance.page_size = 50
        instance.milestones = [{"id": 4, "title": "R&D: v1.1", "state": "open"},
                               {"id": 9, "title": "v2", "state": "open"},
                               {"id": 12, "title": "v0", "state": "closed"}]
        for number in range(1, 121):
            self.issue(number, milestone=4)
        self.issue(200, milestone=4, state="closed")
        self.issue(201, milestone=9)
        self.issue(202)
        for name in ("4", "R&D: v1.1"):
            with self.subTest(name=name):
                self.expect("pass", CHECK, args=["milestone", "plombir", "g/p", name])
                key, queue, branch = self.out.splitlines()
                self.assertEqual((key, branch), ("4 R&D: v1.1", "branch: milestones/R-D-v1.1"))
                self.assertTrue(queue.startswith("queue: "), queue)
                self.assertCountEqual(queue.split()[1:], [f"#{number}" for number in range(1, 121)])
        for name in ("v3", "v0", "12"):
            with self.subTest(name=name):
                self.expect("deny", CHECK, args=["milestone", "plombir", "g/p", name])
                self.assertEqual(self.reason.splitlines()[1:], ["4 R&D: v1.1", "9 v2"])
                self.assertEqual(self.out, "")
        for unread in ("milestones", "issues"):
            for reply, cause in ((refusal(502, "bad gateway"), "status 502"),
                                 ((200, {}, "<html></html>"), "no usable answer")):
                with self.subTest(unread=unread, cause=cause):
                    instance.replies = {("GET", unread): reply}
                    self.expect("error", CHECK, args=["milestone", "plombir", "g/p", "4"])
                    self.assertIn(cause, self.reason)
                    self.assertEqual(self.out, "")

    def test_an_issue_is_created_in_the_chosen_milestone(self):
        self.expect("pass", PLOMBIR, args=["api", "POST", "g/p", "milestones", "title=L'été"])
        self.assertEqual(self.instance.writes(), [("POST", "milestones", {"title": "L'été"})])
        milestone = self.printed()["id"]
        self.instance.requests.clear()
        draft = self.draft("# Créer l'export\nbody\n")
        create = ["create", "g/p", draft, "--milestone", str(milestone), "bug"]
        self.expect("pass", PLOMBIR, args=create)
        self.assertEqual(self.out.strip(), f"#7 on {self.instance.address}")
        issue = {"title": "Créer l'export", "body": "body\n", "labels": ["bug"], "milestone_id": milestone}
        self.assertEqual(self.instance.writes(), [("POST", "issues", issue)])
        for other in (None, milestone + 1):
            with self.subTest(answered=other):
                self.instance.replies = {("POST", "issues"): (201, {}, {
                    "number": 7, "state": "open", "title": "Créer l'export", "milestone_id": other})}
                self.expect("error", PLOMBIR, args=create)
                self.assertIn("#7", self.reason)
                self.assertNotIn("Nothing was created", self.reason)

    def test_api_reads_everything_and_writes_a_closed_list(self):
        text = "<!-- skillead:loop -->\n**L'été** : a=b, c:=d\n"
        file = self.tmp / "text.md"
        file.write_bytes(text.encode())
        self.issue(3)
        self.pull(1, is_draft=True)
        for method, path, fields, stdin, body in [
                ("POST", "issues/3/comments", ["body=@-"], text, {"body": text}),
                ("POST", "pulls", ["title=x:=1 = é", "head=issues/3", "base=milestones/1.0", "draft:=true",
                                   f"body=@{file}"], "",
                 {"title": "x:=1 = é", "head": "issues/3", "base": "milestones/1.0", "draft": True, "body": text}),
                ("POST", "pulls/1/reviews", ["action=comment", f"body=@{file}"], "", {"action": "comment", "body": text}),
                ("POST", "milestones", ["title=v2"], "", {"title": "v2"}),
                ("POST", "milestones", ['title:="@home v1"'], "", {"title": "@home v1"}),
                ("POST", "labels", ["name=blocked-waiting", "color=#d93f0b"], "",
                 {"name": "blocked-waiting", "color": "#d93f0b"}),
                ("PATCH", "issues/3", ['labels:=["bug", "blocked-waiting"]'], "", {"labels": ["bug", "blocked-waiting"]}),
                ("PATCH", "pulls/1", ["draft:=false"], "", {"draft": False})]:
            with self.subTest(method=method, path=path):
                self.instance.requests.clear()
                self.expect("pass", PLOMBIR, args=["api", method, "g/p", path, *fields], stdin=stdin)
                self.assertEqual(self.instance.writes(), [(method, path, body)])
                self.assertIsInstance(self.printed(), dict)

        self.issue(4)
        self.issue(5, state="closed")
        for path, numbers in (("issues", [3, 4, 5]), ("issues?per_page=100", [3, 4, 5]), ("issues?state=open", [3, 4])):
            with self.subTest(path=path):
                self.expect("pass", PLOMBIR, args=["api", "GET", "g/p", path])
                self.assertEqual([issue["number"] for issue in self.printed()], numbers)
        with self.subTest("a named page is read alone"):
            for status in ("success", "failed"):
                self.pipeline("a" * 40, status)
            self.instance.requests.clear()
            self.expect("pass", PLOMBIR, args=["api", "GET", "g/p", "pipelines?per_page=100&page=1"])
            page = self.printed()
            self.assertEqual([p["status"] for p in (page if isinstance(page, list) else page["data"])], ["failed"])
            self.assertEqual(len(self.instance.requests), 1)
        with self.subTest("a list without pages is read once"):
            self.instance.requests.clear()
            self.expect("pass", PLOMBIR, args=["api", "GET", "g/p", "labels"])
            self.assertEqual(self.printed(), self.instance.labels)
            self.assertEqual(len(self.instance.requests), 1)

        self.instance.requests.clear()
        for method, path, command in [
                ("POST", "issues", "create"), ("POST", "issues?x", "create"), ("POST", "issues/", "create"),
                ("POST", "%69ssues", "create"), ("POST", "pulls/1/merge", "merge"),
                ("POST", "../other/issues", "create"), ("PATCH", "../other/issues/3", "create|merge"),
                ("POST", "pulls?x", "create|merge"), ("DELETE", "issues/3", "create|merge"),
                ("POST", "pipelines/300/cancel", "skillead plombir cancel")]:
            with self.subTest(method=method, path=path):
                self.expect("error", PLOMBIR, args=["api", method, "g/p", path, "title=x"])
                self.assertRegex(self.reason, rf"\b({command})\b")
                self.assertEqual(self.instance.requests, [])

        create = "skillead plombir create g/p draft.md --milestone 4 bug"
        for agent, want in (("skillead:loop-builder", "deny"), ("skillead:issue-publisher", "pass")):
            self.expect(want, ISSUE_GUARD, self.command(create, agent=agent), args=["g/p"])

    def test_a_merge_needs_a_passed_pipeline_and_the_reviewed_head(self):
        push = "refs/heads/issues/1"
        waits, other = "waiting for a person's approval", "refs/pull/1/head"
        none = "no pipeline yet.*turn CI on"  # just after a push, it is still to come
        cases = [  # name, (status, ref, trigger) of its pipelines from the oldest, event, verdict, words of the reason
            ("passed", [("success", push, "push")], None, "pass", ""),
            *((status, [(status, push, "push")], None, "deny", "retry") for status in ("failed", "failure", "error", "canceled")),
            *((status, [(status, push, "push")], None, "error", "not passed yet") for status in ("running", "suspended")),
            *((status, [(status, push, "push")], None, "error", waits) for status in ("manual", "waiting_approval")),
            ("none", [], None, "error", none),
            ("red on one ref", [("failed", push, "push"), ("success", other, "pull_request")], None, "deny", ""),
            ("red replaced", [("failed", push, "push"), ("success", push, "push")], None, "pass", ""),
            ("red under a run by hand", [("failed", push, "push"), ("success", push, "workflow_dispatch")],
             None, "deny", ""),
            ("an agent's run alone", [("success", push, "agent_run")], None, "error", none),
            ("draft", [("success", push, "push")], "draft", "deny", ""),
            ("head already moved", [("success", push, "push")], "moved", "deny", ""),
            ("head moves", [("success", push, "push")], "head moves", "deny", ""),
            ("conflict", [("success", push, "push")], "conflict", "deny", "")]
        instance = self.instance
        for name, pipelines, event, want, words in cases:
            with self.subTest(name):
                instance.pulls, instance.pipelines = [], []
                instance.requests.clear()
                pull = self.pull(1, is_draft=event == "draft")
                reviewed = pull["head_sha"]
                for status, ref, trigger in pipelines:
                    self.pipeline(reviewed, status, ref, trigger)
                self.pipeline("a" * 40, "failed")  # another commit's, newer
                self.pipeline("b" * 40, "success")
                if event == "moved":
                    pull["head_sha"] = "b" * 40
                instance.at_merge = {1: event}
                self.expect(want, PLOMBIR, args=["merge", "g/p", "1", reviewed])
                sent = want == "pass" or event in ("head moves", "conflict")
                merge = ("POST", "pulls/1/merge", {"strategy": "merge", "head_sha": reviewed})
                self.assertEqual(instance.writes(), [merge] if sent else [])
                self.assertEqual(pull["state"], "merged" if want == "pass" else "open")
                self.assertEqual(self.out.strip(), f"merged {MERGE_SHA}" if want == "pass" else "")
                if want != "pass":
                    self.assertTrue(self.reason)
                    self.assertTrue(re.search(words, self.reason), self.reason)
                if want == "error" and words != none:
                    self.assertIn(name, self.reason)
                    self.assertIn("https://git.example.com/g/p/pipelines?pipeline=300", self.reason)

    def test_a_merge_needs_a_job_that_ran(self):
        push, pull_request = ("refs/heads/issues/1", "push"), ("refs/pull/1/head", "pull_request")
        ran, skipped, no_job = ("success",), ("skipped", "skipped"), r"no CI job ran(?s:.)*\bconditions\b(?s:.)*\bmerge again\b"
        cases = [  # name, (status, event, jobs) of its pipelines from the oldest, verdict, words of the reason, linked pipeline
            ("skipped alone", [("success", push, skipped)], "deny", no_job, 300),
            ("skipped beside an agent's run",
             [("success", push, skipped), ("success", (push[0], "agent_run"), ran)], "deny", no_job, 300),
            ("skipped after one that ran", [("success", push, ran), ("success", push, skipped)], "deny", no_job, 301),
            ("without any job", [("success", push, ())], "deny", no_job, 300),
            ("skipped beside another event that ran",
             [("success", pull_request, ran), ("success", push, skipped)], "pass", "", None),
            ("some jobs skipped", [("success", push, ("skipped", "success"))], "pass", "", None),
            *((f"skipped beside {status}", [(status, pull_request, ran), ("success", push, skipped)], want, words, 300)
              for status, want, words in (("failed", "deny", r"\bred\b"),
                                          ("waiting_approval", "error", "waiting for a person's approval"),
                                          ("running", "error", "not passed yet")))]
        instance = self.instance
        for name, pipelines, want, words, linked in cases:
            with self.subTest(name):
                instance.pulls, instance.pipelines = [], []
                instance.requests.clear()
                reviewed = self.pull(1)["head_sha"]
                for status, (ref, trigger), jobs in pipelines:
                    self.pipeline(reviewed, status, ref, trigger, jobs)
                self.expect(want, PLOMBIR, args=["merge", "g/p", "1", reviewed])
                if want == "pass":
                    self.assertEqual(self.out.strip(), f"merged {MERGE_SHA}")
                    self.assertEqual(len(instance.writes()), 1)
                    continue
                self.assertEqual(instance.writes(), [])
                self.assertRegex(self.reason, words)
                self.assertIn(f"https://git.example.com/g/p/pipelines?pipeline={linked}", self.reason)
                self.assertNotIn(TOKEN, self.reason + self.out)
                if words == no_job:
                    self.assertIn(reviewed, self.reason)
                    self.assertNotIn("later", self.reason)  # waiting changes nothing
                else:
                    self.assertNotIn("no CI job ran", self.reason)

    def test_a_merge_stops_when_the_jobs_cannot_be_read(self):
        outage = 500, {}, ""
        instance = self.instance
        for name, reply, newer, words in (("refused", (403, {}, ECHO), False, "refused the token"),
                                          ("outage", outage, False, "status 500"),
                                          ("no stages", (200, {}, {"pipeline": {}}), False, "no usable answer"),
                                          ("beside a newer one that ran", outage, True, "status 500")):
            with self.subTest(name):
                instance.pulls, instance.pipelines = [], []
                instance.requests.clear()
                reviewed = self.pull(1)["head_sha"]
                self.pipeline(reviewed, "success")
                if newer:
                    self.pipeline(reviewed, "success", "refs/pull/1/head", "pull_request")
                instance.replies = {("GET", "pipelines/300"): reply}
                self.expect("error", PLOMBIR, args=["merge", "g/p", "1", reviewed])
                self.assertEqual(instance.writes(), [])
                for word in ("jobs", "cannot be read", "https://git.example.com/g/p/pipelines?pipeline=300", words):
                    self.assertIn(word, self.reason)
                self.assertNotIn("Traceback", self.reason)
                self.assertNotIn(TOKEN, self.reason + self.out)

    def test_a_merge_is_reported_only_once_the_instance_confirms_it(self):
        for number, (event, want) in enumerate((("cut after", "pass"), ("cut before", "error"),
                                                ("stays merging", "error"), ("already merging", "error")), 1):
            with self.subTest(event):
                pull = self.pull(number, state="merging" if event == "already merging" else "open")
                self.pipeline(pull["head_sha"], "success")
                self.instance.at_merge = {number: event}
                self.expect(want, PLOMBIR, args=["merge", "g/p", str(number), pull["head_sha"]])
                self.assertEqual(self.out.strip(), f"merged {MERGE_SHA}" if want == "pass" else "")
                self.assertEqual(bool(self.reason), want == "error")
                self.assertEqual(MERGING in self.reason, event == "already merging", self.reason)
                self.assertEqual(len(self.instance.writes()), 1)
                self.instance.requests.clear()
        with self.subTest("a second call on a merged pull request"):
            self.expect("pass", PLOMBIR, args=["merge", "g/p", "1", f"{1:040x}"])
            self.assertEqual(self.out.strip(), f"merged {MERGE_SHA}")
            self.assertEqual(self.instance.writes(), [])

    def forge(self):
        """The forge's repository, and its commits by name.

        `lot`, `merged` and `twin` have the same files; `both` and `again` too.
        """
        origin, commits = self.repository(), {}

        def read(*arguments):
            result = L.git("-c", "user.name=t", "-c", "user.email=t@t", *arguments, cwd=origin)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip()

        for name, branch, files, *parents in (
                ("base", "trunk", "base"),
                ("lot", "issues/1", "one", "base"),
                ("twin", "milestones/2.0", "one", "base"),
                ("merged", "milestones/1.0", "one", "base", "lot"),
                ("next lot", "issues/2", "three", "base"),
                ("both", "milestones/1.0", "one and three", "merged", "next lot"),
                ("again", "issues/3", "one and three", "base")):
            (origin / "app.txt").write_text(files, encoding="utf-8")
            read("add", "app.txt")
            given = [part for parent in parents for part in ("-p", commits[parent])]
            commits[name] = read("commit-tree", read("write-tree"), *given, "-m", name)
            read("update-ref", f"refs/heads/{branch}", commits[name])
        return origin, commits

    def loop_clone(self, origin):
        """A new clone where the loop pushed its branches; it lacks what was merged on the forge since."""
        clone = self.repository(origin=str(origin))
        git(clone, "fetch", "-q", "origin", *(f"refs/heads/trunk:refs/skillead/{branch}" for branch in (
            "issues/1", "issues/2", "milestones/1.0", "milestones/1.0-delivery")))
        return clone

    def start_pipelines(self, commits, *rows):
        """A row: commit, status, branch or full ref[, trigger[, jobs]]; the oldest first, from 300."""
        for commit, status, branch, *more in rows:
            ref = branch if branch.startswith("refs/") else f"refs/heads/{branch}"
            self.pipeline(commits.get(commit, commit), status, ref, *more)

    def without_pipelines(self):
        instance = self.new_instance()
        instance.page_size = 50
        return instance

    def cancel(self, want, number, clone):
        self.expect(want, PLOMBIR, args=["cancel", "g/p", str(number)], cwd=clone)
        self.assertEqual(self.out.strip(), f"canceled {number}" if want == "pass" else "")
        if want != "pass":
            self.assertNotIn("Traceback", self.reason)
            self.assertRegex(self.reason, rf"pipeline[ =]#?{number}\b")

    def test_only_a_waiting_duplicate_of_the_milestone_is_cancelled(self):
        milestone, delivery, pull_request = "milestones/1.0", "milestones/1.0-delivery", "refs/pull/1/head"
        green, waiting = ("lot", "success", "issues/1"), ("merged", "pending", milestone)
        new_files = [("next lot", "success", "issues/2"), ("both", "pending", milestone), ("both", "pending", delivery)]
        skipped = ("skipped", "skipped")
        running, by_hand, retry = r"\brunning\b", r"\bby hand\b", r"\bretry\b"
        alone = r"(?i)\bno (other )?pipeline\b|\bcover"
        cases = [  # name, its pipelines, (pipeline to cancel, verdict, words of the reason)…; the others stay
            *((f"covered by the lot's {name}",
               [cover, waiting, ("merged", "pending", delivery), ("next lot", "pending", "issues/2")],
               (301, "pass", ""), (302, "pass", ""))
              for name, cover in (("push", green),
                                  ("pull request", ("lot", "success", pull_request, "pull_request")))),
            ("covered by a running one", [("lot", "running", "issues/1"), waiting], (301, "pass", "")),
            ("covered by a running one beside a green one without a job that ran",
             [("lot", "success", pull_request, "pull_request", skipped), ("lot", "running", "issues/1"), waiting],
             (302, "pass", "")),
            ("new files, the older one first", new_files,
             (301, "deny", alone), (302, "pass", ""), (301, "deny", alone), (302, "deny", r"\bcanceled\b")),
            ("new files, the newer one first", new_files,
             (302, "pass", ""), (301, "deny", alone), (302, "deny", r"\bcanceled\b"), (301, "deny", alone)),
            ("running", [green, ("merged", "running", milestone)], (301, "deny", running)),
            ("a lot's branch", [("lot", "success", pull_request, "pull_request"), ("lot", "pending", "issues/1")],
             (301, "deny", r"\blot's branch\b")),
            ("the default branch", [green, ("twin", "pending", "trunk")], (301, "deny", r"\bdefault branch\b")),
            ("a person's branch", [green, ("twin", "pending", "milestones/2.0")], (301, "deny", r"\bnot own\b")),
            ("started by hand", [green, (*waiting, "workflow_dispatch")], (301, "deny", by_hand)),
            ("a retry of a green one", [green, ("merged", "success", milestone), waiting], (302, "deny", retry)),
            ("a retry after a red", [green, ("merged", "success", milestone), ("merged", "failed", milestone), waiting],
             (303, "deny", retry)),
            ("a retry of the one the loop cancelled", [green, waiting, waiting],
             (301, "pass", ""), (302, "deny", retry)),
            *((f"covered only by {name}", [*covers, waiting], (300 + len(covers), "deny", alone)) for name, covers in (
                ("other files", [("next lot", "success", "issues/2")]),
                ("a red one", [("lot", "failed", "issues/1")]),
                ("one that waits for a person", [("lot", "manual", "issues/1")]),
                ("one started by hand", [(*green, "workflow_dispatch")]),
                ("an agent's run", [(*green, "agent_run")]),
                ("a green one retried red", [green, ("lot", "failed", "issues/1")]),
                ("a green one without a job that ran", [(*green, "push", skipped)]),
                ("a commit the clone lacks", [("a" * 40, "success", "issues/1")]))),
            ("two commits the clone lacks", [("a" * 40, "success", "issues/1"), ("b" * 40, "pending", milestone)],
             (301, "error", "")),
            ("another project's", [green, waiting], (999, "error", ""))]
        origin, commits = self.forge()
        reasons = {}
        for name, pipelines, *calls in cases:
            with self.subTest(name):
                instance, clone = self.without_pipelines(), self.loop_clone(origin)
                self.start_pipelines(commits, *pipelines)
                left = {pipeline["id"]: pipeline["status"] for pipeline in instance.pipelines}
                sent = []
                for number, want, words in calls:
                    self.cancel(want, number, clone)
                    if want == "pass":
                        left[number] = "canceled"
                        sent.append(("POST", f"pipelines/{number}/cancel"))
                    if want == "deny":
                        self.assertRegex(self.reason, words)
                        reasons[words] = re.sub(r"[0-9a-f]{40}|\d+", "", self.reason)
                    self.assertEqual({pipeline["id"]: pipeline["status"] for pipeline in instance.pipelines}, left)
                    self.assertEqual([write[:2] for write in instance.writes()], sent)
        with self.subTest("each refusal says its own case"):
            self.assertEqual(len(set(reasons.values())), len(reasons), reasons)

    def test_a_cancellation_that_fails_names_the_pipeline_left(self):
        route, jobs = ("POST", "pipelines/301/cancel"), ("GET", "pipelines/300")
        origin, commits = self.forge()
        merged = commits["merged"]
        for name, replies, event, sent in (("refused", {route: (403, {}, ECHO)}, None, 1),
                                           ("outage", {route: (500, {}, ECHO)}, None, 1),
                                           ("a person cancelled it first", {}, "a person first", 1),
                                           ("cut before", {}, "cut before", 1),
                                           ("cut after", {}, "cut after", 1),
                                           ("no fetch", {}, None, 0),
                                           ("jobs unreadable", {jobs: (500, {}, ECHO)}, None, 0)):
            with self.subTest(name):
                instance, clone = self.without_pipelines(), self.loop_clone(origin)
                self.start_pipelines(commits, ("lot", "success", "issues/1"), ("merged", "pending", "milestones/1.0"))
                if name == "no fetch":
                    git(clone, "remote", "set-url", "origin", str(self.tmp / "missing"))
                instance.replies, instance.at_cancel = replies, {301: event}
                self.cancel("pass" if event == "cut after" else "error", 301, clone)
                self.assertEqual([write[:2] for write in instance.writes()], [route] * sent)
                self.assertNotIn(TOKEN, self.reason + self.out)
                passed = {"args": ["passed", "g/p", merged], "cwd": clone}
                instance.replies = {}
                if event == "cut after":
                    self.expect("pass", PLOMBIR, **passed)
                    self.assertEqual(self.out.strip(), f"passed {merged}")
                    continue
                if event != "a person first":  # that one has left the queue
                    self.assertRegex(self.reason, r"\bqueue\b")
                    self.expect("error", PLOMBIR, **passed)
                    self.assertIn("not passed yet", self.reason)
                    instance.pipelines[0]["status"] = "canceled"  # by a person, later
                self.expect("deny", PLOMBIR, **passed)
                self.assertRegex(self.reason, r"\bred\b")

    def test_a_duplicate_the_loop_cancelled_does_not_block_its_commit(self):
        milestone, delivery, pull_request = "milestones/1.0", "milestones/1.0-delivery", "refs/pull/1/head"
        green, running = ("lot", "success", "issues/1"), ("lot", "running", "issues/1")
        waiting = ("merged", "pending", milestone)
        skipped = ("lot", "success", pull_request, "pull_request", ("skipped", "skipped"))
        two_waiting = [("both", "pending", milestone), ("both", "pending", delivery)]
        red, unfinished = r"\bred\b(?s:.)*pipeline=300\b", r"\bnot passed yet\b(?s:.)*pipeline=300\b"
        cases = [  # name, its pipelines, steps, verdict, words of the reason
            # A step: a pipeline the loop cancels, {pipeline: its new status, None once deleted}, or a new pipeline.
            ("kept one green", [green, waiting, ("merged", "pending", delivery)], [301, 302], "pass", ""),
            ("kept one green, an older one running", [("twin", "running", "milestones/2.0"), green, waiting], [302],
             "pass", ""),
            ("kept one red", [running, waiting], [301, {300: "failed"}], "deny", red),
            ("kept one red, then retried green", [running, waiting], [301, {300: "failed"}, green], "pass", ""),
            ("kept one green, then retried red", [green, waiting], [301, ("lot", "failed", "issues/1")],
             "deny", r"\bred\b(?s:.)*pipeline=302\b"),
            ("kept one cancelled by a person", [running, waiting], [301, {300: "canceled"}], "deny", red),
            ("kept one running", [running, waiting], [301], "error", unfinished),
            ("kept one deleted", [green, waiting], [301, {300: None}], "deny", r"\bred\b"),
            ("lot's pull request skipped after its push", [green, skipped, waiting], [302], "pass", ""),
            ("lot's pull request skipped before its push", [skipped, green, waiting], [302], "pass", ""),
            ("kept one cancelled for a green one", two_waiting, [301, ("again", "success", "issues/3"), 300],
             "pass", ""),
            ("kept one cancelled for a red one", two_waiting,
             [301, ("again", "running", "issues/3"), 300, {302: "failed"}],
             "deny", r"\bred\b(?s:.)*pipeline=302\b"),
            ("cancelled by a person beside a green one", [green, ("merged", "canceled", milestone)], [],
             "deny", r"\bred\b(?s:.)*pipeline=301\b")]
        origin, commits = self.forge()
        for name, pipelines, steps, want, words in cases:
            with self.subTest(name):
                instance, clone = self.without_pipelines(), self.loop_clone(origin)
                self.start_pipelines(commits, *pipelines)
                for step in steps:
                    if isinstance(step, int):
                        self.cancel("pass", step, clone)
                    elif isinstance(step, tuple):
                        self.start_pipelines(commits, step)
                    else:
                        (number, status), = step.items()
                        pipeline = next(entry for entry in instance.pipelines if entry["id"] == number)
                        pipeline["status"] = status
                        instance.pipelines = [entry for entry in instance.pipelines if entry["status"]]
                sha = commits["both" if pipelines is two_waiting else "merged"]
                self.pull(1, head_sha=sha)
                for command, done in ((["passed", "g/p", sha], f"passed {sha}"),
                                      (["merge", "g/p", "1", sha], f"merged {MERGE_SHA}")):
                    self.expect(want, PLOMBIR, args=command, cwd=clone)
                    self.assertEqual(self.out.strip(), done if want == "pass" else "")
                    if want != "pass":
                        self.assertIn(f"commit {sha} has not passed", self.reason)
                        self.assertRegex(self.reason, words)

    def main_pull(self, number, text, **more):
        """A merged main PR whose text names its own head as checked."""
        sha = f"{number:040x}"
        return self.pull(number, **{
            "state": "merged", "head_branch": "milestones/1.0-checked", "base_branch": "main",
            "body": f"Vérifié.\n\n{text}\n\n<!-- skillead:checked {sha} -->\n", **more})

    def test_an_old_or_unreadable_instance_starts_nothing(self):
        for name, health, want in [("0.5.0", (200, {}, {"version": "0.5.0"}), "error"),
                                   ("0.5.1", (200, {}, {"version": "0.5.1"}), "pass"),
                                   ("0.10.0", (200, {}, {"version": "0.10.0"}), "pass"),
                                   ("0.5.1 unhealthy", (503, {}, {"version": "0.5.1"}), "pass"),
                                   ("missing", (200, {}, {"status": "ok"}), "error"),
                                   ("dev", (200, {}, {"version": "dev"}), "error"),
                                   ("no answer", CUT, "error")]:
            with self.subTest(name):
                instance = self.new_instance()
                instance.health = health
                self.issue(1)
                self.main_pull(20, "Closes #1")
                self.expect(want, PLOMBIR, args=["start", "g/p", "main"])
                self.assertEqual(instance.issues[0]["state"], "closed" if want == "pass" else "open")
                if want == "error":
                    self.assertEqual(instance.writes(), [])
                    self.assertIn("0.5.1", self.reason)
                    self.assertIn("0.5.0" if name == "0.5.0" else "cannot be read", self.reason)

    def test_a_start_closes_what_a_merged_main_pr_delivered(self):
        instance, closed_mark = self.instance, "<!-- skillead:closed -->"
        for number in (1, 2, 3, 4, 5, 6, 7, 8, 10):
            self.issue(number)
        checked = self.main_pull(20, "Closes #1\ncloses #2\nCLOSES #7\nCloses #404\n\nLeft out: refs #3")
        self.main_pull(21, "Closes #4", head_sha="c" * 40)
        self.main_pull(22, "Closes #5", head_repo_id=77)
        self.main_pull(23, "Closes #6", base_branch="develop")
        self.main_pull(25, "Closes #8", head_branch="milestones/1.1-delivery")
        before = {pull["number"]: pull["body"] for pull in instance.pulls}

        def start(want, *closed):
            """Runs `start`; the lines it prints on the issues, `closed` being all those it closed."""
            instance.requests.clear()
            self.expect(want, PLOMBIR, args=["start", "g/p", "main"])
            lines = self.out.splitlines()
            self.assertCountEqual([line for line in lines if line.startswith("closed")], [f"closed #{n}" for n in closed])
            for number in (3, 4, 5, 6):
                self.assertEqual(instance.found("issues", str(number))["state"], "open", number)
            for number in (21, 22, 23):
                self.assertEqual(instance.found("pulls", str(number))["body"], before[number])
            return [line for line in lines if line.startswith("left to close")]

        instance.replies = {("PATCH", "issues/2"): refusal(403, "this token may not close it"),
                            ("PATCH", "issues/7"): (200, {}, {"number": 7, "state": "open"})}  # not confirmed
        left = start("pass", 1, 8)
        self.assertEqual(sorted(line[:18] for line in left), ["left to close: #2 ", "left to close: #7 "])
        for line in left:
            self.assertRegex(line, r"^left to close: #\d+ — \S")
        self.assertIn("this token may not close it", "".join(left))
        self.assertEqual(checked["body"], before[20])

        instance.replies = {}
        self.assertEqual(start("pass", 2, 7), [])
        self.assertTrue(checked["body"].startswith(before[20]), checked["body"])
        self.assertEqual(checked["body"][len(before[20]):].strip(), closed_mark)

        marked = checked["body"]
        instance.found("issues", "1")["state"] = "open"  # the user reopens it
        self.assertEqual(start("pass"), [])
        self.assertEqual(instance.writes(), [])
        self.assertEqual((instance.found("issues", "1")["state"], checked["body"]), ("open", marked))

        refused = self.main_pull(24, "Closes #10")
        text = refused["body"]
        instance.replies = {("PATCH", "pulls/24"): refusal(403, "this token may not edit it")}
        self.assertEqual(start("error", 10), [])
        self.assertIn("this token may not edit it", self.reason)
        self.assertEqual((instance.found("issues", "10")["state"], refused["body"]), ("closed", text))

    def test_a_question_waits_for_a_person_who_can_write(self):
        people = {name: (number, name) for number, name in enumerate(
            ("owner", "ann", "reader", "helper", "outsider", "chief", "admin", "member", "agent"), 50)}

        def row(name, **more):
            # A row's own id is another account's: the reader's.
            return {"id": people["reader"][0], "user_id": people[name][0], "username": name, **more}

        def personal(instance):
            instance.collaborators = [row("ann", permission="write", is_bot=False),
                                      row("reader", permission="read", is_bot=False),
                                      row("helper", permission="write", is_bot=True)]
            return ["owner", "ann"], [("reader", {}), ("outsider", {}), ("helper", {}),
                                      ("ann", {"original_author": "octocat"})]

        def organization(instance):
            instance.external_url = "https://git.example.com"
            instance.repository.update(org_id=9, owner_id=people["outsider"][0])  # who created it
            instance.members = [row("chief", role="owner"), row("admin", role="admin"), row("member", role="member")]
            instance.teams = {5: ("write", [row("ann", role="member"), row("agent", role="member")]),
                              6: ("read", [row("reader", role="maintainer")])}
            return ["chief", "admin", "ann"], [("reader", {}), ("member", {}), ("outsider", {}),
                                               ("agent", {"author_bot_owner": "ann"}),
                                               ("ann", {"original_author": "octocat"})]

        for kind in (personal, organization):
            instance = self.new_instance()
            writers, strangers = kind(instance)

            def post(number, name, text, **more):
                """(id, how the user finds it) of a new comment."""
                comment = 700 + sum(map(len, instance.comments.values()))
                link = {"html_url": f"https://git.example.com/g/p/issues/{number}#comment-{comment}"}
                self.comment(number, people[name], text, **(link if instance.external_url else {}), **more)
                return comment, link["html_url"] if instance.external_url else \
                    f"comment {comment} of #{number} on {instance.address}"

            def verdict(number, want, reason=""):
                self.expect(want, CHECK, args=["issue", "plombir", "g/p", str(number)])
                self.assertEqual(self.reason, reason)

            self.issue(90)
            for number, person in enumerate(writers, 1):
                with self.subTest(kind.__name__, person=person):
                    self.issue(number, labels='["bug", "blocked-waiting"]')
                    self.issue(number + 50, f"Blocked by #{number}")
                    _, question = post(number, writers[0], "<!-- skillead:question -->\nWhich color?")
                    for name, more in strangers:
                        post(number, name, "Red.", **more)
                    behind = f"blocked by #{number}, a waiting issue — {question}"
                    verdict(number, "deny", f"waiting issue, no answer yet — {question}")
                    verdict(number + 50, "deny", behind)
                    verdict(90, "pass")
                    self.expect("pass", CHECK, args=["answers", "plombir", "g/p", str(number)])
                    self.assertNotIn("Red.", self.out)
                    self.assertEqual(instance.eyes, [])

                    answer, link = post(number, person, "Blue.")
                    verdict(number, "pass")
                    verdict(number + 50, "deny", behind)
                    self.assertEqual(instance.eyes, [])
                    for _ in range(2):  # the second 👀 is already there
                        self.expect("pass", CHECK, args=["answers", "plombir", "g/p", str(number)])
                        self.assertEqual([line for line in self.out.splitlines() if line.strip()], [
                            "## Comments", f"### Question of the loop — {question}", "Which color?",
                            f"### Answer of {person} — {link}", "Blue."])
                    self.assertEqual(set(instance.eyes), {answer})
                instance.eyes.clear()

    def test_only_a_draft_published_by_a_writer_counts_as_created(self):
        def member(account, name, permission):
            # A row's own id is another account's: the owner's.
            return {"id": 50, "user_id": account, "username": name, "permission": permission, "is_bot": False}

        ann, reader = (51, "ann"), (52, "reader")
        self.instance.collaborators = [member(*ann, "write"), member(*reader, "read")]
        line = "<!-- skillead:draft 7/{} -->\n**Category:** bug".format
        link = "https://git.example.com/g/p/issues/3"
        created = {"args": ["created", "plombir", "g/p", "7"]}
        self.issue(2, None)
        self.issue(3, line("export-csv"), state="closed", html_url=link)
        self.issue(4, line("import-csv"), author=ann)  # each issue is on its own page
        self.issue(5, line("export-csv"), author=reader)
        # An import names a local account as the author, and the stranger who wrote it beside.
        self.issue(6, line("import-csv"), original_author="octocat")
        self.issue(7, line("export-csv"), author_bot_owner="ann")
        self.expect("pass", CHECK, **created)
        self.assertEqual(sorted(self.out.splitlines()), [f"export-csv #3 {link}",
                                                         f"import-csv #4 on {self.instance.address}"])

        del self.instance.issues[2]["author_id"]
        self.expect("error", CHECK, **created)
        self.assertEqual(self.out, "")
        self.assertNotIn("Traceback", self.reason)
        self.assertRegex(self.reason, r"(?i)plombir")

    def test_blocked_labels_hold_an_issue(self):
        self.issue(1)
        self.issue(2, labels='["bug", "Blocked-external"]')
        self.issue(3, "Blocked by #1")
        self.issue(4, "Blocked by #8")
        self.issue(8, state="closed")
        self.issue(5, "Blocked by #98")  # no such issue
        self.issue(6, "Blocked by #97")
        self.instance.replies = {("GET", "issues/97"): refusal(404, "repository not found")}
        for number, labels in ((10, "bug, blocked-external"), (11, '"blocked-external"'), (12, ["blocked-external"])):
            self.issue(number, labels=labels)
        hold = 'on hold by label "Blocked-external" — remove the label, then start the loop again'
        for number, integrated, selected, startable, reason in [
                (1, "", "pass", "pass", ""), (2, "", "deny", "deny", hold), (4, "", "pass", "pass", ""),
                (3, "", "pass", "deny", "blocked by #1"), (3, "#1", "pass", "pass", ""),
                (5, "", "pass", "error", None), (6, "", "error", "error", None),
                (10, "", "error", "error", None), (11, "", "error", "error", None), (12, "", "error", "error", None)]:
            for mode, want in (([], selected), (["--blockers"], startable)):
                with self.subTest(issue=number, integrated=integrated, mode=mode):
                    self.expect(want, CHECK, args=["issue", "plombir", "g/p", str(number), *mode],
                                env={"LOOP_INTEGRATED": integrated})
                    if reason is None:
                        self.assertNotIn("unknown forge", self.reason)
                    elif want == "deny":
                        self.assertEqual(self.reason, reason)

    def test_each_new_command_says_its_failure_and_never_the_token(self):
        draft = self.draft("# Export\nbody\n")
        self.issue(3)
        merge = ["merge", "g/p", "1", self.pull(1)["head_sha"]]
        self.pipeline(merge[-1], "success")
        commands = {"read": (PLOMBIR, ["api", "GET", "g/p", "pulls"]),
                    "comment": (PLOMBIR, ["api", "POST", "g/p", "issues/3/comments", "body=x"]),
                    "start": (PLOMBIR, ["start", "g/p", "main"]),
                    "merge": (PLOMBIR, merge),
                    "create": (PLOMBIR, ["create", "g/p", draft, "--milestone", "4", "bug"]),
                    "issue": (CHECK, ["issue", "plombir", "g/p", "3"]),
                    "answers": (CHECK, ["answers", "plombir", "g/p", "3"]),
                    "milestone": (CHECK, ["milestone", "plombir", "g/p", "v1"])}

        def failure(name, *words):
            script, arguments = commands[name]
            self.expect("error", script, args=arguments)
            for word in words:
                self.assertIn(word, self.reason)
            self.assertNotIn("Traceback", self.reason)
            self.assertNotIn(TOKEN, self.reason + self.out)
            self.assertNotRegex(self.out, r"\b(merged|closed)\b")

        for name in commands:
            for reply, cause in [((401, {}, ECHO), "refused the token"), ((403, {}, ECHO), "refused the token"),
                                 ((500, {}, ""), "status 500"), ((200, {}, "<html></html>"), "no usable answer")]:
                with self.subTest(name, cause=cause, status=reply[0]):
                    self.instance.reply = reply
                    failure(name, cause)
                    if name == "comment":
                        self.assertIn("Nothing was changed" if reply[0] in (401, 403) else "It may have been done",
                                      self.reason)
        self.instance.reply = None

        for name, method, path in (("comment", "POST", "issues/3/comments"), ("merge", "POST", "pulls/1/merge"),
                                   ("read", "GET", "pulls")):
            with self.subTest("what was refused", name=name):
                self.instance.replies = {(method, path): (403, {}, ECHO)}
                failure(name, "refused the token", method, path, "start again")
        with self.subTest("a merge the branch's rule refuses"):
            self.instance.replies = {("POST", "pulls/1/merge"): refusal(403, "2 approvals are missing")}
            failure("merge", "2 approvals are missing", "on the pull request")
        self.instance.replies = {}

        with self.subTest("a project whose upstream is on another forge"):
            self.expect("error", PLOMBIR, args=["project"], cwd=self.repository(
                upstream="https://github.com/o/r.git", origin=f"{self.instance.address}/git/g/p.git"))
            for word in ("`upstream`", "`origin`", "clone"):
                self.assertIn(word, self.reason)

        self.instance.shutdown()
        self.instance.server_close()
        for name in commands:
            with self.subTest("stopped instance", name=name):
                failure(name, "cannot be read" if name == "start" else "no usable answer")


if __name__ == "__main__":
    unittest.main()
