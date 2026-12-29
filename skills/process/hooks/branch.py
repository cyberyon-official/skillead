#!/usr/bin/env python3
"""The loop's branches on the forge; exit 2 = refused, reason on stderr.

Exit 1 = a Git command failed, named first on stderr: it never means "free".
  branch.py free <name>…
    Refuses a name that someone else's branch holds or blocks, local or on
    the forge, in any letter case. `issues/` tests the prefix alone.
  branch.py push <name> [<commit>]
    WRITES on the forge: the commit (default HEAD) as branch <name>.
  branch.py delete <name> [<main PR head> origin/<default>]
    WRITES on the forge. With the last two: a milestone run's own branch,
    refused while it holds a commit neither of them has.

`push` records its commit in `refs/skillead/<name>`: a name proves nothing.
"""
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _lib as L  # noqa: E402

USAGE = "usage: branch.py free <name>… | push <name> [<commit>] | delete <name> [<main PR head> origin/<default>]"
HEADS = "refs/heads/"
PROOFS = "refs/skillead/"
SHA = re.compile(r"[0-9a-f]{40,64}")


def free(*names: str) -> None:
    # A remembered `milestones` breaks every fetch of `milestones/…`.
    git("remote", "prune", "origin")
    forge, local = forge_branches(), local_refs()
    here = [ref[len(HEADS):] for ref in local if ref.startswith(HEADS)]
    for name in names:
        for branch in here:
            if blocks(branch.lower(), name.lower()):
                raise refusal(name, branch, "in this clone")
        for branch, tip in forge.items():
            if not blocks(branch.lower(), name.lower()):
                continue
            # Two milestones can share a name.
            own = branch == name and not name.startswith("milestones/") and is_own(tip, local.get(PROOFS + name))
            if not own:
                raise refusal(name, branch, "on the forge")


def push(name: str, commit: str = "HEAD") -> None:
    sha = git("rev-parse", "--verify", f"{commit}^{{commit}}").strip()
    forge = forge_branches()
    tip = forge.get(name, "")
    if not tip:
        blocking = next((branch for branch in forge if blocks(branch, name)), None)
        if blocking:
            raise refusal(name, blocking, "on the forge")
    elif tip != sha:
        # There, a person's merge would read as the loop's.
        allowed = not adds(tip, sha) if name.endswith(L.DELIVERY_SUFFIXES) else is_the_loops(name, tip)
        if not allowed:
            raise refusal(name, name, "on the forge")
    if tip != sha:
        write(name, tip, sha)
    git("update-ref", PROOFS + name, sha)


def delete(name: str, main_pr_head: str = "", default: str = "") -> None:
    tip = forge_branches().get(name)
    if tip:
        if not main_pr_head:
            if not is_the_loops(name, tip):
                raise refusal(name, name, "on the forge")
        elif adds(tip, main_pr_head):
            if not adds(tip, default):
                raise L.Refuse(f"the branch `{name}` was kept: it goes beyond the main PR's head, but `{default}` "
                               "already contains all of it. Delete it by hand if nobody uses it.")
            if adds(tip, main_pr_head, default, but_merges=True):
                raise L.Refuse(f"the branch `{name}` was kept: it holds commits that neither the main PR nor "
                               f"`{default}` has. Merge them or move them to another branch, or delete this branch "
                               "if they are not needed.")
        write(name, tip, "")
    git("update-ref", "-d", PROOFS + name)


def blocks(branch: str, name: str) -> bool:
    """Git keeps no `a` beside `a/b`."""
    return branch in (name, name.split("/")[0]) or branch.startswith(name + "/")


def is_the_loops(name: str, tip: str) -> bool:
    return name.startswith("agent/") or is_own(tip, local_refs().get(PROOFS + name))


def is_own(tip: str, recorded) -> bool:
    """Only merges were added on top of the commit the loop pushed."""
    if not recorded:
        return False
    for line in history("--first-parent", "--parents", tip).splitlines():
        commit, *parents = line.split()
        if commit == recorded:
            return True
        if len(parents) < 2:
            return False
    return False


def adds(tip: str, *known: str, but_merges: bool = False) -> bool:
    """`tip` holds a commit that none of `known` has."""
    return bool(history("-1", *(["--no-merges"] if but_merges else []), tip, *(f"^{commit}" for commit in known)))


def history(*args: str) -> str:
    """`git rev-list`, once the commits this clone lacks are fetched."""
    result = L.git("rev-list", *args)
    if result.returncode == 0:
        return result.stdout
    for sha in (arg.lstrip("^") for arg in args):
        if SHA.fullmatch(sha) and L.git("cat-file", "-e", f"{sha}^{{commit}}").returncode != 0:
            git("fetch", "-q", "--no-tags", "origin", sha)
    return git("rev-list", *args)


def forge_branches() -> dict:
    lines = (line.split("\t") for line in git("ls-remote", "--heads", "origin").splitlines())
    return {ref[len(HEADS):]: sha for sha, ref in lines}


def local_refs() -> dict:
    listed = git("for-each-ref", "--format=%(refname) %(objectname)", HEADS, PROOFS)
    return dict(line.split(" ") for line in listed.splitlines())


def write(name: str, tip: str, sha: str) -> None:
    """Refused by the forge if the branch moved since `tip` was read; no `sha` deletes it."""
    try:
        git("push", "-q", f"--force-with-lease={HEADS}{name}:{tip}", "origin", f"{sha}:{HEADS}{name}")
    except L.Fail as error:
        raise L.Fail(f"{error} (branch `{name}`). If it fails again, check the forge's protection rules for this "
                     "name and the repository's pre-push hook.") from error


def git(*args: str) -> str:
    result = L.git(*args)
    if result.returncode != 0:
        raise L.Fail(f"git {args[0]}: {' '.join(result.stderr.split())}")
    return result.stdout


def refusal(name: str, branch: str, place: str) -> L.Refuse:
    text = (f"the loop needs the branch name `{name}`, but the branch `{branch}` {place} was not created by "
            "this run, or someone has changed it since. It was left as it is. Rename it to keep its work, or "
            "delete it if nothing is left to deliver.")
    if branch.lower().startswith("milestones/"):
        text += (" First check it for undelivered work. If its run lives on another machine, continue there. "
                 "If another milestone holds the name, you can rename this milestone instead.")
    return L.Refuse(text)


def main(argv):
    command, args = (argv[0], argv[1:]) if argv else ("", [])
    if command == "free" and args:
        free(*args)
    elif command == "push" and len(args) in (1, 2):
        push(*args)
    elif command == "delete" and len(args) in (1, 3):
        delete(*args)
    else:
        raise L.Fail(USAGE)


if __name__ == "__main__":
    L.run(main)
