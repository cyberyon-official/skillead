<p align="center">
  <img src="logo.png" alt="skillead logo: a head in profile with a visible brain, a light blue arrow rising out of it" width="220">
</p>

<h1 align="center">skillead</h1>

Claude Code skills that take a need from a loose description to a merged
change, with review, QA and a single MR to the default branch — and a
project template that gives any repo the structure those skills read.
GitHub Copilot CLI gets the setup, issue, loop and qa workflows and
the four method skills.

Every script is standard-library Python and runs on Linux, macOS and
Windows.

## Credits

skillead is built on [Romain Baumier](https://github.com/rbaumier)'s
[`rbaumier/skills`](https://github.com/rbaumier/skills). The `/issue` and
`/skillead:milestone` workflows — the contract reviewed before any code, the
review loop, the integration branch, the QA gate — are his design, as is
the "one rule, one place" project structure the template follows.
skillead keeps those two workflows and the skills they load, and makes
them portable: stdlib Python hooks, a per-project profile instead of a
hard-wired stack, a Claude Code plugin. Thanks, Romain.

## Install

skillead is a plugin for Claude Code and for GitHub Copilot CLI; this
repository is also its marketplace.

**Already using it under its old name?** Do not start here: go to the
"Coming from…" section below.

### Claude Code

```
/plugin install skillead --marketplace cyberyon-official/skillead
```

On Claude Code before 2.1.275, in two steps:

```
/plugin marketplace add cyberyon-official/skillead
/plugin install skillead@skillead
```

Optional: `claude plugin configure skillead` sets `guarded_repos`, the
`owner/repo` list where only the `/skillead:issue` publisher may create
issues.

### GitHub Copilot CLI

```sh
copilot plugin marketplace add cyberyon-official/skillead
copilot plugin install skillead@skillead
```

Then invoke a skill by name in a session: `/skillead:issue <your ask>`.

Optional: to let only the `/skillead:issue` publisher create issues on
some repositories, set their `owner/repo` list in an environment variable
before you start Copilot:

```sh
export CLAUDE_PLUGIN_OPTION_GUARDED_REPOS="owner/repo other/repo"
```

In PowerShell:

```powershell
$env:CLAUDE_PLUGIN_OPTION_GUARDED_REPOS = "owner/repo other/repo"
```

### Requirements

| Platform | Skills | Needs |
|---|---|---|
| Claude Code | `setup`, `issue`, `process`, `milestone`, `loop-issues`, `qa`, `ponytail`, `ponytail-review`, `quality-bar`, `quality-bar-review` | `git`, Python ≥ 3.10, `gh` or `glab`. For `issue`, `process` and `milestone` on a Plombir project, a [declared instance](docs/user/plombir-git.md) instead of `gh` or `glab`. On Windows, Git for Windows: Claude Code runs hooks and its Bash tool under Git Bash. |
| GitHub Copilot CLI | `setup`, `issue`, `process`, `milestone`, `loop-issues`, `qa`, `ponytail`, `ponytail-review`, `quality-bar`, `quality-bar-review` | `git`. For `issue`, `process` and `milestone`, a signed-in `gh` or `glab`. On a Plombir project, a [declared instance](docs/user/plombir-git.md) instead. For `setup`, `issue`, `process` and `milestone`, for `guarded_repos`, and for `qa` when it launches the app itself, Python ≥ 3.10, and Git for Windows on Windows. For `qa`, `process` and `milestone` on a web UI, the `chrome-devtools` MCP server. |

### Updates

You receive releases only: work merged on `main` waits for the next one.
Until the first release, installing gives the plugin as it is on `main`.

To update, on Claude Code:

```sh
claude plugin marketplace update skillead
claude plugin update skillead@skillead
```

On Copilot CLI:

```sh
copilot plugin marketplace update skillead
copilot plugin update skillead
```

Then start a new session. If you installed the plugin under its old name,
follow [Coming from skillhead](#coming-from-skillhead) instead.

An update does not change the files setup gave to your projects. When it
changes, adds or removes one of the files setup proposes to a project, a
message in your next session there tells you to type `/skillead:setup`. The
message also appears when the project does not say which version it was set
up with.

- It appears once per project on each machine, for each of Claude Code and
  Copilot CLI, whatever you do next, until another update calls for it.
  Nothing runs or changes by itself.
- It appears only in a session opened in the folder that holds the project's
  `CLAUDE.md`, not in a subfolder.
- On Copilot CLI, it appears after your first prompt.

What the machine remembers, and where: [`SECURITY.md`](SECURITY.md).

## Start a project

One command serves both a new installation and the upgrade of a project
already set up. In a Claude Code or GitHub Copilot CLI session, from the
project's directory:

```
/skillead:setup
```

It infers the name, forge and default branch from the repository, asks the
project type (`web`, `app` or `headless`) unless you gave it, previews what
it will write, never overwrites a file, fills `ci/gates.json` and the
toolchain guide for the detected stack, runs the merge gate, and leaves the
commit to you.

To upgrade a project, first [update the plugin](#updates). Then, in a new
session, run `/skillead:setup` again in each project: it shows how the project
differs from the current template, proposes the absent files and an edit for
each file that differs, and applies only what you accept. It proposes no
change to the project's own files: gate list, glossary, product and design
docs, README, hook profile, numbered ADRs.

Setup records the version it last ran with in the project, as the last line
of `## Agent loop` in `CLAUDE.md`: `- Set up with skillead 1.0.0 (3f9a1c2e).`
The code in brackets identifies the template files of that version. In a
project that already has a `CLAUDE.md`, setup proposes this line like any
other change. Once you commit and share it, the other members and machines
no longer get the message for that version. If the project was set up with a
newer version than yours, setup changes nothing and asks you to update the
plugin first.

Without Claude Code or Copilot CLI, the generator alone does the first step:

```sh
python3 skills/setup/new_project.py ../my-project --name "My project" --forge github --type web --mode draft
python3 skills/setup/new_project.py ../existing-project --dry-run   # lists what it would write
```

This lays down the structure the skills read — `CLAUDE.md` as a pointer
table, coding guides, vocabulary, ADRs, review checklist, test rules,
launch pack, hook profile — plus a merge gate (`ci/check.py`) with guards
that keep those docs honest. Nothing assumes a stack. Details:
[`templates/README.md`](templates/README.md).

## Plombir Git

skillead also works on projects hosted on a Plombir Git instance, once you
have declared that instance on your machine. How to declare it, and what
differs from GitHub and GitLab: [Plombir Git](docs/user/plombir-git.md).

## What differs on Copilot

Some skills and guards behave differently on GitHub Copilot CLI. Before you
leave the loop alone there, read
[What differs on Copilot](docs/user/copilot.md).

## Coming from skillhead

- **Claude Code**: run these two commands, not the install commands above.
  The plugin and its guards are off until the second one is done. Your
  saved options are kept, with Claude Code 2.1.193 or later.

  ```sh
  claude plugin marketplace update skillhead
  claude plugin install skillead@skillhead
  ```

  If you had installed it for one project only, run them in that project
  and add `--scope project` to the second. Then start a new session.

  The marketplace keeps its old name on your machine. For later updates:

  ```sh
  claude plugin marketplace update skillhead
  claude plugin update skillead@skillhead
  ```

- **Do not remove the old marketplace in Claude Code**: that deletes your
  saved options.
- **Copilot CLI**: run `copilot plugin uninstall skillhead`, then
  `copilot plugin marketplace remove skillhead`, then the Copilot install
  commands above. Then start a new session.
- **Your own permission rules**: replace the `skillhead` command and the
  `skillhead:` prefix with `skillead` and `skillead:`.

## `/skillead:process` and `/skillead:loop-issues` start no new run

The loop runs on a milestone only: put the issue in one, then type
`/skillead:milestone <number or title>`. The old commands tell you so, unless
they have a run to finish.

- **A run already begun without a milestone**: either old command finishes
  the issues it had started, in the mode the run began in, and lists the
  others for you to put in a milestone. An `automerge` run merges its final
  PR itself. In draft mode, say "merge the drafts" to deliver its drafts. Do
  not merge such a draft yourself: its PR targets the run's `loop/<date>`
  branch, not the default branch. To have a milestone build the issue again
  instead, close the draft.
- **Scheduled prompts**: replace `/skillead:process` or
  `/skillead:loop-issues` with `/skillead:milestone <name>`.
- **Your own permission rules**: see [Run a milestone](docs/user/run-a-milestone.md).

## What's inside

| Skill | What it does |
|---|---|
| `/skillead:issue` | Turns a need described in bulk into one minimal issue on your forge. |
| `/skillead:milestone` | Implements the open issues of one milestone and delivers them in one main PR. |
| `ponytail`, `ponytail-review` | What to cut: speculative abstractions, reinvented stdlib, needless dependencies. Loaded by the builder and the reviewer. |
| `quality-bar`, `quality-bar-review` | The author-side and reviewer-side quality checklists. |
| `qa` | The QA executor's method: drive the real app, spawn Breakers on hostile inputs, return GO / NO-GO. |

How `/skillead:issue`, its `--request` option and `/skillead:milestone`
behave: [What's inside](docs/user/whats-inside.md).

| Path | Content |
|---|---|
| `.claude-plugin/` | Claude Code packaging: `plugin.json` (manifest), `hooks.json` (the plugin's hooks), `marketplace.json`, `icon.png` |
| `.github/plugin/` | GitHub Copilot CLI packaging: `plugin.json`, which names the skills and agents Copilot gets, `hooks.json`, its hooks, and `guard.py`, which runs Claude Code's PreToolUse hooks there |
| `skills/<name>/` | The skills; `skills/process/hooks/` holds the hook scripts |
| `agents/` | The eleven pinned agents, invoked as `skillead:<name>` |
| `bin/skillead` | Runs a plugin script with a real Python 3.10+; on the Bash tool's `PATH` while the plugin is enabled (`skillead state tick <state.md>`) |

`CONTEXT.md` defines the vocabulary the skills share (roles, contract, gates).

## Run a milestone

`/skillead:milestone <number or title>` starts the loop on a milestone. What
it takes, what you get, and what to do when it stops:
[Run a milestone](docs/user/run-a-milestone.md).

## Adapt the hooks to a project

A project fits the hooks to its own stack in its profile,
`.claude/loop-issues.json`. The keys it can set:
[Adapt the hooks to a project](docs/user/adapt-the-hooks.md).

## Contributing

This repo follows its own template: start from `CLAUDE.md`, which points
to the guides, decisions and checklists (some still to fill in).

```sh
python3 ci/check.py   # merge gate: hook tests, template tests, then the guards
```

On every push and pull request, CI (`.github/workflows/hooks.yml`) runs it
on Ubuntu and Windows with Python 3.10 and 3.13, and rejects any path that
is invalid on NTFS. On macOS it runs on request, with the same Python
versions: start the `macOS` workflow from the Actions tab.

A PR never changes the version, nor the `source` in
`.claude-plugin/marketplace.json`: only a release does, and the merge gate
refuses the rest. If it refuses a PR that changed neither, your clone may
lack the release tags:

```sh
git fetch --tags https://github.com/cyberyon-official/skillead.git
```

### Release a version

In the Actions tab, open the `release` workflow, choose **Run workflow** on
`main`, then `patch`, `minor` or `major`. The run checks `main`, raises the
version, tags it, publishes the release page with its notes, then serves
that version to users.

If a run fails, users keep the previous version, and the run says why. Fix
the cause, then start a new run; do not re-run the old one. If the failed
run had already pushed its tag, the new run finishes that version and
ignores your choice.

## Security

The hooks are guardrails for a cooperative agent, not a sandbox: what they
refuse, how they read commands and what they cannot see is in
[`SECURITY.md`](SECURITY.md).

## Licence

MIT — see `LICENSE`. Derived from [`rbaumier/skills`](https://github.com/rbaumier/skills)
(MIT, Romain Baumier); third-party parts are listed in `THIRD_PARTY.md`.
