#!/usr/bin/env python3
"""Mechanical checks of the loop; exit 2 = refused, reason on stderr.

Exit 1 = forge or usage error, never a refusal.
  check.py issue <gh|glab|plombir> <project> <n> [--blockers | <template section>…]
    A label starting with `blocked`, in any case, refuses first; only
    `blocked-waiting` passes, once the loop's latest question has an answer.
    Then an open blocker that waits, direct or not, refuses. No section
    given → nothing else of the body is judged.
    --blockers → every open direct blocker refuses too, not the template.
    LOOP_INTEGRATED="<n>…": blockers merged into the run's integration
    branch, still open on the forge until the closing MR, count as done.
  check.py answers <gh|glab|plombir> <project> <n>
    WRITES on the forge: 👀 on each answer. Then prints the loop's questions
    and the comments of people who can write, for issue.md.
  check.py created <gh|glab|plombir> <project> <n>
    Reads only. Prints `<slug> #<number> <link>` for each issue, open or
    closed, that a person who can write published from a draft of request
    issue n. Exit 0 and no line: none.
  check.py milestone <gh|glab|plombir> <project> [<number or title>]
    Prints `<key> <title>`, the `queue:` line (its open issues), then the
    `branch:` line, a name Git and a shell accept. The key is unique in the
    project. Refuses unless one open milestone fits.
  check.py contract <contract.md>
    Front lot (a `Files` path matches the profile's `frontend`, or
    LOOP_FRONTEND) → each Need owes an e2e/ test. Run in the repo;
    LOOP_BASE (default HEAD): the ref E2e impact paths must exist on.
  check.py overlap <new contract.md> <in-flight contract.md>…
    Paths matching the profile's `generated` (or LOOP_GENERATED) never hold.
"""
import functools
import itertools
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import quote

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402
import plombir  # noqa: E402

USAGE = "usage: check.py issue|answers|created|milestone|contract|overlap …"
NEED_ID = re.compile(r"(?<!\w)N[0-9]+(?!\w)")
WAITING = "blocked-waiting"
QUESTION = "<!-- skillead:question -->"
LOOP_NOTE = "<!-- skillead:loop -->"
BLOCKED_BY = re.compile(r"(?i)(?:blocked by|bloquée? par) #([0-9]+)")
# Never a bare 404: an issue number can hold it.
NO_SUCH_ISSUE = {"gh": "Could not resolve to an issue", "glab": "(HTTP 404)", "plombir": plombir.NO_SUCH_ISSUE}


# ---------------------------------------------------------------- issue

def ask_forge(argv: list):
    """The JSON a forge command prints; Fail on any forge error."""
    try:
        out = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8")
    except OSError as e:
        raise L.Fail(f"{argv[0]}: {e}")
    if out.returncode != 0:
        raise L.Fail(out.stderr.strip())
    try:
        return json.loads(out.stdout)
    except ValueError:
        raise L.Fail(f"{argv[0]}: unreadable answer to `{' '.join(argv)}`")


def issue_json(forge: str, project: str, n: str) -> dict:
    """{body, open, labels} of issue n of project on forge; Fail on any forge error."""
    if forge == "gh":
        data = ask_forge(["gh", "issue", "view", n, "-R", project, "--json", "body,state,labels"])
    elif forge == "glab":
        data = ask_forge(["glab", "api", f"projects/{project}/issues/{n}"])
    elif forge == "plombir":
        data = plombir.ask("GET", f"{plombir.repository(project)}/issues/{n}")
    else:
        raise L.Fail(f"unknown forge: {forge}")
    try:
        labels = data["labels"]
        if forge == "gh":
            labels = [label["name"] for label in labels]
        elif forge == "plombir":  # a JSON text, null when there is none
            labels = [] if labels is None else json.loads(labels)
        if not isinstance(labels, list) or not all(isinstance(name, str) for name in labels):
            raise TypeError("labels")
    except (KeyError, TypeError, ValueError):  # unknown labels never read as "not blocked"
        raise L.Fail(f"{forge}: unreadable answer for #{n}")
    if forge == "gh":
        return {"body": data.get("body") or "", "open": data.get("state") == "OPEN", "labels": labels}
    if forge == "plombir":
        return {"body": data.get("body") or "", "open": data.get("state") == "open", "labels": labels}
    return {"body": data.get("description") or "", "open": data.get("state") == "opened", "labels": labels}


def check_issue(forge, project, n, sections, fetch=issue_json):
    read = functools.lru_cache(maxsize=None)(fetch)
    issue = read(forge, project, n)
    # Another hold comes first: an answer does not lift it.
    for label in sorted(issue["labels"], key=lambda name: name.lower() == WAITING):
        if not label.lower().startswith("blocked"):
            continue
        entries = thread(forge, project, n) if label.lower() == WAITING else []
        latest = entries[-1] if entries else {"kind": "comment"}
        if latest["kind"] == "question":
            raise L.Refuse(f"waiting issue, no answer yet — {latest['url']}")
        if latest["kind"] == "comment":  # no question at all
            raise L.Refuse(f'on hold by label "{label}" — remove the label, then start the loop again')

    integrated = os.environ.get("LOOP_INTEGRATED", "").replace("#", "").split()
    bodies, seen = [issue["body"]], {n, *integrated}
    for body in bodies:  # grows with each open blocker
        for blocker in BLOCKED_BY.findall(body):
            if blocker in seen:
                continue
            seen.add(blocker)
            try:
                behind = read(forge, project, blocker)
            except L.Fail as e:
                if NO_SUCH_ISSUE[forge] in str(e):
                    continue
                raise
            if not behind["open"]:
                continue
            if WAITING in [label.lower() for label in behind["labels"]]:
                questions = [e["url"] for e in thread(forge, project, blocker) if e["kind"] == "question"]
                raise L.Refuse(f"blocked by #{blocker}, a waiting issue — {questions[-1]}" if questions else
                               f'blocked by #{blocker}, on hold by label "{WAITING}" — remove the label on #{blocker}')
            bodies.append(behind["body"])

    if not sections:
        return
    if sections != ["--blockers"]:
        for name in sections:
            if not any(line.startswith("**" + name) for line in issue["body"].splitlines()):
                raise L.Refuse("outside template")
    for blocker in BLOCKED_BY.findall(issue["body"]):
        if blocker not in integrated and read(forge, project, blocker)["open"]:
            raise L.Refuse(f"blocked by #{blocker}")


def writers(forge: str, project: str, authors: set) -> set:
    """The ids, among authors, of the people who can write to the project."""
    if forge == "gh":
        members = forge_list(forge, f"repos/{project}/collaborators?affiliation=all")
        return authors & {m["id"] for m in members if m["permissions"]["push"] and m["type"] == "User"}
    if forge == "plombir":
        path = plombir.repository(project)
        repository = plombir.ask("GET", path)
        able = [m for m in forge_list(forge, f"{path}/collaborators")
                if m["permission"] in ("write", "admin") and not m["is_bot"]]
        if repository.get("org_id") is None:
            able.append({"user_id": repository["owner_id"]})
        else:
            organization = f"/api/v1/orgs/{quote(project.split('/')[0])}"
            able += [m for m in forge_list(forge, f"{organization}/members") if m["role"] in ("owner", "admin")]
            for team in forge_list(forge, f"{organization}/teams"):
                if team["permission"] in ("write", "admin"):
                    able += forge_list(forge, f"{organization}/teams/{team['id']}/members")
        return authors & {m["user_id"] for m in able}  # `id` is the row's, not the account's
    members = forge_list(forge, f"projects/{project}/members/all?show_seat_info=false")
    able = authors & {m["id"] for m in members if m["access_level"] >= 30 and m["state"] == "active"}
    return {number for number in able if not ask_forge([forge, "api", f"users/{number}"])["bot"]}


def by_local_person(entry: dict) -> bool:
    """False for a Plombir issue or comment that a bot wrote or an import copied."""
    return not entry.get("author_bot_owner") and not entry.get("original_author")


def thread(forge: str, project: str, n: str) -> list:
    """The questions of the loop on issue n and what people who can write said, oldest first."""
    try:
        if forge == "gh":
            comments = [{"id": c["id"], "body": c["body"], "url": c["html_url"],
                         "by": c["user"] or {"id": None}}  # a deleted account
                        for c in forge_list(forge, f"repos/{project}/issues/{n}/comments")]
        elif forge == "glab":
            issue = f"projects/{project}/issues/{n}"
            notes = [c for c in forge_list(forge, f"{issue}/notes?sort=asc") if not c["system"]]
            page = ask_forge([forge, "api", issue])["web_url"] if notes else ""
            comments = [{"id": c["id"], "body": c["body"], "url": f"{page}#note_{c['id']}", "by": c["author"]}
                        for c in notes]
        elif forge == "plombir":
            address, _ = plombir.instance()
            comments = [{"id": c["id"], "body": c["body"],
                         "url": c.get("html_url") or f"comment {c['id']} of #{n} on {address}",
                         "by": {"id": c["author_id"], "username": c["author"]}}
                        for c in forge_list(forge, f"{plombir.repository(project)}/issues/{n}/comments")
                        if by_local_person(c)]
        else:
            raise L.Fail(f"unknown forge: {forge}")
        comments = [c for c in comments if not c["body"].startswith(LOOP_NOTE)]
        able = writers(forge, project, {c["by"]["id"] for c in comments}) if comments else set()
        entries, kind = [], "comment"
        for c in comments:
            if c["by"]["id"] not in able:
                continue
            asked = c["body"].startswith(QUESTION)
            entries.append({"kind": "question" if asked else kind, "id": c["id"], "url": c["url"],
                            "author": c["by"]["login" if forge == "gh" else "username"],
                            "body": c["body"].removeprefix(QUESTION).strip()})
            if asked:
                kind = "answer"
        return entries
    except (KeyError, TypeError, AttributeError):
        raise L.Fail(f"{forge}: unreadable comments or members for #{n}")


def check_answers(forge: str, project: str, n: str) -> None:
    entries = thread(forge, project, n)
    for entry in entries:
        if entry["kind"] != "answer":
            continue
        if forge == "gh":  # the same reaction twice is no error
            ask_forge(["gh", "api", "-X", "POST", f"repos/{project}/issues/comments/{entry['id']}/reactions",
                       "-f", "content=eyes"])
            continue
        if forge == "plombir":
            plombir.ask("POST", f"{plombir.repository(project)}/issues/comments/{entry['id']}/reactions",
                        {"content": "eyes"})
            continue
        emoji = f"projects/{project}/issues/{n}/notes/{entry['id']}/award_emoji"
        if not any(e.get("name") == "eyes" for e in forge_list(forge, emoji)):
            ask_forge(["glab", "api", "-X", "POST", emoji, "-f", "name=eyes"])
    if not entries:
        return
    # Printed last: a failed 👀 leaves no half thread in issue.md.
    print("\n## Comments")
    for entry in entries:
        who = "Question of the loop" if entry["kind"] == "question" else f"{entry['kind'].title()} of {entry['author']}"
        print(f"\n### {who} — {entry['url']}\n\n{entry['body']}")


def check_created(forge: str, project: str, n: str) -> None:
    trace = re.compile(rf"\s*<!-- skillead:draft {re.escape(n)}/(\S+) -->")
    try:
        if forge == "gh":  # its list of issues holds the pull requests
            issues = [(i["body"], (i["user"] or {"id": None})["id"], f"#{i['number']} {i['html_url']}")
                      for i in forge_list(forge, f"repos/{project}/issues?state=all") if "pull_request" not in i]
        elif forge == "glab":
            issues = [(i["description"], i["author"]["id"], f"#{i['iid']} {i['web_url']}")
                      for i in forge_list(forge, f"projects/{project}/issues?scope=all")]
        elif forge == "plombir":
            issues = [(i["body"], i["author_id"], plombir.reference(i))
                      for i in forge_list(forge, f"{plombir.repository(project)}/issues")
                      if by_local_person(i)]
        else:
            raise L.Fail(f"unknown forge: {forge}")
        found = [(draft[1], author, link) for body, author, link in issues if (draft := trace.match(body or ""))]
        able = writers(forge, project, {author for _, author, _ in found}) if found else set()
    except (KeyError, TypeError, AttributeError):
        raise L.Fail(f"{forge}: unreadable issues or members of {project}. Which drafts are already created "
                     "is unknown. Run the same command again.")
    for slug, author, link in found:
        if author in able:
            print(slug, link)


# ---------------------------------------------------------------- milestone

def forge_list(forge: str, path: str) -> list:
    """Every entry of a forge list, one request per page until an empty page."""
    if forge == "plombir":  # its lists without pages ignore `page`
        answer = plombir.get(path)
        if not isinstance(answer, list):
            raise L.Fail(f"{forge}: unreadable answer to `{path}`")
        return answer
    entries = []
    for page in itertools.count(1):
        request = f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}"
        answer = ask_forge([forge, "api", request])
        if not isinstance(answer, list):
            raise L.Fail(f"{forge}: unreadable answer to `{request}`")
        if not answer:
            return entries
        entries += answer


def check_milestone(forge, project, name=""):
    if forge == "gh":
        number, key, base = "number", "number", f"repos/{project}"
        listing = "milestones?state=open"
    elif forge == "glab":
        # A project and a group milestone can share an iid, never an id.
        number, key, base = "iid", "id", f"projects/{project}"
        listing = "milestones?state=active&include_ancestors=true"
    elif forge == "plombir":
        number, key, base = "id", "id", plombir.repository(project)
        listing = "milestones?state=open"
    else:
        raise L.Fail(f"unknown forge: {forge}")
    try:
        milestones = [(str(m[number]), m["title"], m[key]) for m in forge_list(forge, f"{base}/{listing}")]
    except (KeyError, TypeError):
        raise L.Fail(f"{forge}: unreadable milestones of {project}")
    if not milestones:
        raise L.Refuse(f"no open milestone in {project} — create one, put issues in it, "
                       "then type /skillead:milestone <number or title>")

    def choices(found):
        return "".join(f"\n{n} {title}" for n, title, _ in found)

    matches = [m for m in milestones if name in m[:2]]
    if not matches:
        why = f'no open milestone is "{name}"' if name else "no milestone given"
        raise L.Refuse(f"{why} — type /skillead:milestone <number or title> with one of these:{choices(milestones)}")
    if len(matches) > 1:
        raise L.Refuse(f'"{name}" fits several open milestones — type /skillead:milestone '
                       f"with the number or title only one of them has:{choices(matches)}")
    shown, title, unique = matches[0]
    held_by = {"gh": f"milestone={shown}&state=open", "glab": f"milestone={quote(title, safe='')}&state=opened",
               "plombir": "state=open&per_page=100"}[forge]  # no filter by milestone there
    try:
        issues = forge_list(forge, f"{base}/issues?{held_by}")
        if forge == "plombir":
            issues = [i for i in issues if i["milestone_id"] == unique]
        queue = [f"#{i['iid' if forge == 'glab' else 'number']}" for i in issues if "pull_request" not in i]
    except (KeyError, TypeError):
        raise L.Fail(f"{forge}: unreadable issues of milestone {shown} {title}")
    if not queue:
        raise L.Refuse(f"milestone {shown} {title} has no open issue — add or reopen one, "
                       f"then type /skillead:milestone {shown}")
    print(f"{unique} {title}")
    print("queue: " + " ".join(queue))
    bare = "".join(c for c in unicodedata.normalize("NFD", title) if not unicodedata.combining(c))
    branch = "milestones/" + re.sub(r"[^A-Za-z0-9._-]+", "-", bare).strip("-")
    # These suffixes mark the branch of a main PR.
    if (branch.lower().endswith(L.DELIVERY_SUFFIXES)
            or L.git("check-ref-format", f"refs/heads/{branch}").returncode != 0):
        branch = f"milestones/{unique}"
    print(f"branch: {branch}")


# ---------------------------------------------------------------- contract

def files(text: str) -> list:
    for line in L.section(text, "Shapes"):
        if line.startswith("- Files"):
            return L.backticked(line)
    return []


def frontend_re(cwd=None) -> str:
    return os.environ.get("LOOP_FRONTEND") or L.load_profile(cwd).get("frontend") or ""


def generated_re(cwd=None) -> str:
    return os.environ.get("LOOP_GENERATED") or L.load_profile(cwd).get("generated") or ""


NO_READER = re.compile(r"(read by[^:]{0,2}:)[ \t]*([Nn]one|[Nn]obody)[ \t.]*([ \t]—.*)?$")
HAS_READER = re.compile(r"read by[^:]{0,2}:[ \t]*([^\W_]|[`#])")


def check_contract(path):
    text = L.read_text(path)
    needs = [l for l in L.section(text, "Need") if l.startswith("- ")]
    unnamed = next((l for l in needs if not re.match(r"- N[0-9]+ ", l)), None)
    if unnamed:
        raise L.Refuse(f"Need without an N<k> id: {unnamed}")
    test_lines = [l for l in L.section(text, "Tests") if l.startswith("- ")]
    tested = {b for l in test_lines for b in NEED_ID.findall(l)}
    front = frontend_re()
    e2e = None
    if front and any(re.search(front, f) for f in files(text)):
        e2e = {b for l in test_lines if "e2e/" in l for b in NEED_ID.findall(l)}
    no_e2e = []
    for line in needs:
        bid = re.match(r"- (N[0-9]+)", line).group(1)
        if bid not in tested:
            raise L.Refuse(f"Need {bid} has no test")
        if e2e is not None and bid not in e2e:
            no_e2e.append(bid)
    if no_e2e:
        raise L.Refuse("Needs with no e2e/ test: " + " ".join(no_e2e))
    if not files(text):
        raise L.Refuse("Shapes has no '- Files:' line")
    for line in L.section(text, "Shapes"):
        if line.startswith("- changed") and not HAS_READER.search(NO_READER.sub(r"\1", line)):
            name = re.sub(r" — .*", "", re.sub(r"^- changed ", "", line))
            raise L.Refuse(f"no readers for: {name}")
    impact = [l.replace("`", "") for l in L.section(text, "E2e impact") if l.startswith("- ")]
    if not impact:
        raise L.Refuse("E2e impact is missing or empty")
    if any(re.match(r"- [Nn]one — .", l) for l in impact):
        return
    base = os.environ.get("LOOP_BASE") or "HEAD"
    changed_tests = "\n".join(L.section(text, "Changed tests"))
    for line in impact:
        m = re.match(r"- (\S+) — (changed|intact) — .", line)
        if not m:
            raise L.Refuse(f"E2e impact line not '<path> — changed|intact — <reason>': {line}")
        spec, state = m.group(1), m.group(2)
        if L.git("cat-file", "-e", f"{base}:{spec}").returncode != 0:
            raise L.Refuse(f"E2e impact: {spec} not on {base}")
        if state == "changed" and spec not in changed_tests:
            raise L.Refuse(f"E2e impact: {spec} changed but not in Changed tests")


# ---------------------------------------------------------------- overlap

def check_overlap(new, others):
    gen = generated_re()

    def authored(path):
        return {f for f in files(L.read_text(path)) if not (gen and re.search(gen, f))}

    mine = authored(new)
    for other in others:
        shared = sorted(mine & authored(other))
        if shared:
            raise L.Refuse(f"{other}: {' '.join(shared)}")


def main(argv):
    mode = argv[0] if argv else ""
    if mode == "issue" and len(argv) >= 4:
        check_issue(argv[1], argv[2], argv[3], argv[4:])
    elif mode == "answers" and len(argv) == 4:
        check_answers(*argv[1:])
    elif mode == "created" and len(argv) == 4:
        check_created(*argv[1:])
    elif mode == "milestone" and len(argv) in (3, 4):
        check_milestone(*argv[1:])
    elif mode == "contract" and len(argv) == 2:
        check_contract(argv[1])
    elif mode == "overlap" and len(argv) >= 2:
        check_overlap(argv[1], argv[2:])
    else:
        raise L.Fail(USAGE)


if __name__ == "__main__":
    L.run(main)
