"""Publishes a version of the plugin, the only way its version changes."""
import argparse
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping

PLUGIN = ".claude-plugin/plugin.json"
MARKETPLACE = ".claude-plugin/marketplace.json"
TAG_PREFIX = "skillead--v"
SERVED_BEFORE_ANY_RELEASE = ("0.19.0", "./")
# A runner has no identity to commit with.
NAME, EMAIL = "github-actions[bot]", "41898282+github-actions[bot]@users.noreply.github.com"
IDENTITY = {"GIT_AUTHOR_NAME": NAME, "GIT_AUTHOR_EMAIL": EMAIL,
            "GIT_COMMITTER_NAME": NAME, "GIT_COMMITTER_EMAIL": EMAIL}


def publish(repository: Path, part: str, run: Mapping[str, str], create_page: Callable[[str], None]) -> None:
    """Raises `part` of the version, tags it, creates its page, then serves it to users."""
    if run["GITHUB_REF"] != "refs/heads/main":
        raise SystemExit(f"Nothing was published: this run started from {run['GITHUB_REF']}, "
                         "and a release starts from main only. Start a new run and pick the branch main.")
    if run["CHECKS"] != "success":
        raise SystemExit(f"Nothing was published: the checks of main ended with \"{run['CHECKS']}\". "
                         "Open the failed job of this run, fix its cause, then start a release again.")
    try:
        git(repository, "fetch", "--quiet", "--tags", "origin")
        if git(repository, "rev-parse", "origin/main") != run["GITHUB_SHA"]:
            raise SystemExit("Nothing was published: main moved after this run started, so its checks are out of date. "
                             "Start a new run from the Actions tab: re-running this one fails the same way.")
        git(repository, "switch", "--quiet", "--detach", "origin/main")
        stopped = release_tags(repository, "--no-merged", "origin/main")
        if stopped:
            tag = stopped[0]
            print(f"::notice::This run finishes {tag}, which an earlier run left unfinished. "
                  f"The choice \"{part}\" is ignored: start another release for it.")
        else:
            tag = tag_next_version(repository, part, f"{run['GITHUB_SERVER_URL']}/{run['GITHUB_REPOSITORY']}.git")
        git(repository, "push", "--quiet", "origin", f"refs/tags/{tag}")
        create_page(tag)
        serve(repository, tag)
    except subprocess.CalledProcessError as failure:
        raise SystemExit(f"The release stopped: `{shlex.join(failure.cmd)}` failed.\n"
                         f"{failure.stdout}{failure.stderr}\n"
                         "Users keep the previous version. Fix the cause above, then start again with a new run "
                         "from the Actions tab: it finishes this version if its tag was pushed.") from failure


def version_fault(repository: Path) -> str:
    """What changed the version or the served source outside a release, empty when nothing did."""
    released = release_tags(repository, "--merged", "HEAD")
    expected = served_at(repository, released[0]) if released else SERVED_BEFORE_ANY_RELEASE
    if served(*((repository / name).read_text(encoding="utf-8") for name in (PLUGIN, MARKETPLACE))) == expected:
        return ""
    version, source = expected
    return (f"Only a release changes the version and what the marketplace serves. Restore \"version\": \"{version}\" "
            f"in {PLUGIN} and \"source\": {json.dumps(source)} in {MARKETPLACE}. "
            "If you did not change them, this clone may lack the release tags: "
            "run `git fetch --tags https://github.com/cyberyon-official/skillead.git`.")


def tag_next_version(repository: Path, part: str, address: str) -> str:
    version, _ = served_at(repository, "HEAD")
    major, minor, patch = map(int, version.split("."))
    raised = {"patch": f"{major}.{minor}.{patch + 1}",
              "minor": f"{major}.{minor + 1}.0",
              "major": f"{major + 1}.0.0"}[part]
    tag = TAG_PREFIX + raised
    commit_served(repository, raised, {"source": "url", "url": address, "ref": tag}, f"chore(release): {raised}")
    git(repository, "tag", "--annotate", tag, "--message", f"skillead {raised}")
    return tag


def serve(repository: Path, tag: str) -> None:
    """Puts the tag's version and source on `main`, where users read them."""
    git(repository, "switch", "--quiet", "--detach", "origin/main")
    # A plain merge conflicts with work next to `version`.
    git(repository, "merge", "--quiet", "--strategy", "ours", "--no-ff", "--no-commit", tag)
    version, source = served_at(repository, tag)
    commit_served(repository, version, source, f"chore(release): serve {version}")
    git(repository, "push", "--quiet", "origin", "HEAD:refs/heads/main")


def commit_served(repository: Path, version: str, source: object, message: str) -> None:
    plugin, marketplace = (json.loads(text) for text in manifests_at(repository, "HEAD"))
    plugin["version"] = version
    marketplace["plugins"][0]["source"] = source
    for name, content in ((PLUGIN, plugin), (MARKETPLACE, marketplace)):
        text = json.dumps(content, indent=2, ensure_ascii=False) + "\n"
        (repository / name).write_text(text, encoding="utf-8", newline="\n")
    git(repository, "commit", "--quiet", "--all", "--message", message)


def served_at(repository: Path, revision: str) -> tuple:
    return served(*manifests_at(repository, revision))


def served(plugin: str, marketplace: str) -> tuple:
    return json.loads(plugin).get("version"), json.loads(marketplace)["plugins"][0].get("source")


def manifests_at(repository: Path, revision: str) -> list:
    return [git(repository, "show", f"{revision}:{name}") for name in (PLUGIN, MARKETPLACE)]


def release_tags(repository: Path, *selection: str) -> list:
    """The selected release tags, the highest number first."""
    return git(repository, "tag", "--list", f"{TAG_PREFIX}*", "--sort=-v:refname", *selection).splitlines()


def git(repository: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repository, env={**os.environ, **IDENTITY}, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout.strip()


def create_github_page(tag: str) -> None:
    if subprocess.run(["gh", "release", "view", tag], capture_output=True).returncode:
        subprocess.run(["gh", "release", "create", tag, "--verify-tag", "--generate-notes"],
                       check=True, capture_output=True, text=True, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("part", choices=("patch", "minor", "major"))
    chosen = parser.parse_args().part
    try:
        publish(Path.cwd(), chosen, os.environ, create_github_page)
    except SystemExit as refusal:
        # GitHub shows only the first line of an unescaped message.
        print("::error::" + str(refusal).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A"))
        sys.exit(1)
