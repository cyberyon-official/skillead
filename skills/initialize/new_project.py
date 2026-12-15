#!/usr/bin/env python3
"""Lays down the agent-ready structure of templates/project/ in a directory.

  python3 skills/initialize/new_project.py <dir> [--name NAME] [--forge github|gitlab]
                         [--type web|app|headless] [--mode draft|automerge]
                         [--default-branch main] [--no-git] [--dry-run]

<dir> absent or empty → a new project (git init on --default-branch).
<dir> holding files → the structure is added beside them: an existing
file is never overwritten, it is listed so you merge it by hand.
Stack-agnostic: fill ci/gates.json, docs/agents/toolchain.md and
.claude/skills/verify/SKILL.md for the project's stack afterwards —
/skillhead:initialize does it with you. --dry-run lists what would be
written and kept, and changes nothing.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "project"
WEB_PROFILE = Path(__file__).resolve().parents[1] / "loop-issues" / "profiles" / "generic.json"
FORGE_CI = {"github": ".github/workflows/ci.yml", "gitlab": ".gitlab-ci.yml"}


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
    ap.add_argument("--no-git", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)

    target = Path(a.dir).expanduser().resolve()
    fresh = not target.exists() or not any(target.iterdir())
    values = {"PROJECT": a.name or target.name, "FORGE": a.forge, "MODE": a.mode,
              "DEFAULT_BRANCH": a.default_branch}
    skip = {path for forge, path in FORGE_CI.items() if forge != a.forge}

    written, kept = [], []
    for src in sorted(TEMPLATE.rglob("*")):
        relative = src.relative_to(TEMPLATE).as_posix()
        if src.is_dir() or relative in skip or "__pycache__" in src.parts:
            continue
        dst = target / relative
        if dst.exists():
            kept.append(relative)
            continue
        written.append(relative)
        if a.dry_run:
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = src.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            shutil.copy2(src, dst)
        else:
            if a.type == "web" and relative == ".claude/loop-issues.json":
                frontend = json.loads(WEB_PROFILE.read_text(encoding="utf-8"))["frontend"]
                text = text.replace('"frontend": ""', f'"frontend": {json.dumps(frontend)}')
            elif a.type == "headless" and relative == "DESIGN.md":
                text = text.split("\n", 1)[0] + "\n\nNo interface.\n"
            dst.write_bytes(render(text, values).encode("utf-8"))

    if fresh and not a.no_git and not a.dry_run and shutil.which("git") and not (target / ".git").exists():
        subprocess.run(["git", "init", "-q", "-b", a.default_branch, str(target)], check=False)

    if a.dry_run:
        print(f"Dry run: {len(written)} files would be written to {target}")
        for relative in written:
            print(f"  + {relative}")
    else:
        print(f"{len(written)} files written to {target}")
    if kept:
        print("Already present, left untouched (merge by hand):")
        for relative in kept:
            print(f"  {relative}")
    print("Next: fill in ci/gates.json, docs/agents/toolchain.md, .claude/skills/verify/SKILL.md,"
          " CONTEXT.md, PRODUCT.md; then run `python3 ci/check.py`.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
