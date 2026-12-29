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

### Requirements

| Platform | Skills | Needs |
|---|---|---|
| Claude Code | `setup`, `issue`, `process`, `milestone`, `loop-issues`, `qa`, `ponytail`, `ponytail-review`, `quality-bar`, `quality-bar-review` | `git`, Python ≥ 3.10, `gh` or `glab`. For `issue`, `process` and `milestone` on a Plombir project, a [declared instance](#plombir-git) instead of `gh` or `glab`. On Windows, Git for Windows: Claude Code runs hooks and its Bash tool under Git Bash. |
| GitHub Copilot CLI | `setup`, `issue`, `process`, `milestone`, `loop-issues`, `qa`, `ponytail`, `ponytail-review`, `quality-bar`, `quality-bar-review` | `git`. For `issue`, `process` and `milestone`, a signed-in `gh` or `glab`. On a Plombir project, a [declared instance](#plombir-git) instead. For `setup`, `issue`, `process` and `milestone`, for `guarded_repos`, and for `qa` when it launches the app itself, Python ≥ 3.10, and Git for Windows on Windows. For `qa`, `process` and `milestone` on a web UI, the `chrome-devtools` MCP server. |

### Plombir Git

`/skillead:setup` sets up a project hosted on GitHub, GitLab or a
[Plombir Git](https://github.com/Nettechnologys/plombir-git) instance, and
`/skillead:issue` and `/skillead:milestone` work on all three. Declare your
instance once, in this file of your home folder:

- Linux and macOS: `~/.skillead/plombir.json`
- Windows: `%USERPROFILE%\.skillead\plombir.json`

```json
{"address": "https://git.example.com", "token": "<access token>"}
```

Create the token on your instance, with the `repo` scope, on an account
that can write to your projects. A project is on Plombir when its
`upstream` remote, or else `origin`, is on the host of that address. `setup`
looks at `origin` first: on `github.com` or `gitlab.com`, it proposes that
forge.

The token is sent to that address only. Keep the file readable by you
alone (`chmod 600 ~/.skillead/plombir.json` on Linux and macOS) and never
put it in a repository. skillead reads one instance, and does not go
through the proxy set in your environment. `setup` needs no token: the
address is enough for it to recognise a project.

`/skillead:milestone` needs Plombir v0.5.1 or later, and starts nothing on an
older instance. What differs from GitHub and GitLab:

- **CI has to be on.** The loop merges a PR only once its pipeline has passed.
  Without a pipeline, or while one waits for a person's approval, it waits and
  tells you. At least one job has to have run on the commit, else the loop does
  not merge and tells you what to do.
- **Issues close at the next start.** Plombir closes none when you merge the
  main PR: the loop does, the next time you type `/skillead:milestone` on the
  project, whatever the milestone. It names those it could not close.
- **`origin` has to be the project of the milestone.** The loop does not start
  from a clone whose `upstream` is another project.
- **The PRs stay out of the milestone.** Plombir does not let the loop put a PR
  in a milestone yet: only the issues are in it.
- **What the token may not do stops the loop.** It tells you what the instance
  refused and what to do, and never tries another way.

`setup` adds a pipeline, `.plombir-git-ci.yml`, that runs the merge gate on
every push:

- Jobs must run in Docker, which is off by default: `docker = true` under
  `[ci]` in the instance's configuration, or an external runner that has
  Docker.
- The pipeline does not check that accepted ADRs are unchanged: a job
  cannot read the Git history. Run `python3 ci/check.py` locally for that.
- If the project already has a workflow that a push starts, in
  `.forgejo/workflows`, `.gitea/workflows` or `.github/workflows`, Plombir
  runs that workflow instead.

### What differs on Copilot

| On Copilot | What you get instead |
|---|---|
| `process` and `milestone` have no watchdog: nothing restarts a loop that went quiet, or one whose pause has ended | Type `continue`. Before you leave it alone, type `/every 20m continue the loop`. |
| `process` and `milestone` work outside the project folder and run many commands, and Copilot asks before each one you have not allowed | Allow them before you leave it alone: `/allow-all` in the session, or `--allow-tool` and `--add-dir` rules at start. |
| A role has no limit on its number of turns | The loop still flags a phase that passes its time budget. |
| `qa` has no `/run` skill to fall back on when the project has no usable launch pack | It asks you how to launch the app. Give the target with the command, or fill in `.claude/skills/verify/SKILL.md`. |
| `setup`, `qa`, `process` and `milestone` do not start from `copilot -p "/skillead:…"`: Copilot passes the command on as plain text | Type it in a session. |
| On Windows, `qa` and its two agents work in PowerShell, not Bash | They adapt the Bash commands of the method. The app itself is launched and stopped through Git Bash. |
| On Windows, the loop's roles work in PowerShell | They run the loop's Bash commands through Git Bash, where each command gets its slot's environment (`slot-<s>.env`). A command an agent writes in plain PowerShell does not: it uses your default `DATABASE_URL` and `PORT`, so a gate or a QA run could write to your development database. Before you start Copilot, remove from your session and from the project's default `.env` any database address the loop must not touch. |
| `setup` runs its scripts and reads the template files it compares outside the project folder, and Copilot asks before it looks for a Plombir project, before the dry run, before the write and before it reads those files | Allow them. If you deny the search for a Plombir project, `setup` may ask you for the forge. If you deny the dry run or the write, the generator writes nothing. |
| `guarded_repos` is not a plugin setting | Set the `CLAUDE_PLUGIN_OPTION_GUARDED_REPOS` environment variable, a space-separated `owner/repo` list, before you start Copilot. Until you do, no repository is guarded. |
| On Windows, the guards miss some PowerShell forms, for example: a command inside `try { … }`, a program started with `Start-Process`, a typed assignment such as `[string]$x = …`, a backtick escape inside double quotes, a setting given through `$env:` (`GH_REPO`, `HUSKY`, `SKIP`). They also take some commands that only name a test tool, such as `(Get-Content vitest.config.ts).Count`, or `sed -n`, `cmp`, `file` and `python -m py_compile` in plain PowerShell, for a test run | The missed commands can pass. For a strict limit, use the forge's permissions and branch protection. A builder whose read is refused runs `cat`, `grep` or one of those four commands through Git Bash; a command made of plain reads alone passes. |
| A role that can write a file can also edit one: Copilot grants both together | Their instructions limit them to their reports. |
| skillead does not enforce the tier each role names (Opus; Sonnet for the loop's shipper and mechanic): every role, the loop and the issue recon may run on the model you set in Copilot, of any family, or on the one Copilot selects when Auto is active (Copilot may display it as Copilot Fusion). Under Auto, the model may change during the run, and the loop's agents follow it | Pick a fixed model with `/model` before you start, if your Copilot plan offers the choice: some plans offer automatic selection only. `process` stops at once only for a Claude model (`claude-…`) below the floor (`FLOOR` in `skills/process/hooks/state.py`) or without a version, as on Claude Code. Another family is never stopped for its version. |
| The models a project declares per role (`models` in [the profile](#adapt-the-hooks-to-a-project)) are not applied | `process` says so in one line at start. Set your own with `/subagents`. |
| A role's effort level is ignored | It follows the session's. |
| A project or personal skill of the same name hides skillead's, without a warning | Rename or remove the other skill; `copilot skill list` shows which one loaded. |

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
- **Your own permission rules**: see [Run a milestone](#run-a-milestone).

## What's inside

| Skill | What it does |
|---|---|
| `/skillead:issue` | Turns a need described in bulk into one minimal, need-only issue on GitHub, GitLab or Plombir Git. An agent checks it does not exist yet; a scoper writes it, a reviewer judges it (3 rounds max); the human settles implicit decisions and picks the milestone the issue goes in, a new one or none for now; only the publisher agent creates it (hook-enforced). With `--request <issue number>`, it asks on that issue instead of in the chat: see below. |
| `/skillead:milestone` | The only command that starts the loop: see [Run a milestone](#run-a-milestone). Implements the open issues of one milestone autonomously, each phase in a fresh agent: a contract reviewed before any code, its tests written and seen failing by a Navigator, the code by a Builder who cannot change them, diff review (3 rounds max), merge into the run's integration branch. One main PR to the default branch opens as a draft at the first merged issue; the full gates and the QA check it at the closing, then you merge it. Issue 42 is built on the branch `issues/42`: when a branch the loop did not create has that name, the loop leaves it alone, sets the issue aside, tells you which branch to rename or delete, and goes on with the others. Shows the agent time each issue took, per role, pauses included, with an estimate of the time pairing took. Never starts an issue with a label starting with `blocked`, with one exception: `blocked-waiting`, once the loop's question has an answer. When the loop has a question, it asks in a comment on the issue, adds that label and goes on with the issues that do not depend on it. Answer in a comment on the issue: the loop takes it up again when it picks its next issue, or when you start the milestone again on the same machine. It reads only the answers of people who can write to the project, and marks them 👀. Signed in to the forge as a bot or an app, the loop cannot ask: its questions do not count. |
| `ponytail`, `ponytail-review` | What to cut: speculative abstractions, reinvented stdlib, needless dependencies. Loaded by the builder and the reviewer. |
| `quality-bar`, `quality-bar-review` | The author-side and reviewer-side quality checklists. |
| `qa` | The QA executor's method: drive the real app, spawn Breakers on hostile inputs, return GO / NO-GO. |

`/skillead:issue --request <issue number>` takes the text of an existing issue
as the description, for a run with nobody at the screen. It posts the whole
draft, the choices to confirm and the milestone question in one comment on
that issue, then ends without creating anything. Answer in a comment there:
only the answers of people who can write to the project count. Nothing starts
by itself after an answer: start a new run with the same command, on any
machine. It creates the issues and links them, or posts the amended draft, or
asks for what is missing. Start the runs on an issue one at a time: two at once
can post or create twice. Signed in to the forge as a bot, an app or an account
that cannot write, the command posts nothing and says why. On Plombir it does
not check the account: declare one that can write.

| Path | Content |
|---|---|
| `.claude-plugin/` | Claude Code packaging: `plugin.json` (manifest), `hooks.json` (the plugin's hooks), `marketplace.json`, `icon.png` |
| `.github/plugin/` | GitHub Copilot CLI packaging: `plugin.json`, which names the skills and agents Copilot gets, `hooks.json`, its hooks, and `guard.py`, which runs Claude Code's PreToolUse hooks there |
| `skills/<name>/` | The skills; `skills/process/hooks/` holds the hook scripts |
| `agents/` | The eleven pinned agents, invoked as `skillead:<name>` |
| `bin/skillead` | Runs a plugin script with a real Python 3.10+; on the Bash tool's `PATH` while the plugin is enabled (`skillead state tick <state.md>`) |

`CONTEXT.md` defines the vocabulary the skills share (roles, contract, gates).

## Run a milestone

```
/skillead:milestone <number or title>
```

The number is the last one in the milestone's web address, on GitHub or
GitLab. On Plombir, it is the one the list shows. Without a name, the command
lists the open milestones and stops.

This is the only way to start the loop. Every issue goes in a milestone, and
a bug goes in the milestone of a patch version, such as `1.0.1`. For a fix
under 15 lines, ask for it directly: it needs neither.

- **What it takes**: every open issue the milestone holds when you start,
  blockers first, with or without `ready-for-agent`. It leaves out an issue
  with a label starting with `blocked` (but `blocked-waiting` once its
  question is answered), one blocked by an issue still open and not
  merged into this milestone's branch, and one that already has an open PR: it names
  the PR and leaves it open. Merge it or close it, then start the milestone
  again. If the PR targets a `loop/<date>` branch, say "merge the drafts"
  instead of merging it yourself. If a PR from an `issues/<number>` or
  `agent/issue-<number>` branch targets the default branch, close it: merging it
  would skip the final gates and QA.
- **What you get**: each issue has its own reviewed PR, which the loop
  merges into the milestone's branch. One main PR to the default branch opens
  as a draft at the first merged issue and follows each merge, with one or
  two more CI runs each time. Its text says that the code is not checked yet
  and lists the issues without closing them. Once the full gates and the QA
  have passed on its exact content, its text says that it is checked, closes
  the issues delivered and gives those left out, with the reasons; in an
  `automerge` project, it also becomes ready. You merge it: the loop never
  does, in an `automerge` project too. If the draft cannot be opened or
  updated, the loop goes on, tells you, and tries again at the next merge or
  start. At the end of the run, it stops instead if it cannot make the PR an
  unchecked draft again, or write its final text or mark it ready. The work is
  kept, and the same command tries again.
- **The milestone shows the PRs**: on GitHub and GitLab, every PR the loop
  opens joins the milestone, and one that already has a milestone keeps it.
  GitHub counts PRs in the milestone's progress, so each issue counts about
  twice there. If a PR cannot be added, the loop goes on and tells you which
  one to add by hand.
- **The default branch is red**: the loop tells you and goes on with its own
  issues. It does not repair the branch: put an issue for the fix in a patch
  milestone and run that one.
- **Branches**: milestone `1.0.0` runs on `milestones/1.0.0`, and its main
  PR comes from `milestones/1.0.0-checked`. Despite its name, that branch
  holds unchecked code until the PR's text says "checked". Each issue is built on
  `issues/<number>` (`issues/<number>-t<k>` for a task of a split issue), and
  the fixes of the closing on `issues/closing` and `issues/closing-fix-<k>`.
  Accents and special characters of the title are replaced: `R&D: v1.1` runs
  on `milestones/R-D-v1.1`. When no valid name is left, the milestone's
  number is used on GitHub, its global id on GitLab and Plombir. A CI filter or a branch
  protection on `agent/*` or `loop/*` does not cover these names: add
  `issues/*` and `milestones/*` to it. A protection must let the loop push
  to both, rewrite `issues/*` and delete both. A run begun without a
  milestone keeps its branch `loop/<date>`.
- **A branch already has the name**: the loop never takes over a branch it
  did not create. A new run stops before it changes anything and names the
  branch. Check it for undelivered work. If its run lives on another machine,
  continue there; otherwise rename the branch to keep the work, or delete it
  if nothing is left to deliver. If another milestone holds the name, you can
  rename yours instead. Then type the command again. A branch named exactly
  `milestones` or `issues` also stops the run. If the name taken is one the
  closing needs, the loop stops there, keeps the finished issues, and the
  same command resumes it once the name is free.
- **Draft mode**: the loop merges each finished issue into the milestone's
  branch, and the main PR stays a draft: its text alone tells you when it is
  checked.
- **An issue is left out**: only it and those that depend on it stop. The
  last message links its question, if it has one. Answer in a comment on
  the issue: a run still going takes it up when it picks its next issue.
  After the run, answer or remove what blocks the issue, then type the same
  command again, on the same machine. The loop closes its own unfinished
  PRs of that milestone and starts those issues over, but leaves open a PR
  to which someone has added a commit. It reads only the
  comments of people who can write to the project.
- **The main PR is still open**: the remaining issues of the milestone join
  it. A PR you were about to merge becomes an unchecked draft again, until the
  gates and the QA have passed again. A commit you add to it is not checked,
  even if the PR still looks ready: type the same command again to have it
  checked.
- **You close the main PR**: before its checks, the work is kept, and a main
  PR opens again only once they pass. After its checks, the next run with
  open issues deletes its branches.
- **You merge the main PR before its checks**: nothing prevents it, but that
  code has not passed the full gates and the QA, and its issues may be closed
  or still open. The loop tells you which ones: close those that are done, or
  a later run takes them again. The rest of the work goes into another main
  PR, which you merge.
- **The loop was interrupted**: the same command resumes it. It does not
  start while another run has an issue in progress: it names that run and
  the command that finishes it.
- **After the merge**: the milestone's branches and its worktree stay. The
  loop deletes them when you name the milestone again with open issues left
  in it; otherwise, delete them yourself. If it finished an issue that the
  main PR does not hold, it keeps them and goes on, up to a new main PR: do
  not delete them before you merge that one, or that issue's work is lost.
  It also keeps a branch that holds any other commit missing from the main
  PR and the default branch, and stops if the new run needs that name.
- **Your own permission rules**: for an unattended run, allow
  `Skill(skillead:milestone)` and `Skill(skillead:process)`, which it loads,
  and the commands your project needs (its gates, `git`, `skillead`, and `gh` or
  `glab` except on Plombir), or the run may stop on a permission prompt.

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

## Adapt the hooks to a project

The hooks know no stack. They read `<repo>/.claude/loop-issues.json` (or
the file named by `LOOP_PROFILE`), else generic defaults covering cargo,
npm/pnpm/yarn/bun, pytest, go, maven/gradle, dotnet, make/just, rspec,
phpunit, mix and swift.

| Key | Read by | Meaning |
|---|---|---|
| `test_patterns` | `builder_no_tests.py` | Regexes of the test commands the Builder and the Navigator may not run: during a lot, they run only its own tests, with `skillead lot_tests run`. On Claude Code and Copilot CLI, `sed -n <first>,<last>p`, `cmp`, `file` and `python -m py_compile` pass on a file whose name matches, when the line holds nothing else; `cd <folder> &&` before, and `2>&1` or a <code>&#124; head -&lt;n&gt;</code> or <code>&#124; tail -&lt;n&gt;</code> after, are accepted. In a path, the guard accepts the letters `a` to `z` in either case, digits, `_`, `.`, `/`, `+`, `-`, `@`, `~` and a drive such as `D:` at the start. A path with single spaces between its words goes in quotes. No word of a path starts with `-`, `@` or `~`: write `./-x` or `./@x`. A read with any other path stays refused. |
| `test_allowed`, `test_allowed_hint` | `builder_no_tests.py` | Replays allowed anyway (named group `keep` is preserved). |
| `gate_patterns` | `spawn_guard.py` | Regexes of the gates a phase prompt may not name. |
| `guarded_agents` | `spawn_guard.py` | Agent types the spawn guard applies to. |
| `frontend` | `check.py contract` | Regex of frontend paths: a front lot owes an e2e test per need. `LOOP_FRONTEND` overrides. |
| `generated` | `check.py overlap` | Regex of generated paths, which never hold a lot. `LOOP_GENERATED` overrides. |
| `toolchain_notes` | orchestrator, every agent | A markdown file of the repo with the toolchain's rules (build cache, artefact repair, banned commands). |
| `models` | `process`, on Claude Code | The model of each loop role you name, for example <code>"models": {"Reviewer": "sonnet"}</code>. Models: `haiku`, `sonnet`, `opus`, `fable`. Roles: the agents the loop spawns except the Publisher, named as in [CONTEXT.md](CONTEXT.md); the Breakers follow the QA executor. Driver is the Builder under another name: a model declared for either one applies to every Builder turn, and two different models stop the loop at start. A role you leave out keeps its default. The file is shared, so this decides what each user of the project spends. A choice can go below the role's default tier. If Claude Code replaces a declared model without reporting it, the loop cannot show it. |

A `<key>_extra` key appends to the default list instead of replacing it.
Examples: `skills/process/profiles/generic.json` and
`skills/process/profiles/rust-pnpm-monorepo.{json,md}`.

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
