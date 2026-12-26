#!/usr/bin/env python3
"""A project on the declared Plombir instance and its issues, for /issue and /setup.

  plombir.py project                                    <owner/name>, then its labels
  plombir.py issues <owner/name>                        every issue, open or closed
  plombir.py create <owner/name> <draft.md> [<label>…]  the draft's first line is `# <title>`
"""
import http.client
import json
import sys
from contextlib import closing
from pathlib import Path
from urllib.parse import quote, urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402

DECLARATION = Path.home() / ".skillead" / "plombir.json"
FORM = '{"address": "https://git.example.com", "token": "<access token>"}'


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


def instance_message(text, token):
    try:
        return f' ("{json.loads(text)["error"]["message"]}")'.replace(token, "***")
    except (ValueError, LookupError, TypeError):
        return ""


def ask(address, token, path, read, issue=None):
    """What `read` takes from the JSON answer; `issue` is sent when given."""
    server = urlsplit(address)
    connect = http.client.HTTPConnection if server.scheme == "http" else http.client.HTTPSConnection
    outcome = " Look at the project's issues before retrying: this one may exist." if issue else ""

    def unusable(error):
        # Never the error's text: it can hold the token.
        return L.Fail(f"Plombir: no usable answer from {address} ({type(error).__name__}).{outcome} "
                      f"Check that the instance runs and the address in {DECLARATION}.")

    try:
        # http.client follows no redirect and no proxy: the token stays.
        with closing(connect(server.hostname, server.port, timeout=30)) as connection:
            connection.request("POST" if issue else "GET", f"/api/v1/repos/{path}",
                               json.dumps(issue) if issue else None,
                               {"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
            response = connection.getresponse()
            status, text = response.status, response.read()
        answer = json.loads(text) if 200 <= status < 300 else None
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise unusable(error)
    if 200 <= status < 300:
        try:
            return read(answer)
        except (LookupError, TypeError, AttributeError) as error:
            raise unusable(error)
    if issue and 400 <= status < 500:
        outcome = " Nothing was created."
    said = instance_message(text, token)
    if status in (401, 403):
        raise L.Fail(f"Plombir: {address} refused the token, status {status}{said}.{outcome} Create a token with the "
                     f"`repo` scope, on an account that can write to the project, and put it in {DECLARATION}.")
    raise L.Fail(f"Plombir: {address} answered with status {status}{said}.{outcome} "
                 f"Check the address in {DECLARATION} and the project's name.")


def main(arguments):
    address, token = declared()
    host, project = remote()
    if not address or (arguments == ["project"] and host != urlsplit(address).hostname):
        where = f"its remote is on {host}" if host else "it has no remote with a host"
        raise L.Fail(f"This project is not on a declared Plombir instance: {where}. If it is hosted on Plombir, "
                     f"declare the instance of that host in {DECLARATION}, in this form: {FORM}")
    if not token:
        raise L.Fail(f"Plombir: no access token in {DECLARATION}. Create one on {address} with the `repo` scope, "
                     f"and write it there in this form: {FORM}")

    def reference(issue):
        return f"#{issue['number']} {issue.get('html_url') or f'on {address}'}"

    match arguments:
        case ["project"]:
            labels = ask(address, token, f"{quote(project)}/labels", lambda answer: [label["name"] for label in answer])
            print(project, *labels, sep="\n")
        case ["issues", project]:
            page, has_next = 1, True
            while has_next:
                # No `state`: old releases answer `all` with nothing.
                issues, has_next = ask(
                    address, token, f"{quote(project)}/issues?per_page=100&page={page}",
                    lambda answer: ([f"{reference(issue)} {issue['state']} {issue['title']}"
                                     for issue in answer["data"]], answer["pagination"]["has_next"]))
                print(*issues, sep="\n", end="\n" if issues else "")
                page += 1
        case ["create", project, draft, *labels]:
            try:
                title, _, body = Path(draft).read_text(encoding="utf-8-sig").partition("\n")
            except (OSError, ValueError) as error:
                raise L.Fail(f"Plombir: the draft {draft} cannot be read ({type(error).__name__}). Nothing was created. "
                             "Check that the file exists and is in UTF-8.")
            issue = {"title": title.removeprefix("# "), "body": body, **({"labels": labels} if labels else {})}
            print(ask(address, token, f"{quote(project)}/issues", reference, issue))
        case _:
            raise L.Fail(__doc__)


if __name__ == "__main__":
    L.run(main)
