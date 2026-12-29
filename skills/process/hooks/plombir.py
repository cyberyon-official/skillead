#!/usr/bin/env python3
"""The declared Plombir instance, for /issue, /setup and the loop.

  plombir.py project               <owner/name>, then its labels
  plombir.py issues <owner/name>   every issue, open or closed
  plombir.py create <owner/name> <draft.md> [--milestone <id>] [<label>…]
    The draft's first line is `# <title>`.
  plombir.py api GET <owner/name> <path>
    Prints the JSON, every page of a list in one array; a path that names
    `page=` gives that page alone.
  plombir.py api <POST|PATCH> <owner/name> <path> <field>…
    A field: <key>=<text>, <key>=@<file or - for stdin>, <key>:=<json>.
    Writes only comments, reviews, milestones, labels, issues and pull
    requests that exist, and new pull requests.
  plombir.py start <owner/name> <default branch>
    Checks the instance's version, then closes the issues that the merged,
    checked main PRs delivered.
  plombir.py merge <owner/name> <pull request> <full sha>
    Merges that head once its pipelines have passed and at least one job ran.
    Exit 2: this head cannot be merged. Exit 1: not now, or no answer.
"""
import http.client
import itertools
import json
import re
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402

DECLARATION = Path.home() / ".skillead" / "plombir.json"
FORM = '{"address": "https://git.example.com", "token": "<access token>"}'
NEW_TOKEN = ("Create a token with the `repo` scope, on an account that can write to the project, "
             f"and put it in {DECLARATION}.")
GIVE_RIGHT = "Give the token's account that right, or do this step yourself, then start again."
CREATION = " Nothing was created.", " Look at the project's issues before retrying: this one may exist."
CHANGE = " Nothing was changed.", " It may have been done: look before retrying."

OLDEST = 0, 5, 1  # reactions, and a merge that names its commit
WRITES = re.compile(r"POST (issues/[0-9]+/comments|pulls|pulls/[0-9]+/reviews|milestones|labels)"
                    r"|PATCH (issues|pulls)/[0-9]+")
FIELD = re.compile(r"(\w+)(:?=)(.*)", re.DOTALL)
NO_SUCH_ISSUE = "issue not found"  # never a bare 404: a hidden repository answers it too
CLOSED_MARK = "<!-- skillead:closed -->"
RED = "failed", "failure", "error", "canceled"
WAITING = "manual", "waiting_approval"


def remote():
    """(host, owner/name) of the project's remote; empty when it has none."""
    for name in ("upstream", "origin"):
        found = L.git("remote", "get-url", name)
        if found.returncode == 0:
            url = found.stdout.strip()
            try:
                parts = urlsplit(url if "://" in url else "ssh://" + url.replace(":", "/", 1))
                host = parts.hostname or ""
            except ValueError:
                return "", ""
            return host, "/".join(parts.path.strip("/").removesuffix(".git").split("/")[-2:])
    return "", ""


def declared():
    """(address, token) the user declared; empty when missing or unreadable."""
    try:
        declaration = json.loads(DECLARATION.read_bytes())
        parts = urlsplit(declaration["address"])
        host = parts.netloc.rpartition("@")[2]
        return f"{parts.scheme}://{host}" if parts.scheme and host else "", declaration.get("token")
    except (OSError, ValueError, LookupError, TypeError, AttributeError):
        return "", ""


def instance(of_this_project=False):
    """(address, token) to use; `of_this_project`: the remote has to be on that host."""
    address, token = declared()
    host = "" if address and not of_this_project else remote()[0]
    if not address or (of_this_project and host != urlsplit(address).hostname):
        where = f"its remote is on {host}" if host else "it has no remote with a host"
        raise L.Fail(f"This project is not on a declared Plombir instance: {where}. If it is hosted on Plombir, "
                     f"declare the instance of that host in {DECLARATION}, in this form: {FORM} "
                     "`upstream` is read before `origin`: if only `origin` is on Plombir, "
                     "work from a clone without `upstream`.")
    if not token:
        raise L.Fail(f"Plombir: no access token in {DECLARATION}. Create one on {address} with the `repo` scope, "
                     f"and write it there in this form: {FORM}")
    return address, token


def repository(project):
    return f"/api/v1/repos/{quote(project)}"


def instance_message(text, token):
    try:
        return f' ("{json.loads(text)["error"]["message"]}")'.replace(token, "***")
    except (ValueError, LookupError, TypeError):
        return ""


def unusable(address, error, outcome=""):
    # Never the error's text: it can hold the token.
    return L.Fail(f"Plombir: no usable answer from {address} ({type(error).__name__}).{outcome} "
                  f"Check that the instance runs and the address in {DECLARATION}.")


def ask(method, path, body=None, read=lambda answer: answer, statuses=range(200, 300),
        outcomes=CHANGE, remedy=GIVE_RIGHT):
    """What `read` takes from the JSON answer; `outcomes`: after a refused write, after a doubtful one."""
    address, token = instance()
    server = urlsplit(address)
    connect = http.client.HTTPConnection if server.scheme == "http" else http.client.HTTPSConnection
    refused, doubtful = ("", "") if method == "GET" else outcomes
    try:
        # http.client follows no redirect and no proxy: the token stays.
        with closing(connect(server.hostname, server.port, timeout=30)) as connection:
            connection.request(method, path, None if body is None else json.dumps(body),
                               {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
            response = connection.getresponse()
            status, text = response.status, response.read()
        if status in statuses:
            return read(json.loads(text))
    except (OSError, http.client.HTTPException, ValueError, LookupError, TypeError, AttributeError) as error:
        raise unusable(address, error, doubtful)
    outcome = refused if 400 <= status < 500 else doubtful
    said = instance_message(text, token)
    if status in (401, 403):
        raise L.Fail(f"Plombir: {address} refused the token, status {status}{said}, "
                     f"for {method} {path}.{outcome} {remedy}")
    if status == 409:
        raise L.Refuse(f"Plombir: {address} refused {method} {path}, status 409{said}.{outcome} "
                       "Look at its present state before retrying.")
    raise L.Fail(f"Plombir: {address} answered with status {status}{said}.{outcome} "
                 f"Check the address in {DECLARATION} and the project's name.")


def get(path, remedy=GIVE_RIGHT):
    """The answer; for a list with pages, the entries of all of them, unless `path` names one."""
    def page(answer):
        if isinstance(answer, dict) and "pagination" in answer and not re.search(r"[?&]page=", path):
            return list(answer["data"]), answer["pagination"]["has_next"]
        return answer, False

    found, has_next = ask("GET", path, read=page, remedy=remedy)
    for number in itertools.count(2):
        if not has_next:
            return found
        more, has_next = ask("GET", f"{path}{'&' if '?' in path else '?'}page={number}", read=page, remedy=remedy)
        found += more


def reference(entry, name="#{number}"):
    """How the user finds an issue or a pipeline: its link when the instance gives one."""
    return f"{name.format(**entry)} {entry.get('html_url') or f'on {declared()[0]}'}"


def create(project, draft, options):
    milestone, labels = None, options
    if options[:1] == ["--milestone"]:
        if len(options) < 2 or not options[1].isdecimal():
            raise L.Fail("Plombir: `--milestone` needs the milestone's id, a number. Nothing was created. "
                         f"Read it with `skillead plombir api GET {project} milestones`.")
        milestone, labels = int(options[1]), options[2:]
    try:
        title, _, body = Path(draft).read_text(encoding="utf-8-sig").partition("\n")
    except (OSError, ValueError) as error:
        raise L.Fail(f"Plombir: the draft {draft} cannot be read ({type(error).__name__}). Nothing was created. "
                     "Check that the file exists and is in UTF-8.")
    issue = {"title": title.removeprefix("# "), "body": body, **({"labels": labels} if labels else {}),
             **({} if milestone is None else {"milestone_id": milestone})}
    created, held_by = ask("POST", f"{repository(project)}/issues", issue,
                           lambda answer: (reference(answer), answer.get("milestone_id")),
                           outcomes=CREATION, remedy=NEW_TOKEN)
    if milestone is not None and held_by != milestone:
        raise L.Fail(f"Plombir: the issue was created outside milestone {milestone}: {created}. "
                     "Put it in the milestone on the instance; do not create it again.")
    print(created)


def field(argument):
    """(key, value) of a field of `api`."""
    parsed = FIELD.fullmatch(argument)
    if not parsed:
        raise L.Fail(f"Plombir: `{argument}` is not a field. Nothing was sent. "
                     "Write <key>=<text>, <key>=@<file or -> or <key>:=<json>.")
    key, separator, value = parsed.groups()
    try:
        if separator == ":=":
            return key, json.loads(value)
        if value == "@-":
            return key, L.read_stdin()
        if value.startswith("@"):
            return key, Path(value[1:]).read_text(encoding="utf-8-sig")
    except (OSError, ValueError) as error:
        raise L.Fail(f"Plombir: the value of `{key}` cannot be read ({type(error).__name__}). Nothing was sent. "
                     "Check the JSON, or that the file exists and is in UTF-8.")
    return key, value


def write(method, project, path, fields):
    if not WRITES.fullmatch(f"{method} {path}"):
        raise L.Fail(f"Plombir: `api` does not send `{method} {path}` with fields. Nothing was sent. It writes only a "
                     "new comment, review, milestone, label or pull request, and changes to an issue or a pull "
                     "request. `skillead plombir create` creates an issue, `skillead plombir merge` merges.")
    return ask(method, f"{repository(project)}/{path}", dict(map(field, fields)))


def check_version():
    needed = ".".join(map(str, OLDEST))
    try:
        found = ask("GET", "/health", read=lambda answer: str(answer["version"]), statuses=(200, 503))
    except L.Fail as error:
        raise L.Fail(f"Plombir: the instance's version cannot be read; {needed} or later is needed. "
                     f"Nothing was started. {error}")
    version = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)", found)
    if not version:
        raise L.Fail(f'Plombir: the instance\'s version cannot be read: it says "{found}"; {needed} or later is '
                     "needed. Nothing was started. Install a released version of Plombir on the instance.")
    if tuple(map(int, version.groups())) < OLDEST:
        raise L.Fail(f"Plombir: the instance runs version {found}; {needed} or later is needed. "
                     "Nothing was started. Update the instance, then start again.")


def close_issue(project, number):
    """Whether the issue needs nothing more; prints what was done, or why not."""
    path = f"{repository(project)}/issues/{number}"
    try:
        if ask("GET", path, read=lambda issue: issue["state"]) == "open":
            if ask("PATCH", path, {"state": "closed"}, lambda issue: issue["state"]) != "closed":
                raise L.Fail("the instance did not confirm it: close it yourself, or start again")
            print(f"closed #{number}")
    except (L.Fail, L.Refuse) as error:
        if NO_SUCH_ISSUE not in str(error):
            print(f"left to close: #{number} — {' '.join(str(error).split())}")
            return False
    return True


def start(project, default_branch):
    check_version()
    for pull in get(f"{repository(project)}/pulls?state=merged&per_page=100"):
        text = pull["body"] or ""
        if (pull["head_repo_id"] is not None or pull["base_branch"] != default_branch
                or not pull["head_branch"].endswith(L.DELIVERY_SUFFIXES) or CLOSED_MARK in text
                or f"<!-- skillead:checked {pull['head_sha']} -->" not in text):
            continue
        numbers = dict.fromkeys(re.findall(r"(?i)\bcloses #([0-9]+)", text))
        if all([close_issue(project, number) for number in numbers]):  # a list: each one is tried
            try:
                ask("PATCH", f"{repository(project)}/pulls/{pull['number']}", {"body": f"{text}\n{CLOSED_MARK}\n"})
            except L.Refuse as error:
                raise L.Fail(str(error))


def check_pipelines(project, sha):
    """Fails or refuses unless, on that commit, the last pipeline of each branch and trigger passed and a job ran."""
    latest = {}  # by trigger: a run started by hand never hides a red push
    # ponytail: reads the whole list, which has no filter by commit; use one when the API has it.
    for pipeline in get(f"{repository(project)}/pipelines?per_page=100"):
        if pipeline["commit_sha"] == sha and pipeline["trigger_type"] != "agent_run":
            latest.setdefault((pipeline["ref_name"], pipeline["trigger_type"]), pipeline)
    if not latest:
        raise L.Fail(f"Plombir: not merged, commit {sha} has no pipeline yet. Try again later; "
                     "if none appears, turn CI on for the project, with a workflow that a push starts.")
    unfinished = [pipeline for pipeline in latest.values() if pipeline["status"] != "success"]
    for pipeline in sorted(unfinished, key=lambda pipeline: pipeline["status"] not in RED):
        status, link = pipeline["status"], reference(pipeline, "pipeline {id}")
        if status in RED:
            raise L.Refuse(f"Plombir: not merged, the pipeline is red ({status}): {link}. "
                           "Fix it, then push again, or retry it there when the code is not the cause.")
        if status in WAITING:
            raise L.Fail(f"Plombir: not merged, the pipeline is waiting for a person's approval ({status}): {link}. "
                         "Approve it there, then try again.")
        raise L.Fail(f"Plombir: not merged, the pipeline has not passed yet ({status}): {link}. Try again later.")
    jobs = []  # their statuses: a pipeline is `success` even when all were skipped
    for pipeline in latest.values():
        link = reference(pipeline, "pipeline {id}")
        try:
            jobs += ask("GET", f"{repository(project)}/pipelines/{pipeline['id']}",
                        read=lambda answer: [job["status"] for stage in answer["stages"] for job in stage["jobs"]])
        except L.Fail as error:
            raise L.Fail(f"Plombir: not merged, the jobs of {link} cannot be read. {error}")
    if all(status == "skipped" for status in jobs):
        raise L.Refuse(f"Plombir: not merged, no CI job ran on commit {sha}: {link}. Correct the conditions of the "
                       "workflow, or start a pipeline whose jobs run, then merge again.")


def merge(project, number, sha):
    path = f"{repository(project)}/pulls/{number}"

    def is_merged(pull):
        return pull["state"] == "merged" and pull["head_sha"] == sha

    pull = get(path)
    if not is_merged(pull):
        why = (f"its head is {pull['head_sha']}, not the reviewed commit {sha}" if pull["head_sha"] != sha else
               "it is closed" if pull["state"] == "closed" else "it is a draft" if pull["is_draft"] else "")
        if why:
            raise L.Refuse(f"Plombir: pull request #{number} was not merged: {why}.")
        check_pipelines(project, sha)
        refusal = L.Fail("The instance has not finished it: look at the pull request, then try again.")
        try:
            ask("POST", f"{path}/merge", {"strategy": "merge", "head_sha": sha},
                remedy="Do what the instance asks on the pull request, or give the token's account "
                       "the right to merge, then start again.")
        except (L.Fail, L.Refuse) as error:
            refusal = error
        pull = get(path)  # an answer can be lost: only the pull request tells
        if not is_merged(pull):
            # A merge under way refuses a second one: wait for it.
            verdict = L.Fail if pull["state"] == "merging" else type(refusal)
            raise verdict(f"Plombir: pull request #{number} is not merged, its state is "
                          f"\"{pull['state']}\". {refusal}")
    print(f"merged {pull['merge_commit_sha']}")


def main(arguments):
    address, _ = instance(of_this_project=arguments == ["project"])
    try:
        match arguments:
            case ["project"]:
                _, project = remote()
                labels = ask("GET", f"{repository(project)}/labels",
                             read=lambda answer: [label["name"] for label in answer], remedy=NEW_TOKEN)
                print(project, *labels, sep="\n")
            case ["issues", project]:
                # No `state`: old releases answer `all` with nothing.
                for issue in get(f"{repository(project)}/issues?per_page=100", remedy=NEW_TOKEN):
                    print(f"{reference(issue)} {issue['state']} {issue['title']}")
            case ["create", project, draft, *options]:
                create(project, draft, options)
            case ["api", "GET", project, path]:
                print(json.dumps(get(f"{repository(project)}/{path}"), ensure_ascii=False))
            case ["api", method, project, path, *fields]:
                print(json.dumps(write(method, project, path, fields), ensure_ascii=False))
            case ["start", project, default_branch]:
                start(project, default_branch)
            case ["merge", project, number, sha]:
                merge(project, number, sha)
            case _:
                raise L.Fail(__doc__)
    except (LookupError, TypeError, AttributeError) as error:
        raise unusable(address, error)


if __name__ == "__main__":
    L.run(main)
