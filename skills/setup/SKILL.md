---
name: setup
description: >-
  Lay down the skillead project structure (pointer CLAUDE.md, guides, ADRs,
  launch pack, hook profile, merge gate) in a new or existing repository, then
  fill the merge gate for its stack, or upgrade a project already set up. Use
  when the user asks to bootstrap, set up or upgrade a project for skillead.
argument-hint: "[dir] [--name NAME] [--forge github|gitlab|plombir] [--type web|app|headless] [--mode draft|automerge] [--default-branch BRANCH]"
disable-model-invocation: true
---

# /skillead:setup

`new_project.py`, next to this file, is the only thing that writes the template; this skill runs
it with the right facts and fills in what a script cannot guess. The script never
overwrites a file; an existing file changes only through an edit the user
approved. Nothing is committed.

When you ask for a go or a choice, your message itself holds, in the user's
language and in full, all that the steps below tell you to show or propose:
every path, difference and content, never a count. The user may not see a
command's output. Leave out an empty category.

## On GitHub Copilot CLI only

On any other platform, skip this section. On GitHub Copilot CLI, it
completes the parts it names:

- **Steps 1 to 3** — only what the user writes or picks is an answer or an
  approval. After the dry run, and after a proposal, end your turn and wait:
  only a message the user writes after it is the go, for what you had shown.
  A refusal to go on, no answer, an automatic answer (the user is "not
  available" or "away", "work autonomously") or an unattended run is neither:
  stop, write nothing. Declining files or edits, even all of them, is an
  answer: leave those as they are and go on with the workflow.
- **`skillead new_project`, `skillead plombir`** — not on the `PATH` there:
  run `python3 <this skill's folder>/new_project.py` and
  `python3 <this skill's folder>/../process/hooks/plombir.py` instead
  (`python` or `py -3` on Windows), with the same arguments.

## 1. Gather the facts

Target: the `dir` argument, else the current working directory.

**Already set up**: the target's `CLAUDE.md` has an `## Agent loop` section.
Read the mode, the forge and the default branch from that section and the
name from the file's title, unless the user passed them. Ask only for one you
cannot read there, and never for the type. Skip the table below.

Otherwise it is a first setup. For each fact the user did not pass, infer it
and show where it came from:

| Fact | Source, in order |
|---|---|
| `--name` | `name` in `package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod` module tail; else the directory name |
| `--forge` | `git remote get-url origin`: `github` if its host is `github.com`, `gitlab` if it is `gitlab.com`; else `plombir` if `skillead plombir project`, run in the target, succeeds or fails with a message that starts with `Plombir:` (setup needs no token: do not pass that message on, never ask for a token, never open the declaration file it names); else `github` if the URL contains `github`, `gitlab` if it contains `gitlab`; else ask, with the three choices: GitHub, GitLab or Plombir |
| `--default-branch` | `git symbolic-ref --short refs/remotes/origin/HEAD` minus `origin/`; else the current branch; else `main` |
| `--type` | the invocation, as the flag or in words; else ask, never infer: `web` (interface in a browser), `app` (desktop, mobile or terminal interface) or `headless` (API, plain CLI, library, jobs). The question says that a project of several kinds takes the first that applies: a web interface with an API is `web` |
| `--mode` | `draft` — `automerge` only when the user asks for it |

## 2. Preview, then write

1. Run `skillead new_project <dir> <flags> --dry-run` and show the user the
   facts, the project type among them on a first setup, the files it would
   write, and the existing ones, identical or different. Already set up:
   leave the numbered ADRs from `0001` on out of the files to write, because
   the project may have removed them; and if `DESIGN.md` or
   `.claude/loop-issues.json` is absent, say that it comes back without a
   project type unless the user gives one (`--type`).
   If the script refuses because a newer skillead set up the project, pass its
   message on and stop here: propose nothing, write nothing.
2. First setup: on their go-ahead, run the same command without `--dry-run`.
   Already set up: the user chooses among the files shown as to write.
   Run the same command without `--dry-run`, with one `--only <path>` per
   accepted file; if there is none, do not run it. Either way, go on to the
   comparison.
3. Compare each file listed as different, and no other, with its version in
   `templates/project/` in the plugin, reading each `{{…}}` there as the fact
   it stands for. Edit a file only once the user approved its proposal; a
   refused one leaves the file as it is. Leave the line
   `- Set up with skillead …` out of this comparison: item 4 below handles it.

   | File | What to do |
   |---|---|
   | `ci/check.py`, the template's own files in `ci/guards/`, `docs/adr/0000-template.md` | Show every line the template's version adds, changes or removes, and propose that version. |
   | `ci/gates.json`, `CONTEXT.md`, `PRODUCT.md`, `DESIGN.md`, `README.md`, `.claude/loop-issues.json`, numbered ADRs from `0001` on | Say that they differ and are the project's. Propose nothing here; on a first setup only, "Fill the gate for the stack" may propose to fill `ci/gates.json` and `.claude/loop-issues.json`. |
   | Any other | Show the missing, changed and extra parts, and propose an edit that keeps the project's own text, ADR index rows included, unless the user asks to remove it. A skillead command that the template names differently is not the project's own text: propose the template's. Never add a pointer to an absent file. `CLAUDE.md` is merged, never replaced. |

4. When the script printed a `- Set up with skillead …` line to propose, on a
   first setup too, propose it for `CLAUDE.md` separately from every other
   change, even when no file differs or the user refuses all the rest. Copy
   the line as printed, never one you compose. Say what it means: the version
   setup last ran with here, not that every change was accepted; it spares
   the user, and others who share the project, the reminder for this version.
   Approved, it replaces the existing `- Set up with skillead` line, else it
   becomes the last line of `## Agent loop`; there is never a second one. If
   the file has no such section, propose the section with it. If the line
   would take `CLAUDE.md` to 5000 bytes or more (guard `claude_md_ceiling`),
   say in the same proposal what to shorten.

## 3. Fill the gate for the stack

Fill in without asking only the files below that the generator wrote in
step 2. For one that already existed:

- first setup: propose the filling, and edit the file only once the user
  approved it;
- project already set up: leave it as it is. If the generator wrote none of
  the files below, go to step 4.

Detect the stack from its manifests (`package.json` and its lockfile,
`pyproject.toml`, `Cargo.toml`, `go.mod`, `pom.xml` / `build.gradle*`,
`*.csproj` / `*.sln`, `Makefile`), and the CI the repo already runs. Then:

- **`ci/gates.json`**: set the `check`, `lint`, `test` and `build` steps to
  commands the project already uses (its scripts, Makefile targets, existing
  CI jobs). Leave a step's `run` empty rather than invent a command; remove a
  step only if the stack has no such phase.
- **`docs/agents/toolchain.md`**: replace each `<…>` placeholder with the
  stack's package manager, lockfile, cache repair command and banned commands.
- **`.claude/loop-issues.json`**: add the stack's test runners to
  `test_patterns_extra` when the defaults miss them.
- **`.plombir-git-ci.yml`**: set `image` to one that holds Python 3 and the
  stack's tools.

Run each gate command once before writing or proposing it. One that fails is
reported to the user, not written.

## 4. Check and hand over

Run `python3 ci/check.py` in the target (`python` or `py -3` on Windows) and
report its result. Then list what only the user can write (on a project
already set up, only those the generator just wrote), each with one line on
what it holds:

- `CONTEXT.md` — the domain vocabulary;
- `PRODUCT.md` — users, needs, product rules;
- `DESIGN.md` — the visual and interaction design, if there is a UI;
- `.claude/skills/verify/SKILL.md` — how to launch and drive the app.

Stop there. The user reviews and commits.
