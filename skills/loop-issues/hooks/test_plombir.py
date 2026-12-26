#!/usr/bin/env python3
"""Plombir issues, against a fake instance: python3 skills/loop-issues/hooks/test_plombir.py"""
import json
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
from test_hooks import HookCase, git  # noqa: E402

PLOMBIR = HOOKS / "plombir.py"
TOKEN = "fake-token-for-tests"


class Answer(BaseHTTPRequestHandler):
    def respond(self):
        path, query = urlsplit(self.path).path, parse_qs(urlsplit(self.path).query)
        sent = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        issue = json.loads(sent) if sent else None
        self.server.requests.append((self.command, path, self.headers["Authorization"], issue))
        status, headers, answer = self.server.reply or (200, {}, self.usual_answer(path, query, issue))
        text = answer if isinstance(answer, str) else json.dumps(answer)
        self.send_response(status)
        for name, value in {**headers, "Content-Length": str(len(text.encode()))}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(text.encode())

    do_GET = do_POST = respond

    def usual_answer(self, path, query, issue):
        if issue:
            link = {"html_url": f"{self.server.external_url}{path}/7"} if self.server.external_url else {}
            return {"number": 7, "state": "open", "title": issue["title"], **link}
        if path.endswith("/labels"):
            return [{"name": "bug"}, {"name": "ready-for-agent"}]
        # The oldest release compares any `state`, `all` included.
        issues = [i for i in self.server.issues if "state" not in query or i["state"] == query["state"][0]]
        page = int(query.get("page", ["1"])[0])
        return {"data": issues[page - 1:page], "pagination": {"has_next": page < len(issues)}}

    def log_message(self, *_):
        pass


class FakePlombir(socketserver.ThreadingTCPServer):
    """A Plombir instance that records its requests and lists one issue per page."""
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Answer)
        self.address = f"http://127.0.0.1:{self.server_address[1]}"
        self.external_url = ""
        self.issues = []
        self.requests = []  # (method, path, Authorization, sent issue)
        self.reply = None   # (status, headers, answer) in place of the usual one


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


if __name__ == "__main__":
    unittest.main()
