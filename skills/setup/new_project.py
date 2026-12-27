#!/usr/bin/env python3
"""Lays down the agent-ready structure of templates/project/ in a directory.

  python3 skills/setup/new_project.py <dir> [--name NAME] [--forge github|gitlab|plombir]
                         [--type web|app|headless] [--mode draft|automerge]
                         [--default-branch main] [--only PATH]... [--no-git] [--dry-run]

<dir> absent or empty → a new project (git init on --default-branch).
<dir> holding files → the structure is added beside them: an existing
file is never overwritten, it is listed as identical to the template or
different from it. Rerun with the same options after a plugin update:
absent files are written, or only those named with --only.
Stack-agnostic: fill ci/gates.json, docs/agents/toolchain.md and
.claude/skills/verify/SKILL.md for the project's stack afterwards —
/skillead:setup does it with you. --dry-run lists what would be
written and what is already there, and changes nothing.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

sys.dont_write_bytecode = True
TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "project"
WEB_PROFILE = Path(__file__).resolve().parents[1] / "process" / "profiles" / "generic.json"
FORGE_CI = {"github": ".github/workflows/ci.yml", "gitlab": ".gitlab-ci.yml", "plombir": ".plombir-git-ci.yml"}
MANIFEST = TEMPLATE.parents[1] / ".claude-plugin" / "plugin.json"
PROJECT_OWNED = {"ci/gates.json", "CONTEXT.md", "PRODUCT.md", "DESIGN.md", "README.md", ".claude/loop-issues.json"}


def template_paths() -> list[str]:
    # Sorted as strings: `Path` objects ignore case on Windows only.
    return sorted(src.relative_to(TEMPLATE).as_posix() for src in TEMPLATE.rglob("*")
                  if not src.is_dir() and "__pycache__" not in src.parts)


def installed_reference(forge: Optional[str]) -> str:
    """The installed version, with a digest of what setup proposes to a project on `forge`."""
    digest = hashlib.sha256()
    for relative in template_paths():
        if relative in FORGE_CI.values() and relative != FORGE_CI.get(forge):
            continue
        if re.match(r"docs/adr/(?!0000)[0-9]{4}-", relative):
            continue
        text = "" if relative in PROJECT_OWNED else (TEMPLATE / relative).read_text(encoding="utf-8")
        digest.update(f"{relative}\0{text}\0".encode("utf-8"))
    version = json.loads(MANIFEST.read_text(encoding="utf-8"))["version"]
    return f"- Set up with skillead {version} ({digest.hexdigest()[:8]})."


def reference(text: str) -> Optional[tuple]:
    """((major, minor, patch), digest) of the first readable reference in `text`."""
    found = re.search(r"(?m)^- Set up with skillead ([0-9]+)\.([0-9]+)\.([0-9]+) \(([0-9a-f]{8})\)\.$", text)
    return (tuple(int(number) for number in found.groups()[:3]), found[4]) if found else None


def render(text, values):
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    paths = template_paths()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("--name")
    ap.add_argument("--forge", choices=sorted(FORGE_CI), default="github")
    ap.add_argument("--type", choices=["web", "app", "headless"],
                    help="the first that applies: web (interface in a browser) fills the hook profile's frontend"
                         " pattern; app (desktop, mobile or terminal interface) gives the same files as no type;"
                         " headless (API, plain CLI, library, jobs) makes DESIGN.md say 'No interface'")
    ap.add_argument("--mode", choices=["draft", "automerge"], default="draft")
    ap.add_argument("--default-branch", default="main")
    ap.add_argument("--only", action="append", choices=paths, metavar="PATH",
                    help="of the absent files, write only this one; repeatable")
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    target = Path(a.dir).expanduser().resolve()
    fresh = not target.exists() or not any(target.iterdir())
    values = {"PROJECT": a.name or target.name, "FORGE": a.forge, "MODE": a.mode,
              "DEFAULT_BRANCH": a.default_branch}
    skip = {path for forge, path in FORGE_CI.items() if forge != a.forge}
    refused = sorted(skip & set(a.only or []))
    if refused:
        ap.error(f"--only {refused[0]}: the chosen forge is {a.forge}, which does not use this file. Nothing was written."
                 " Drop it, or choose another forge with --forge.")
    texts = {}
    for relative in paths:
        try:
            texts[relative] = (TEMPLATE / relative).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            sys.exit(f"{TEMPLATE / relative}: not a UTF-8 text, so it cannot be a template. Nothing was written."
                     " Delete this file if it is a stray one, else reinstall the plugin; then run again.")

    installed = installed_reference(a.forge)
    values["REFERENCE"] = installed
    instructions = target / "CLAUDE.md"
    offered = False
    if instructions.is_file():
        current = reference(instructions.read_text(encoding="utf-8", errors="replace"))
        ours = reference(installed)
        if current and current[0] > ours[0]:
            newer, older = (".".join(map(str, version)) for version in (current[0], ours[0]))
            sys.exit(f"This project was set up with skillead {newer}, and the installed plugin is {older}: its files"
                     " are older than the project's. Nothing was written. Update the plugin first"
                     " (https://github.com/cyberyon-official/skillead#updates), open a new session,"
                     " then run setup again.")
        offered = current != ours

    written, identical, different = [], [], []
    for relative, text in texts.items():
        if relative in skip:
            continue
        if a.type == "web" and relative == ".claude/loop-issues.json":
            frontend = json.loads(WEB_PROFILE.read_text(encoding="utf-8"))["frontend"]
            text = text.replace('"frontend": ""', f'"frontend": {json.dumps(frontend)}')
        elif a.type == "headless" and relative == "DESIGN.md":
            text = text.split("\n", 1)[0] + "\n\nNo interface.\n"
        text = render(text, values)
        dst = target / relative
        if dst.exists():
            same = dst.is_file() and dst.read_text(encoding="utf-8", errors="replace") == text
            (identical if same else different).append(relative)
        elif not a.only or relative in a.only:
            written.append(relative)
            if not a.dry_run:
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(text.encode("utf-8"))

    if fresh and not a.no_git and not a.dry_run and shutil.which("git") and not (target / ".git").exists():
        subprocess.run(["git", "init", "-q", "-b", a.default_branch, str(target)], check=False)

    if a.dry_run:
        print(f"Dry run: {len(written)} files would be written to {target}")
        for relative in written:
            print(f"  + {relative}")
    else:
        print(f"{len(written)} files written to {target}")
    for label, names in (("identical to the template", identical),
                         ("different from the template, left untouched", different)):
        if names:
            print(f"Already present, {label}:")
            for relative in names:
                print(f"  {relative}")
    if offered:
        print("To propose for `## Agent loop` in CLAUDE.md, in place of any `- Set up with skillead` line:")
        print(installed)
    print("Next: fill in ci/gates.json, docs/agents/toolchain.md, .claude/skills/verify/SKILL.md,"
          " CONTEXT.md, PRODUCT.md; then run `python3 ci/check.py`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
