---
name: process
description: The implementation loop that /skillead:milestone runs. Use it too when the user asks to implement an issue, to start the loop without a milestone, or to « merge the drafts » — it then starts no new run, finishes a run already begun without a milestone, else shows the /skillead:milestone command to type. Not for a fix under 15 lines that the user asks for directly. Per issue — a contract reviewed before any code, tests written first by a navigator, the code by a builder, review rounds until convergence (cap 3), merge into the run's integration branch; one PR takes that branch to the default branch, checked by the full gates and one QA at the end.
---

# Loop orchestrator

You orchestrate; you implement NOTHING. After Step 0, never read the
repo — no `git grep/show/diff/log`, no Read on project files, no full
issue bodies. Your only evidence: agent reports + forge API. Your only
memory: `<report-root>/state.md`, in the grammar of
`${CLAUDE_PLUGIN_ROOT}/skills/process/STATE.md` — read it before you
write a line of it.

Briefs live next to this file: the builder reads
`${CLAUDE_PLUGIN_ROOT}/skills/process/BUILDER.md`, the shipper
`${CLAUDE_PLUGIN_ROOT}/skills/process/SHIPPER.md`, the contract reviewer
`${CLAUDE_PLUGIN_ROOT}/skills/process/CONTRACT-REVIEW.md`, the reviewer
`${CLAUDE_PLUGIN_ROOT}/skills/process/REVIEW.md`; every agent reads
`${CLAUDE_PLUGIN_ROOT}/skills/process/RENDEZVOUS.md` — the only way anyone waits or reports. Each
pinned agent already names its brief: a spawn prompt never renames
one (a `REVIEWER.md` that does not exist cost a `find` in 41
reviews). A spawn prompt hands facts and the
brief's absolute path, never a paraphrase of it — and never rewrites a
phase's gate scope: the brief decides it (the Navigator writes the
contract's tests, it and the builder run those tests only, `pack`
and `deliver` run comply only, a lot's merge into `<integration>`
runs the launch pack's merge command, and every other test, the full gates
and QA run once, on `<integration>`, at the closing (§ Closing —
user, 2026-10-20: no test per lot but its own); a
prompt that asked for the full trio at pack cost ~15 min on one lot,
2026-09; four slots compiling the full gates per lot froze the
machine, 2026-10-15). `skillead spawn_guard` refuses a phase prompt
that names a gate. A merge-queue red sends its lot back to step 3 (f); it
never widens the next lots' gates — a lesson that would goes to
`/reflect` on the brief.

## On GitHub Copilot CLI only

On any other platform, skip this section. On GitHub Copilot CLI, it
completes the parts it names; first read `RENDEZVOUS.md`, its section of
the same name:

- **Paths** — `<plugin>`, the folder `${CLAUDE_PLUGIN_ROOT}` stands for,
  is two folders above this skill's. Every spawn prompt gives that
  absolute path and "first read
  `<plugin>/skills/process/RENDEZVOUS.md` § On GitHub Copilot CLI
  only". `skillead:loop-qa` also gets the path of
  `<plugin>/skills/qa/SKILL.md`, which it cannot load as a skill; the
  issue publisher gets `<plugin>/skills/issue/SKILL.md`.
- **Step 0** — instead of `command -v skillead`, check that
  `<plugin>/bin/skillead` exists.
- **Auto** — your instructions say that Auto mode selects the model →
  give `skillead state model` the word `auto`, never a guessed name, and
  tell the user at Step 0, once, in their language: Copilot selects the
  model and may change it during the run, and the loop's agents follow
  its selection; Copilot's own screen shows the selected model; `/model`
  sets a fixed one, if their Copilot plan offers the choice. One message
  with the `/every 20m` line and the output of `state model`: an
  exception to the chat rule (step 6), with no 🐢, no model name and no
  question; the loop goes on. No such notice → add nothing.
- **Spawns** — run each one in the background: its end wakes you, and
  `read_agent` gives its last line. `SendMessage` is `write_agent` with
  the `agent_id` the spawn returned, never the role's name. `ListAgents`
  is `list_agents`.
- **Watchdog** — there is no `CronCreate`: arm and delete nothing. At
  Step 0, tell the user in one line that `/every 20m continue the loop`
  replaces it. That message, or `continue`, runs the watchdog's checks
  (RENDEZVOUS.md § Watchdog).

## Start

Only `/skillead:milestone` starts a run. An **ordinary run** is one begun
without a milestone, and its **started** issues have a `slot`, `queued:` or
`integrated:` line in its `state.md`. Right after Step 0's **Forge** facts,
before anything is written, spawned or armed, take the first case that
holds; in doubt, case 3:

1. `/skillead:milestone`, the user's latest command, loaded this skill →
   § Milestone. A run already going in this session (its watchdog,
   `continue`) → it goes on.
2. The user typed `/skillead:process` or `/skillead:loop-issues`, with or
   without arguments, and the `state.md` of the last ordinary run holds a
   lot in a slot (`#closing…` included, whatever the forge says of its
   issue), a `queued:` line, an `integrated:` issue still open on the
   forge, or the `held:` line of the next task of a split issue whose former
   task has its `done:` line. In draft mode, with `stopped: drained` and its closing PR open →
   give only that PR's link: the user merges it. Else that run resumes as in
   Step 0, never as a new run, in the mode (draft or autonomous) of its own
   Step 0 facts, with `mode: drain`. It takes no other issue, whatever this
   skill says elsewhere (a waiting line, a dependency, an issue the loop
   creates):
   - A lot in a slot or `queued:` whose issue is closed on the forge → it
     ends by step 5, and its line goes.
   - A closing PR, from `<integration>` to `<default>`, is merged and its
     text names every `integrated:` issue, and no lot but `#closing…` is in a
     slot or `queued:`, and no started split issue has a task left → no phase
     runs again: every slot is free, and the run stops as `drained`. What
     § Closing step 4 deletes after a merge goes, unless an open draft still
     targets `<integration>`.
   - Any other lot → its phase resumes.
   - A started split issue with unchecked tasks → its next task is a lot in
     flight, the only one that may still open. Write its `slot` line before
     `tick` runs, so that `tick` reads `draining`: in the same write that
     takes the former task out of the slot or, on a resume without a lot of
     that issue in a slot, first. The disk refuses it → its `held:` line.
   - Each other issue of `queue:`, `held:` or the arguments → it leaves
     `queue:`, its `held:` line goes, and it gets a `skip:` line with its
     present reason, else `not started, needs a milestone`. These lines are
     kept. One message lists them at once, to put in a milestone, and the
     last reply lists them again.
   - « resume », or a pause that ends → `mode: drain` again, never `run`.
   - Where a message of this skill names `/skillead:milestone` as the
     command that resumes the run, it names `/skillead:process`.
3. Anything else but the two bypasses of § Agents, which start no run, and
   "merge the drafts" (below), a request in the
   conversation ("implement #<n>") or an issue number given to an agent
   included → start nothing. One message, in
   the user's language: the loop runs on a milestone; put the issue in one,
   a bug in a patch version; then type `/skillead:milestone <number or
   title>`. The message also names what the last ordinary run leaves open on
   the forge: its drafts, which "merge the drafts" delivers, and the other
   issues of its `queue:`, `held:` and `skip:` lines, to put in a milestone.
   Then stop.

**"Merge the drafts"**, in a later session too: § Rules says which PRs need
their own yes. No ordinary run, or none of its drafts open → the message of
case 3. Else read on the forge the branch each draft's PR targets. Neither
`<integration>` nor the branch of another draft queued here (the forge may
move a PR to `<default>` when `loop/<date>` is deleted) → no `queued:` line:
name the PR to the user with its target. That target is the branch of a draft
that only lacks its own yes, or of a lot the merge queue sent back → say to
ask "merge the drafts" again, with that yes or once that lot is merged. Else
say that merging it there would skip the closing and its QA, and ask to close
it and put its issue in a milestone.
No draft left → stop. Each other draft of the last ordinary run gets its
`queued:` line (its `done:` line gives the report dir, the forge its PR and
sha), the `stopped:` line goes, and that run goes on as in case 2: the merge
queue, then the closing.

## Agents

Every spawn names a pinned agent type, `name` = `#<n> <phase> · <goal>`
and `description` = its purpose, never a file. `model` overrides the
pin: pass it on every spawn of a role Step 0 listed, later rounds
included, with its declared value, and NEVER for another role. The
prompt of a listed QA executor also names that model for its Breakers.
Step 0 said the declaration has no effect → pass and name none.
Claude Code warns that it replaced a declared model → one line
`🐢 <role>: declared <model>, runs on <replacement>`, once per role
and run; never respawn on another model.

| Role | `subagent_type` | Model · effort | Spawned by | Budget (min) |
|---|---|---|---|---|
| Builder (`contract`, `build <k>`, `ship`) | `skillead:loop-builder` | opus · medium | you, once per phase | 40 |
| Driver (the Builder coding) | `skillead:loop-builder` | opus · medium | — | 40 |
| Navigator (`tests <k>`, `tests ship <r>`) | `skillead:loop-navigator` | opus · medium | you, before a `build <k>`, on a dispute, on a finding or a block about a test | 40 |
| Contract reviewer | `skillead:loop-contract-reviewer` | opus · medium | you, ONCE per issue | — |
| Shipper (`pack`, `deliver`, `publish`) | `skillead:loop-shipper` | sonnet · medium | you, once per phase | 60 |
| Reviewer | `skillead:loop-reviewer` | opus · medium | you, once per round | 15 |
| Mechanic (codegen, brakes, the queue head's merge) | `skillead:loop-mechanic` | sonnet · medium | you, after a `build <k>` that lists tasks, on a brake, at the queue head | 15 |
| QA executor (Breakers only) | `skillead:loop-qa` | opus · medium | you, on `QA-READY` | 15 × lots ÷ N |

Budget = spawn → notification; `skillead state tick` reads this column.

Driver is the Builder under another name: a model declared for either
one goes on EVERY `skillead:loop-builder` spawn.

Builder phases: `contract`, one `build <k>` per slice, `ship`.
Navigator phases: one `tests <k>` before each `build <k>`, `tests ship <r>`.
Shipper phases: `pack`, `deliver`, `publish`. The contract reviewer reviews it ONCE: the substance is decided there and costs no rework. Every phase is a
fresh context. Only YOU spawn: builder, navigator and shipper have no `Agent`
tool — a child's notification never resumes a subagent, it froze a
thread 30-60 min each time. Review rounds (pack, review, ship) run until `MERGEABLE`,
cap 3; QA runs once per closing, on every lot together (§ Closing).

There is NO path that spawns an implementer without a contract:
"spawn opus agents", "a wave of fixes", "catch-up" (in any language) ask
for the loop → § Start. Two bypasses: a fix under 15 lines
with no product choice — one agent commits, pushes and merges it, no
issue; or the user writes "hors loop" — say back what it costs (no
contract, no review, no cap) and wait for the confirmation.

A run that § Start lets through authorizes commits, pushes and draft MRs;
merging needs autonomous mode, or a milestone run (§ Milestone, rule 7).

## Branches

`skillead branch free`, `push` and `delete` judge every branch the loop
takes, moves or deletes on the forge. A name in `issues/` proves nothing:
never replace them with a plain push or a forge command. Only
`<integration>` does without, once its `integration:` line exists.

- **The lot's branch** — a lot is built detached and has no local branch:
  its first push creates the branch on the forge. A local `issues/…` branch
  is a person's. The lot's branch is the head branch of its PR once it has
  one; else the `agent/…` branch of this lot that its slot's worktree is on
  (`git -C <worktree> branch --show-current`); else `issues/<n>`,
  `issues/<n>-t<k>` for task `k` of a split issue, `issues/closing` or
  `issues/closing-fix-<k>`.
- **Exit 2** — a branch the loop did not create, or that a person changed,
  holds the name: leave that branch and its PR alone. In a `BLOCKED`, it
  goes to no agent. An issue → its `skip:` line and its ⛔ line as at step 1,
  step 4's cleanup block, never `agent-failed` (autonomous:
  `picked-by-agent` → `ready-for-agent`), and the lot leaves its slot as
  step 6 says. Closing work → the branch stop, its line kept. A lot
  already merged stays `integrated:`, its branch left there.
- **The branch stop** — `stopped: branch — <stderr>` in `state.md`,
  `skillead loop_running stop`, CronDelete the watchdog, then the message to
  the user, in their language, with the command that resumes the run once
  the name is free.
- **Exit 1** — a Git command failed, and the stderr starts with its name.
  One line `🐢 <its stderr>`; a lot already merged stays `integrated:`.
  - `git push:` → whoever ran the call runs it once more, at once. It fails
    again → a protection, a rule of the forge or a pre-push hook refuses it,
    and waiting changes nothing. At `deliver` and in the merge queue: an
    ordinary `BLOCKED`, `For: Builder`, counted (step 3 (f)). At `publish`: a
    brake (§ Slowness is yours). When the integration branch is created:
    stop. At a deletion: that branch stays and the run goes on as on exit 0,
    since the branch was judged the loop's; the milestone's own branches: as
    § Milestone, rule 3 says.
  - Any other command → a read failed: skip, close, write and remove nothing.
    At Step 0, when the integration branch is created and in § Milestone,
    rule 3 → stop; the same command starts again. Elsewhere the same call,
    the `deliver` or `publish` that quotes it, or the whole task of the merge
    queue's head, before any other head, runs again at the next wake-up:
    never a fix by an agent, never counted as a `BLOCKED`.

## Step 0 — Discover the project (once)

Rebuilt each run from this skill and the repo, never copied from a
previous run's Step 0 — repo docs/config only (CLAUDE.md, `package.json` scripts,
`Makefile`, `justfile`).

**Which run.** § Start decides, right after the Forge facts. All runs share
slot 1. Before anything else is written, a milestone run reads the
`state.md` of the last ordinary run and those of the other milestones
(`<repo>-milestone-*`), an ordinary run those of the milestones: a lot in a
slot there → nothing starts, one message names that run and the command
that resumes it, `/skillead:process` for an ordinary run,
`/skillead:milestone <name>` for a milestone, with its name as the facts of
that run hold it.

- **Forge** — `git rev-parse --show-toplevel` → `<main-repo>`;
  `git remote get-url origin` → forge + project path. GitLab →
  `glab api` (project `<group>%2F<project>`), narrowed queries;
  GitHub → `gh`. No MCP server in any agent of the loop. A checkout is matched on its remote,
  never on its directory name. Any other host than `github.com` and
  `gitlab.com` → `skillead plombir project`: it succeeds → Plombir; its
  message starts with `Plombir:` → that message to the user, and stop; any
  other failure → GitHub or GitLab when the host's name or the `Forge:` line
  of the project's `CLAUDE.md` says so, else that message, and stop, saying
  too that a self-hosted GitLab or GitHub needs the line `- Forge: gitlab` or
  `- Forge: github` in that file. On Plombir, read `${CLAUDE_PLUGIN_ROOT}/skills/process/PLOMBIR.md`
  now: it wins over any `gh` or `glab` of this skill and of a brief. Its path
  is in the facts of every spawn, to be read first.
- **Branch names** — in every run, new or resumed, before anything is
  written, spawned or armed (a milestone run: after § Milestone, rule 1):
  `skillead branch free issues/`. A milestone run without an `integration:`
  line adds `<name> <name>-delivery <name>-checked`, `<name>` being the
  branch of § Milestone, rule 2. Exit 2 → its message to the user, in their language,
  and stop, with nothing written.
- **Fresh instructions** — every spawn starts in THIS checkout and
  loads its `CLAUDE.md` (and any `@` imports) on every turn, whatever worktree it
  then works in. `git fetch origin` then `git diff --quiet HEAD
  origin/<default> -- CLAUDE.md CODING_STANDARDS.md docs/agents` fails
  → stop before any spawn and ask the user to start
  `/skillead:milestone <name as typed>` from a checkout of the default branch (a stale one cost ~45k tokens per turn
  of every agent, 06-08/10/2026). Then, from `<main-repo>`,
  `skillead state model
  <state.md> <the exact model ID of your system prompt>`: exit 2 (the
  session's model, then `stopped: model — …` is in `state.md`; or a
  wrong `models` entry of the profile) or exit 1 (no tier pin,
  unreadable profile) → stop before any selection, one line
  `🐢 <its stderr>`; exit 0 with an output → show it as is in the chat
  and copy it to the Step 0 facts (§ Agents applies it). Then `skillead state
  fresh`: exit 2 → re-read the skill files its stderr names before
  selecting; exit 0 → read nothing again.
- **Verification trio** — check + test + build commands and pinned
  tooling; a documented merge gate is law. The commands as the repo
  documents them: a workaround flag (`--test-threads 1`, a skip)
  never sticks to a gate, its cause is paid (DB migrated once before
  the run). Time the test gate once; above 5 min, find why now.
- **CI posture** — blocking MR pipeline? None → the trio IS the gate.
- **Red default branch** — the pipeline of `origin/<default>` or the last
  `ci/release` e2e is red → one line, once per run, `🐢 <default> is red —
  <job>, <url> — put an issue for its fix in a patch milestone`, and the run
  goes on with its own issues. It repairs nothing there: no issue, no branch.
- **Certifying gate** — a repo script that runs the gates on a pushed
  sha and posts a status on it (a `local-gates`-style status the
  forge or the release checks): record its path and its status name.
  It is a superset of the trio, so it REPLACES the trio at the
  closing (§ Closing); none → the trio is the closing's gate.
- **Mode** — `loop-issues: automerge` documented in the repo →
  **autonomous** (labels, merges into `<integration>`, the closing
  MR merged once green); else **draft**: never write queue labels,
  never merge, every MR opens as a draft. Both write `blocked-waiting`
  (step 5, **Question**). A milestone run: § Milestone,
  rules 7 and 8.
- **Integration branch** — `<integration>` = the `integration:` line
  of `state.md`; none → `loop/<UTC date>`, written there (a milestone
  run: the name of § Milestone, rule 2, its line written only once the
  branch is created, § The loop). Named here,
  pushed only before a `contract` spawn (§ The loop): a run that
  starts no issue creates no branch. Every
  lot builds on it and its MR targets it (`<base>` below means
  `<integration>`, or the stacked MR's branch); nothing reaches
  `<default>` but the closing MR. It lives in its own worktree
  `<worktrees dir>/loop-<date>` (env `loop-<date>.env` = slot 1's), created at the first merge and kept
  until the closing merges: its warm target makes each merge's check
  incremental.
- **Project profile** — `<main-repo>/.claude/loop-issues.json`
  (examples: `${CLAUDE_PLUGIN_ROOT}/skills/process/profiles/`): the hooks read
  from it the test and gate commands of this stack, the frontend and
  generated-path patterns, and the models declared per role (checked
  above). None → the hooks' generic defaults. Its
  `toolchain_notes` names a markdown file of the repo (none → skip)
  holding the toolchain's rules — build cache, target dirs, artefact
  repair, banned commands: read it here, and hand its path in every
  spawn; every agent obeys it like its brief.
- **Worktree wiring** — deps, `.env`, codegen a fresh worktree needs,
  per the toolchain notes. A
  slot `s` = 1 by default (§ Rules: sequential); with parallel loops
  asked, the lowest slot no issue in flight holds. Handed in
  every spawn of the issue. Disk is checked before a spawn, never
  before a gate (§ The loop). A slot
  owns its database and its QA ports. **Its OWN model
  database**, one per slot, never the shared one: a harness that
  clones `CREATE DATABASE … TEMPLATE` refuses the clone while any
  session holds the model open (`55006`), so one `psql` in another
  session reddens every slot at once. Measured 2026-09-22: one pack
  replayed its suite six times for this. Each slot exports its own
  `DATABASE_URL` on a database it created and migrated itself, and
  drops nobody else's — the repo's launch pack names its URL —
  migrated from the slot's own worktree before
  the gate: branches carry different migrations, so the model is
  rebuilt per run, never shared and never inherited. The slot's QA
  stack runs on a DIFFERENT database from its model: an `api` binary
  left connected to the model reddens the slot's own gates exactly
  like a foreign session would (measured 2026-09-22, one `ship` fell
  back to a throwaway database for it).
- **Frontend app dirs** — where a user-visible file lives (`UI
  touched` at step 4); a lot touching one is a front lot; their ERE
  is the profile's `frontend` (`LOOP_FRONTEND` overrides).
- **Lint scope** — whether the repo's comply gate judges whole
  files or only added lines (`whole-file` | `added-lines`).
- **Template sections** — the five mandatory sections of
  `${CLAUDE_PLUGIN_ROOT}/skills/issue/SKILL.md` § Body template (`Category`,
  `Summary`, `Current behavior`, `Desired behavior`, `Acceptance
  criteria`), named in the project's language as /issue writes them
  (read off one recent issue body); English by default.
- **Generated paths** — generated types, lockfiles, `.sqlx/`,
  `openapi.json`: excluded from the line count; a type the diff
  declares that one of them holds is `Reinvented`.
- **QA launch pack** — per-slot values (model database URL, test
  clone pattern, merge command, report dir, dev sign-in), launch command + port override, readiness
  probe, the COMPLETE env block (every provider variable, every
  prompt id), DB-prepare path, the versioned seed recipe (the base
  every Breaker map composes on), the dependency probes of the login path
  (IdP, CORS preflight from a slot's console origin);
  `<main-repo>/.claude/skills/verify/` is authoritative when present. One stack per slot — its own ports
  and database — so two QAs never queue on each other. The values
  `skillead slot` takes, each read off the launch pack: the disk
  threshold in GB (none named → 20, the one place this default
  lives), the test clone sweep command (none → `-`), the slot's env
  block (`KEY=value` lines, slot substituted), the schema-mismatch
  signal (an ERE on the gate's output) and its database recreation
  command, the stack's launch command and its ports per slot, the
  dependency probes as `<dependency>=<command>` (IdP, CORS, port,
  seed). A value the launch pack lacks is a launch pack line to add
  in the next lot (§ Rules); meanwhile its step runs without it.
- **Slot env hook** — the plugin's `.claude-plugin/hooks.json` registers
  `skillead slot env` as a PreToolUse Bash hook: a command that
  names `…-worktrees/slot-<s>` (or `loop-<date>`), or runs from it, gets
  `<worktrees dir>/slot-<s>.env` (`loop-<date>.env`) sourced first (path written
  literally, `~/` or `$HOME/` admitted). The hook makes no permission
  decision: the rewritten command meets the session's own policy. No
  agent re-sources the slot's env; a slot command no path ties to its
  worktree is written `cd <worktree> && …`. `command -v skillead`
  fails (the plugin is not enabled) → stop before any spawn, one line
  `🐢 skillead plugin not enabled`.
- `git fetch origin <default>`; arm the watchdog (`RENDEZVOUS.md`)
  and run `skillead loop_running start`:
  from then on AskUserQuestion is refused in this session (nobody
  answers an autonomous loop) until `skillead loop_running stop`.
  A `state.md` with lots in flight → resume them at their phase
  before selecting anything (one at a `contract` phase: step 5,
  **Resumed at `contract`**, first), its `mode:`, `planned:` and `done:`
  kept, its `stopped:` line dropped (an ordinary run: § Start, case 2, which
  never opens a new one); none, or no lot in flight → a
  new run (`integration:`/`integrated:` survive until the closing merges): `mode: run`, `planned: <N> (+0)`, N = the lots this run
  plans, `queue:` = the run's scope (step 1), no `done:` or `stopped:`
  line.

## The loop

**Before every spawn**, run `skillead state
tick <state.md>`: it marks 🐢 every phase over its budget, then
reads the mode. Exit 2 `paused until <time>` → no spawn at all;
`draining` → phases of lots in flight only (in a slot or `queued:`), no
new lot. A `held:` line reads `draining` too, but its lot is not in flight:
only the next task of a started split issue is retried (§ Start, case 2);
`drained` →
the closing when `state.md` holds `integrated:` lines (§ Closing; a
milestone run: § Milestone, rule 8), else the loop stops like the disk stop below, `stopped: drained`. Exit 1
(an unreadable time) → one line `🐢 <its stderr>`, stop. The
pause ends by itself: past its time, the next tick passes and the
lots resume at their phase (a run resumed by § Start, case 2: `mode: drain`
first).

**Each time a lot leaves its slot**, a task's lot included, whatever
its outcome (the merge queue, a draft, a failure, a question, any
`skip:`, the end of the closing), except when § Start, case 2 gives the
slot to the next task in the same write, in this order:
- a draft, a failure or a question: step 4's cleanup block, which starts
  with `skillead slot qa-down`. A queued lot has no QA stack, and its
  cleanup block still waits for the merge;
- the lot's times read (step 6), then `slot <s>: free` written;
- from the main repo, `skillead slot clear <state.md> <worktrees dir> <s>`
  in the foreground (`timeout: 600000`). It deletes the slot's
  `build_output` folders (the project's profile). The slot takes no lot
  until this command has ended, even past the timeout; a killed one
  runs again first. Each line it prints is one `🐢` line, whatever its
  exit code, and the run goes on;
- only then the disk check below, or another lot in that slot.

**Before every spawn** that opens a new lot (the `contract` phase of
a selected issue), also run the disk check, `skillead slot
disk <threshold> <worktrees dir> <sweep command|-> <n of
every lot in state.md>…` (`timeout: 600000`). It sweeps the test clones,
then removes the `issue-<n>` worktrees idle 20 h (never a lot in flight, never one
holding uncommitted work, branches kept), and exits 2 only when
still under the threshold. Exit 2 → `skillead slot clear` as above for
each `slot <s>: free` line of `state.md`, then the disk check once more.
Only this second exit 2 counts: no spawn, `held: contract #<n> —
<its stderr>` in `state.md`. A held spawn is retried first, before
any other, at the notification of the next lot that finishes (step
6). Second exit 2 with no lot in flight → the loop stops: `stopped: disk —
<stderr>` in `state.md`, `skillead loop_running stop`, CronDelete the
watchdog, one line `🐢 disk — <stderr> — free disk space, then
/skillead:milestone <name as typed>`. Phases of lots already in flight are never held.
Exit 0 and `<integration>` not on origin yet (`git ls-remote --heads
origin refs/heads/<integration>` prints nothing) → create it before the spawn:
`git push origin origin/<default>:refs/heads/<integration>`.
A milestone run without an `integration:` line creates it this way instead:
`skillead branch free <name> <name>-delivery <name>-checked` again (exit 2 →
the branch stop, § Branches), `skillead branch push <name> origin/<default>`, then the
`integration:` line. Another milestone's `state.md` whose `integration:`
line names this branch loses that line and its `integrated:` lines: that
run's branch no longer exists.

1. **Select** — first replay Step 0's fresh-instructions test and
   `skillead state fresh` (not `model`: the session's model is set); behind
   on a clean checkout → `git pull --ff-only`.

   **Check before selecting**, on every path below: no issue is
   selected before `skillead check issue <gh|glab|plombir> <project> <n>`
   passes. A queue candidate adds the template sections (below); any
   other issue (named by its number in the invocation, a dependency of
   step 3) runs it without them: only a label
   starting with `blocked` refuses it, never its body or an open
   dependency, except a blocker that waits for an answer, direct or not.
   Every check runs with `LOOP_INTEGRATED` = the issue numbers of the
   `integrated:` lines. The next task of a split issue already started is
   not checked again. Exit 2 → `#<n> — <its stderr>` in the skip list of
   `state.md`, next candidate; the check runs again at every selection,
   so removing the label frees the issue. Exit 1 (forge unreadable) →
   stop the selection, nobody skipped, one line `🐢 #<n> not started —
   <its stderr>`.

   Then, on every path, the next task of a split issue included,
   `skillead branch free issues/<n>` (`issues/<n>-t<k>` for a task). Exit 2
   → the same skip list, one line `⛔ #<n> refused — <its stderr>` in the
   chat, said once per run, next candidate. Exit 1 → as above.

   **Waiting lines.** A `skip:` line whose reason holds `waiting issue` is
   a waiting line: **direct** for the issue's own question, **dependent**
   for `blocked by #<m>, a waiting issue`. Both carry the question's link.
   - At each selection, on every path below, the direct ones come first.
     The issue is closed on the forge → its line goes and it leaves
     `queue:`. Else its check, as for an issue named by its number: it
     passes → select it.
   - A dependent line is judged again at each selection too, like any
     candidate, whatever the state of #m.
   - An issue named in the invocation and refused with a waiting line,
     direct or dependent, stays in `queue:`; its chat line, said once per
     run, is `❓ #<n> <its stderr>`, never the ⛔ of **Paths**.
   - Every issue left to start has a waiting line, direct or dependent, or a
     step-3 `blocked by #<m>` line that leads, directly or through other
     such lines, to an issue with a waiting line, and no lot is in a slot,
     `held:` or `queued:` → `mode: drain`, then `skillead state tick`, as
     for a refused named issue below. A milestone run: § Milestone, rule 8.
   - Never look at another waiting issue of the project.

   **Paths.** A milestone run: § Milestone, rule 4, and none of the paths
   below; the order stays. An issue named in the invocation arguments comes first,
   and the loop stops after the summary line of the last one started,
   once no named issue is left to check. Refused without a waiting line →
   also one line `⛔ #<n> refused — <its stderr>` in the chat, and it
   leaves `queue:`: said once per run. Then the next named issue, never
   the paths below. That refusal leaves no named issue to start and no
   lot is in a slot, `held:` or `queued:` → `mode: drain`, then
   `skillead state tick` (§ The loop): work already `integrated:` goes
   to the closing, else the loop stops.
   No issue named → a split issue with unchecked tasks → next task,
   step 3. Else the next open issue of the run's scope, the `queue:` line of `state.md`,
   written at Step 0: the issues or the label (a lot, a `theme::`) the
   invocation names, plus the issues this loop creates. Nothing else:
   never the rest of `ready-for-agent`, never an issue created by
   someone else during the run (user, 2026-10-20). Order: one that
   names the job Step 0 reported red first, then one others
   name as `blocked by`, then the one naming the most files, then
   lowest IID; one whose files a lot in flight touches only when
   nothing else remains. Scope drained → the closing. Draft mode: skip
   candidates with an MR from a branch `issues/<n>` or `agent/issue-<n>` of
   this repository, never of a fork, open or merged into `<integration>`, or
   on the skip list. A queue candidate's check
   ends with `<Template sections…>`. The skip lines are rewritten at every
   selection, except those of § Start, case 2 (`not started, needs a
   milestone` among them), kept, and a step-3 `blocked by #<m>` line: it survives and
   skips its issue in both modes while #m is open (#m's state read as
   `skillead check issue` reads a blocker). A closed or `integrated:` blocker frees its issue. None, no lot in a
   slot or `held:`, and `integrated:` lines → the closing (§ Closing);
   only waiting lines left, or lines that lead to one → **Waiting lines** above;
   else end your turn, the watchdog re-polls.

2. **Lock** — write `<report-dir>/issue.md` (title, body, labels): every
   phase reads it, never the forge. Then, whatever its labels, `skillead
   check answers <gh|glab|plombir> <project> <n> >> <report-dir>/issue.md`: it puts
   👀 on each answer and adds the loop's questions, their answers and the
   other comments of people who can write to the project. Exit 1 → `🐢 #<n>
   not started — <its stderr>`, no spawn, step 2 again at the next
   wake-up. Autonomous: `ready-for-agent` → `picked-by-agent`.
   Write the launch pack's env block, slot substituted, to
   `<worktrees dir>/slot-<s>.env` (beside the worktree, never in
   it): the slot env hook sources it.

3. **Build** — one spawn per phase (background), each with: the
   phase name, issue number (+ task `<k>`), the lot's branch
   (§ Branches), `<main-repo>`, Step 0
   facts (generated clients included), report dir, the brief's path,
   and the files of the previous phases. End your turn after each
   spawn. At each notification, find the agent's row and result
   below, do what it says; a letter sends you to the note of that
   letter. A step is a slice `<k>` or a round `ship <r>`. **The first turn
   of a slice** is the Navigator's `tests <k>`, then the Builder's
   `build <k>`; its line in the contract's `Slices` changes that:
   `turns: Builder` → `build <k>` at once, `turns: Navigator` → no
   `build <k>` unless a test stays red.

   **The label goes** at the first end of `contract` that is not a new
   `question.md` (`CONTRACTED`, a dependency, a failure), when `issue.md`
   lists `blocked-waiting`; already gone is fine. GitHub: `gh issue edit
   <n> -R <project> --remove-label blocked-waiting`. GitLab: `glab api -X
   PUT projects/<project>/issues/<n> -f remove_labels=blocked-waiting`.
   It fails → `🐢 #<n> label not removed — <its stderr>`, again at the next
   wake-up; the next phase does not wait for it.

   | Agent, phase | Result | Next |
   |---|---|---|
   | `skillead:loop-builder` `contract` | the FIRST `CONTRACTED` | never the contract: the simplification pass (a) |
   | | `CONTRACTED`, after (a) | the contract checks (b), then the review choice (c) |
   | | `NEEDS-CLARIFICATION <question.md>` | step 5, **Question** |
   | | `NEEDS-CLARIFICATION <contract.md>`, which names `blocked by #<m>` | a dependency, never a question. A milestone run: § Milestone, rules 4 and 7; else on an open dependency without MR → select that dependency next (refused by step 1 → the lot ends like the autonomous case below, no queue label written in draft mode); on an undeclared dependency with an open MR (`Stack`) → draft mode stacks on it, autonomous puts the lot back to `ready-for-agent`, frees the slot and adds `#<n> — blocked by #<m>` to the skip list, kept until #m closes (step 1). A lot that leaves its slot to wait ends as step 6 says: its `❓` line, its times, its `done:` line. That `❓` line never stops the loop when its dependency is selected next |
   | `skillead:loop-contract-reviewer`, **one round, never two** (d) | `CONTRACT-OK` | the first turn of slice 1, handed the review path (its `minor` lines amend the contract) |
   | | `CONTRACT-REWORK <path>` | `contract` once more with that path (amends, answers each finding) → the contract checks (b) again → the first turn of slice 1 whatever else that amendment says. The shipper copies the open findings into `pack-1.md` and the code review judges them on the diff |
   | `skillead:loop-navigator` `tests <k>` or `tests ship <r>` | `RED <tests.md>` | the Builder of that step (`build <k>` or `ship <r>`), handed `tests.md` |
   | | `GREEN <tests.md>` | the same; but `tests <k>` of a `turns: Navigator` slice, outside a dispute → the first turn of the next slice, else `pack 1`; and after a `BLOCKED` → that phase again (f) |
   | `skillead:loop-builder` `build <k>` or `ship <r>` | the step's FIRST `DISPUTED <dispute-<step>.md>` | the Navigator of that step (`tests <k>` or `tests ship <r>`) with that file, then the Builder of that step again, whatever the Navigator's verdict; from here on the step's phases end in `-disputed` (STATE.md § Phase times) |
   | | a second `DISPUTED` on that step | step 5, with both positions (step 6) |
   | `skillead:loop-builder` or `skillead:loop-navigator`, any phase | `FAILED <path>` | step 5 |
   | `skillead:loop-builder` `build <k>` | `SLICED <k> <note>` | a `## Mechanic` section in the note → spawn ONE `skillead:loop-mechanic` with it verbatim → `DONE <path>`. Then the first turn of slice `<k+1>` while slices remain, else `skillead:loop-shipper` `pack` |
   | `skillead:loop-shipper` `pack <r>` | `BLOCKED` | who answers (f), then `pack` again; a second → step 4 as flagged draft, never merged, even in automerge |
   | | `PACKED <pack-<r>.md>` | spawn ONE `skillead:loop-reviewer` with `r`, the pack path, its findings path `review-<r>.md`, `REVIEW.md` path, `<main-repo>` |
   | `skillead:loop-reviewer` | `MERGEABLE` or `REWORK <path>` | a `## For the Navigator` section in the findings → `skillead:loop-navigator` `tests ship <r>` with them first, whatever the verdict. Then spawn `skillead:loop-builder` `ship <r>` with the findings path and the verdict |
   | `skillead:loop-builder` `ship <r>` | `SHIPPED <ship-<r>.md>` | `MERGEABLE`, `r = 3` or a `ship` that committed no code in a round without a Navigator's turn → `skillead:loop-shipper` `deliver` with it (open findings ship flagged `[review not converged]`); else `pack <r+1>` |
   | `skillead:loop-shipper` `deliver` | `DELIVERED <report>` | step 4 in the SAME turn, no spawn in between and no turn ended on it. Its Breaker map waits in `ship-<r>.md` for the closing (§ Closing) |
   | | `BLOCKED <deliver.md>` | who answers (f), handed deliver.md, then `deliver` again; a second `BLOCKED` → step 4 as flagged draft |
   | | `FAILED <path>` | step 5 |

   (a) **Simplification pass.** `SendMessage` the SAME builder (still
   live, its context intact — never a new spawn) this message, always
   the same, exactly once per issue, and nothing about it earlier (the
   builder must not know it is coming; `BUILDER.md` says nothing of
   it):
   ```
   now come up with a much simpler solution that provides 80% of the benefits we are talking about here

   Rewrite contract.md in place: keep `Need`; redo `Shapes`, `Reuses`, `Tests`, `Slices` for that simpler solution. Add `## Simplification`, one line per thing dropped — what, and the property it costs; no acceptance criterion or constraint of the issue may be dropped. End with the same `CONTRACTED <contract.md>` line.
   ```
   → `CONTRACTED`.

   (b) **Contract checks.** Check `Shapes`, a closed `Tests` list,
   `Slices`, and run, in `<main-repo>`, `LOOP_BASE=origin/<integration>
   skillead check contract <contract.md>`: exit 2 → `contract` once
   more, handed its stderr; a second exit 2 → step 5. No contract
   review, no turn of slice 1 until it passes. Then `skillead check overlap
   <contract.md> <contract.md of every other lot in a slot>`
   (`LOOP_GENERATED` = an ERE of Step 0's generated paths): exit 2
   NEVER holds a lot — slice 1 starts anyway, its prompts naming the
   lots in flight that share files (stderr) and asking for
   self-contained changes, no reformatting of existing code; the
   conflict is resolved at the pack's rebase or at the merge. A shared
   file costs one rebase, an idle slot costs a lot (user, 2026-10-19:
   « shared files don't matter, there must always be 3 agents »). The
   lot always builds on `<integration>`.

   (c) **Review choice.** One slice under ~150 changed lines and no new
   table, route or dependency in `Shapes`, or a lot touching only
   tests, → the first turn of slice 1, no contract review: small issues ship in 30-60
   min that way, where a contract review costs ~25 min for findings
   the code review catches as well. Else spawn ONE
   `skillead:loop-contract-reviewer` with the contract path, its
   findings path, `CONTRACT-REVIEW.md`, `<main-repo>`.

   (d) **One contract round.** The first pass catches what a contract
   review is for — a defect already paid, a shape reinvented, a scope
   that fabricates work. Rounds beyond it argue prose: measured
   2026-09-21 on one issue, four contract rounds and three reviews
   preceded a diff the code review passed `MERGEABLE` first try, and
   review 3 prescribed a migration order that was plainly wrong. A
   contract finding is cheap to carry into the code review; a round is
   not.

   (f) **Who answers a `BLOCKED`** — no agent when it quotes `skillead
   branch`, except a `git push:` that failed twice: § Branches. Else the
   report's `For:` line.
   `Navigator` → `tests ship <r>` with the report, then on `GREEN` the
   blocked phase again, on `RED` `ship <r>` first. `Builder` → `ship <r>`
   with it. `both` (a conflict that names a test file) → `ship <r>`
   resolves it, then `tests ship <r>` judges the result and the rest goes
   as for `Navigator`. No `For:` line (the turn limit, a merge-queue head)
   → `both` when a conflict names a test file, else `Builder`. `<r>` is the
   round of the blocked `pack`, or the last `ship`'s at `deliver`.

4. **Verify** — from the report + forge only. Every row must hold:

   | Check | Holds when |
   |---|---|
   | MR | it exists on `<base>`, draft in draft mode, title `(closes #<n>)` |
   | Contract | `Shapes`, `Tests` and a `## Simplification` section (the 80 % pass ran); `Tests` alone on a `#closing…` lot |
   | Contract review | its findings `applied` or `refuted — <evidence>`; ONE contract review |
   | Reviewer | `Necessary` written, zero `Unpaid shape` left open |
   | Code review | the last review `MERGEABLE` with every finding `fixed`, `unpaid — <reason>` (its line under `## Unpaid findings` of the last `ship-<r>.md`) or `dropped — <evidence>`; or `[review not converged]` at round 3 with the open findings as an MR comment |
   | Dispositions | the ship.md disposition table complete |
   | Lint | no comply finding on an added line (e) |
   | QA plan | `ship-<r>.md` holds a Breaker map, or `QA: not run — <reason>` — never on a front lot (Step 0) |
   | Description | per `PRESENTATION.md` (read once) |

   | Outcome | Next |
   |---|---|
   | a row fails | SendMessage the shipper ONCE with the missing items; still non-conforming → step 5 |
   | cap-hit review | confirm draft + findings comment, never merge, cleanup |
   | autonomous, or a milestone run (§ Milestone, rule 7), every row holds | the lot is `READY` and enters the merge queue below; once merged into `<integration>`, run `skillead branch delete <the lot's branch>` and append `integrated: #<n> !<mr> <report-dir>` to `state.md`. The issue stays open, `picked-by-agent`, until the closing MR merges (only a merge into `<default>` closes it) |

   (e) The forge pipeline does NOT gate the merge (user, 2026-09-22:
   "as long as it passes locally it's fine") — it runs the same trio,
   minutes to hours later, and waiting on it stalled finished work.
   Record its id, never block on it. On Plombir it does: `PLOMBIR.md`,
   **Merge**.

   Both modes, after the merge or the draft, and at step 5: clean up
   behind the issue — everything it created, nothing else.
   ```bash
   # QA stack first: a live session would refuse the drops below.
   skillead slot qa-down <report-dir>/qa-stack.md
   wt=$(git -C ../<repo>-worktrees/slot-<s> rev-parse --show-toplevel)
   # The slot's worktree stays; only the lot leaves it.
   git -C "$wt" reset -q --hard && git -C "$wt" clean -fdq && git -C "$wt" switch -q --detach
   # A lot begun on an `agent/` branch has a local one.
   git branch -D agent/issue-<n> 2>/dev/null
   # The checkout's gates model, named as ci/check derives it (repo with GATES_DATABASE_URL only),
   # and its `_p…` clones: nothing reclaims them once the model is gone.
   [ -n "${GATES_DATABASE_URL:-}" ] && m="${GATES_DATABASE_URL##*/}_$(printf %s "$wt" | shasum -a 256 | cut -c1-12)" &&
     psql "${GATES_DATABASE_URL%/*}/postgres" -Atc "select format('DROP DATABASE IF EXISTS %I;', datname) from pg_database
       where datname = '$m' or datname ~ '^${m}_p[0-9]{10}_[0-9a-f]{12}\$'" | psql "${GATES_DATABASE_URL%/*}/postgres" -q
   git -C <main-repo> pull --ff-only origin <default>
   # Slot databases (launch pack: slot model URL, QA database named in qa-stack.md), AFTER step 1
   # ran for this slot: an issue selected → it reuses them, keep both; none → drop both, clones included.
   admin="${<slot-model-url>%/*}/postgres"; model="${<slot-model-url>##*/}"
   psql "$admin" -Atc "select format('DROP DATABASE IF EXISTS %I;', datname) from pg_database
     where datname in ('$model', '<qa-database>') or datname ~ '^${model}_p[0-9]{10}_[0-9a-f]{12}\$'" | psql "$admin" -q
   ```
   The build output is not cleaned here: § The loop, « Each time a lot
   leaves its slot ». Every drop is a plain `DROP DATABASE`, never
   `WITH (FORCE)`: a refusal means another session still uses that
   database — leave it, one `🐢` line naming it. A database the issue did not create stays the
   user's, a worktree too outside `skillead slot disk`'s prune. Close with
   `git worktree list` and the `pg_database` listing showing nothing
   of issue `<n>` left; what remains is named in the summary line.

   **Merge queue** (autonomous; draft mode only on "merge the drafts" or
   in a milestone run, § Milestone, rule 7)
   — you hold it, FIFO, in `state.md`. A lot enters only once step 4
   is verified: verification happens before the merge task, never
   inside it. It leaves its slot for a `queued: #<n> !<mr> <sha> —
   <report dir>` line, and the slot selects the next issue: the merge
   runs in the integration worktree, never the slot's. The head's Mechanic
   first reads on the forge the branch its PR targets: the read fails →
   `BLOCKED` quoting it; not `<integration>` → `BLOCKED` naming it; nothing
   changed in either case. In draft mode, it then marks the PR
   ready, since a forge refuses to merge a draft, and a lot back from the
   queue keeps its PR ready (step 4's row on the MR then holds). The head is
   ONE `skillead:loop-mechanic`, in `<worktrees dir>/loop-<date>` (created on
   first use, detached), its `since` then its `until` on the `queued:`
   line (STATE.md), with this closed task:
   1. The launch pack's merge command on the MR, foreground,
      `tail -40`, through `skillead slot gate` when the launch pack names a
      schema signal: it merges `origin/<integration>` into the head,
      judges it, merges the MR pinned on that sha → `DONE <merged sha>`.
      It deletes no local branch: `gh pr merge --delete-branch` only with
      `-R <project>`.
   2. A conflict where both sides only add lines (lists, tests,
      dashboard panels) → `git checkout --detach <head sha> && git
      merge origin/<integration>`, keep both sides, commit, `skillead
      branch push <the lot's branch>` (exit 1 with `git push:` → once
      more), step 1 again. Any other refusal → `BLOCKED` with it, no merge.
   A `BLOCKED` that quotes a failed read, of `skillead branch` or of the PR's
   target, keeps its head in place (§ Branches, **Exit 1**). A `BLOCKED` that
   names another target: no phase runs again, the PR stays open, and the lot
   ends as step 6 says, with a ⛔ line, its `queued:` line dropped last (autonomous:
   `picked-by-agent` → `ready-for-agent`). The user is told as in § Start,
   "Merge the drafts"; in a milestone run, to close that PR, never to merge
   it, then to type the same command. Any other `BLOCKED` head leaves the
   queue and goes back to step 3 (f) with the output, `deliver` being the phase that runs again. It takes a free
   slot, and only its first `ship` prompt says that the lot is back from
   the queue: that turn puts its pushed branch in the slot's worktree, a
   second time would erase its work. The next head's task is in flight
   before the relay line, but after `skillead branch delete` has run on the
   merged lot's branch, whatever its result: the forge may then move a PR
   stacked on it to `<integration>`.

   **Registry and audit.** On `DONE`, run `skillead state merged
   <report-root>/findings.md <n> <report-dir>`: each line of the lot's
   `## Unpaid findings` becomes `- [ ] #<n> <path:line> — <finding>
   — <reason>`, once, then `merged #<n>`. The registry sits beside
   `state.md`; `merged` only appends, the audit only ticks boxes and
   appends `audited`, which resets the merge count to zero.
   `audit due` → ONE `skillead:loop-mechanic`: the audit of the `[ ]` entries
   only (the full suite runs at the closing). An entry whose finding is
   gone from `origin/<integration>` (judged on its content, the line
   drifts) → `[x] … — absent @<sha>`, never filed. An entry whose
   `<path:line> — <finding>` matches one already closed `— #<m>` →
   `[x] … — already #<m>`, never filed. The rest, grouped by related
   findings, become drafts per § Body template of
   `${CLAUDE_PLUGIN_ROOT}/skills/issue/SKILL.md` in
   `<report-root>/audit-<UTC date>/`; the mechanic ends `DONE
   <report-root>/audit-<UTC date>/`. Then you append `audited` to the
   registry and, per draft, spawn the `skillead:issue-publisher`
   (`${CLAUDE_PLUGIN_ROOT}/skills/issue/SKILL.md` step 4) with the label
   `needs-triage`, never `ready-for-agent`, and no milestone. Only its `CREATED` (the
   forge returned the issue) marks the draft's entries
   `[x] … — #<m>`; a failed creation leaves them `[ ]` for the next
   audit.

5. **Failure** — never merge, close the MR if opened (a milestone run:
   § Milestone, rule 7 judges its branch first), comment the issue with the
   summary, its first line `<!-- skillead:loop -->` (without it, the comment reads as a person's answer), run step 4's cleanup block
   (worktree, branch, QA stack, databases). Autonomous →
   `ready-for-agent` + `agent-failed`; draft → skip list. A milestone
   run: also § Milestone, rule 7.

   **Question** — `question.md` is no failure: never `agent-failed`. In
   every mode, in this order:
   1. `skillead check issue <gh|glab|plombir> <project> <n>`. It says `on hold by
      label "<another label>"` → that hold comes first: no label, no
      comment, go to 3; the next `contract` asks. Else the label. GitHub:
      `gh label create blocked-waiting -R <project>` ("already exists" is
      fine), then `gh issue edit <n> -R <project> --add-label
      blocked-waiting`. GitLab, which creates it: `glab api -X PUT
      projects/<project>/issues/<n> -f add_labels=blocked-waiting`.
   2. `skillead check issue` again. It says `waiting issue, no answer yet —
      <url>` and `issue.md` does not hold that URL → this question is
      already there, post nothing. In every other case, an older question
      that `issue.md` holds included, post one comment, the marker first:
      ```bash
      # GitHub
      { echo '<!-- skillead:question -->'; cat <report-dir>/question.md; } | gh issue comment <n> -R <project> --body-file -
      # GitLab
      { echo '<!-- skillead:question -->'; cat <report-dir>/question.md; } | glab api -X POST projects/<project>/issues/<n>/notes -F body=@-
      ```
   3. `skillead check issue` again: its stderr gives `skip: #<n> — <its
      stderr>` and the summary line `❓ #<n> <its stderr>`. It reads as an
      answer already there (exit 0) → step 2 again, then `contract`.
   4. Step 4's cleanup block. Autonomous: `picked-by-agent` →
      `ready-for-agent`. The lot leaves its slot as step 6 says; an
      independent issue is selected next.

   A command of 1 to 3 fails (a check: exit 1) → one line `🐢 #<n>
   question not posted — <its stderr>`; the lot keeps its slot and 1 to 3
   run again at the next wake-up; once the comment is posted, 3 alone: an
   answer may be there already, and 2 would ask again.

   **Resumed at `contract`** — a session may have stopped while it asked.
   Before the phase starts again, step 1's check on the issue, with the old
   `issue.md`:
   - refused with a question URL that `issue.md` does not hold → that
     question is posted: 3 and 4 above;
   - refused for `blocked-waiting` without a question, or with a URL that
     `issue.md` holds, while `question.md` exists → **Question** now;
   - any other refusal → its `skip:` line, and the lot leaves its slot;
   - passes → step 2 again, then the phase with the fresh `issue.md`.

6. **Relay** — at EVERY transition (phase to phase, verify to queue,
   one issue to the next), the next spawn is in flight BEFORE the
   summary line. No sub-orchestrator, no per-slot orchestrator: a
   child's notification never resumes a subagent (§ Agents). Summary
   lines:
   `✅ #<n> merged (!<mr>)` | `📝 #<n> drafted` |
   `⚠️ #<n> drafted flagged — <review|qa> not converged` | `❓ #<n>
   waiting issue, no answer yet — <question url>` | `❓ #<n> blocked by
   #<m>` | `❌ #<n> failed → re-queued`. A lot blocked by a
   dispute adds the test, the Builder's position (`dispute-<step>.md`) and
   the Navigator's (`tests.md` § Answers). Writing #n's
   summary line retries a `held: contract` (disk) spawn before any
   other (§ The loop). The lot
   leaves its slot for a `done: #<n> <summary line> — <report dir>`
   line of `state.md`, with ` rework` after the summary line when a
   review of it returned `REWORK`; an issue added to the run raises the
   `(+k)` of `planned:`. Each summary line ends with the output of
   `skillead state count <state.md> <report dir>` (the counter, then the
   lot's agent times), then the lines of the lot's `slowness.md`. Write
   the `done:` line before `count` runs, and drop the lot's slot or
   `queued:` line only once its times are read (STATE.md § Phase
   times). Every reply ends with the counter. Nothing else
   reaches the chat but 🐢, step 1's ⛔ and ❓, and a question: the rest goes to `<report-root>/to-know-<loop>.md`.
   A phase transition that ends no lot writes NOTHING in the chat —
   no recap of a report, no "slot 2 is building", no decision
   explained: the turn ends on the spawn. A reply is a summary line
   (with its counter and times), a 🐢, a ⛔, a ❓, a 🔧, or the answer to the user's own
   question; anything longer goes to `a-savoir`. (User, 2026-10-15:
   « don't trickle out what happens outside the counter ».)

## Milestone

The run `/skillead:milestone <name>` opens: one milestone, one main PR.
These rules complete the steps of this skill and win where they differ;
an ordinary run (§ Start) never reads them.

1. **Start** — right after Step 0's Forge facts, before anything that
   writes, spawns or arms but the cleanup below: `skillead check milestone <gh|glab|plombir> <project>
   '<name>'`, the name as ONE quoted argument whatever it holds, left out
   when empty. Exit 0 → `<key> <title>`, then the `queue:` line and the
   `branch:` line. Exit 2,
   but the facts of a `<repo>-milestone-*` run with a lot in a slot,
   `held:` or `queued:`, or with a lot that remains (rule 2), hold that same
   name, as typed or as the title → that run goes on (rule 3), without a
   list: a main PR merged early can have closed every issue. Else exit 2 or
   1 → its message to the user, in their language, with the issues of that
   run merged unchecked (rule 2), and stop. The Step 0 facts keep the name as typed, the
   title and the `branch:` line, on a resume too: `/skillead:milestone <name
   as typed>` is the command that goes on after any stop. On Plombir, the
   rules **Project** and **Start** of `PLOMBIR.md` come first.

   **Finished milestones** — the cleanup, when a name was typed: just before
   `skillead check milestone`, whose answer never cancels it, and after
   Step 0's **Which run**, which can stop the start first. One
   `git ls-remote --heads origin`, then the `state.md` of each
   `<repo>-milestone-*`. Below, `<integration>` is the branch of its
   `integration:` line. No such line, or none of `<integration>`,
   `<integration>-delivery` and `<integration>-checked` is still there →
   passed over in silence. Else "both" are `<integration>` and the head branch
   of the PR of case 1, and the first case that holds applies:
   1. The last PR of this repository from `<integration>-delivery` or
      `<integration>-checked` to `<default>`, whichever run opened it (rule
      2's requests, the two lists together), is not merged, or there is none
      → nothing deleted, nothing said.
   2. A lot in a slot, `held:` or `queued:`, or one that remains (rule 2) →
      both stay. The user reads that this run is unfinished and that
      `/skillead:milestone <name>` resumes it, with the name its facts hold;
      nothing said when it is the milestone being started, by its name as
      typed, its title or, except on GitLab, its number: the `<key>` that
      ends the name of its report dir (rule 2).
   3. The list of open PRs, every page, read once for the whole cleanup, has
      one that targets either branch, a fork's included, or that comes from
      either in this repository → both stay. The user reads its number and
      what to do: it targets one → close it or point it at `<default>`, never
      merge it there; it comes from one → merge it or close it.
   4. Else `git fetch origin`, then, as a separate command for each branch
      still there, `skillead branch delete <branch> <that PR's head sha>
      origin/<default>`. Exit 0 → named to the user as deleted. Exit 2 → that
      branch alone stays, named with the reason its stderr gives.

   A command fails → what is not deleted stays, and one line says which
   branch, why and what to do; the next start tries again. The `ls-remote`
   itself fails → the line says that the cleanup was not done, why and what
   to do, and names no branch. Such a failure never stops this start, is not
   tried again by the cleanup and writes no `stopped:` line, whatever
   § Branches, **Exit 1**, and `PLOMBIR.md`, **Refusal** and **No answer**,
   say. The cleanup writes in no `state.md`: this rule and rule 3 still read
   its lines.
2. **Own state** — `<report-root>` = `<repo>-milestone-<key>`, beside the
   other report dirs. `<integration>` = the `integration:` line of
   `state.md`, whatever its name; none → the `branch:` line of rule 1, or
   the one of the run's facts when it resumes without a list. A name from a
   `branch:` line proves nothing: Step 0's **Branch names** judges it. Its
   worktree and its env file are the existing `loop-*-milestone-<key>`, else
   `loop-<UTC date>-<HHMM>-milestone-<key>`, wherever this skill writes
   `loop-<date>`. An ordinary run never uses any of them.

   **Main PR** — the last PR of this repository, never of a fork, from
   `<integration>-delivery` or `<integration>-checked` to `<default>`, in any state, whose commits
   include the one an `integrated:` lot was merged as, a fix included. The
   list is requested once per name, and the last PR is the most recent of the
   two lists together, never the last of one name. None → the run has
   no main PR yet: a PR from either name without such a commit is
   another run's. It is read on the forge each time, never stored; its
   commits and its head's sha stay readable once its branch is gone:
   ```bash
   # GitHub
   gh api --paginate 'repos/<project>/pulls?state=all&head=<owner>:<integration>-delivery'
   gh api --paginate 'repos/<project>/pulls?state=all&head=<owner>:<integration>-checked'
   gh api --paginate repos/<project>/pulls/<pr>/commits --jq '.[].sha'
   # GitLab
   glab api --paginate 'projects/<project>/merge_requests?state=all&source_branch=<integration>-delivery'
   glab api --paginate 'projects/<project>/merge_requests?state=all&source_branch=<integration>-checked'
   glab api --paginate projects/<project>/merge_requests/<mr>/commits
   ```
   `<delivery>`, the delivery branch, is the head branch of the main PR found,
   in any state; none → `<integration>-delivery`. A failed request, for either
   name, is never "none": nothing is pushed to a delivery branch, opened or
   deleted, and rules 6 and 7 say what follows.

   The **final checks** are the full gates and the QA of § Closing. Three
   words follow from the forge, never from the PR's state, draft or ready:
   - A main PR is **checked** while its text holds the mark
     `<!-- skillead:checked <sha> -->` with the sha of its head. Only
     `publish` writes it: a commit added later, or a lost mark, reads as
     unchecked.
   - An `integrated:` lot, `#closing-fix-<k>` included but not `#closing`,
     **remains** unless the commit its PR was merged as is an ancestor of the
     head of a merged main PR, or of the last main PR while that one is checked.
   - An issue was **merged unchecked** when the first merged main PR that
     holds it is not checked: a later one holds it too.
3. **Again** — what `state.md` holds decides, in this order. Whenever
   `integrated:` lines stay, rule 7's **Unchecked main PR** runs before any
   spawn:
   - A lot in a slot (`#closing…` included), `held:` or `queued:` → the
     same run resumes as in Step 0, its `mode:`, `queue:`, `skip:` and
     `closing:` lines kept. A `queue:` issue that rule 1's list lacks
     (without a list: closed on the forge) and that is not `integrated:` →
     `skip: #<n> — closed or no longer in the milestone`, kept as rule
     7's; its lot in flight ends by step 5. A `#closing` lot at `close` or `publish`, when no
     lot remains and the main PR is no longer open → the last case of rule 8 in place of its phase. A `#closing` `publish`
     resumes in full when its report dir has a `qa-handoff.md`, else text only
     (rule 7, **Text only**, judges it first).
   - Else a new run. For each open PR of this repository, never of a fork,
     from an `issues/` or `agent/` branch to `<integration>`: `skillead
     branch delete <branch>`. Exit 0 → a former attempt, close the PR if it
     is still open; exit 2 → leave both. The main PR is merged or closed,
     no lot remains and no other PR keeps the branches (**Otherwise**, below)
     → the message on early merges (below), then `git fetch origin`, then
     `skillead branch delete <branch> <main PR's head sha> origin/<default>` for `<integration>` and for
     `<delivery>`; exit 2 → that branch stays. Then the rest of
     what § Closing step 4 deletes after a merge (worktree, gates model,
     lines) goes, and Step 0's **Branch names** judges rule 1's name before
     anything else. Otherwise (the main PR is open, there is none, a lot
     remains, the main PR is merged and another open PR, the former attempts
     just closed left out, targets one of these two branches or comes from
     one in this repository, or the `git push:` of one of these
     two deletions failed twice) → the branches still there, the worktree,
     `integration:` and `integrated:` stay, and the run goes on with them. Then
     `mode: run`, `queue:` = rule 1's list (empty without a list) minus the
     `integrated:` issues, those whose line has just gone included when they
     were merged unchecked, and no `skip:`, `closing:` or `stopped:` line.
   - That `queue:` is empty: a lot remains → the closing. Else the
     main PR already holds everything: say so with its link and its state
     (open, merged or closed), and stop. No longer open → the message also
     names the branches whose deletion the forge refused: the run starts
     anew once they are deleted.
   - **Early merges** — before `integrated:` lines go, and when `queue:` is
     empty and no lot remains, one message names the issues merged unchecked,
     if any, never as delivered, and which of them are still open on the forge: the
     user closes those that are done. This start leaves them out of `queue:`;
     a later one takes again those still open.
4. **Selection** — from `queue:` only: no split-task path, and an issue the loop creates is not added to it. The check
   is `skillead check issue <gh|glab|plombir> <project> <n> --blockers` with
   `LOOP_INTEGRATED`, then step 1's `skillead branch free`. An open PR from a
   branch `issues/<n>` or `agent/issue-<n>` of this repository, never of a
   fork, or any other open PR whose text closes the issue, the main PR never
   counted → `skip: #<n> — its PR is
   open, <url> — merge it or close it, then start the milestone again`: the
   loop does neither. When the PR targets the `loop/<date>` branch of an
   ordinary run, the reason adds that "merge the drafts" merges it, never the user by
   hand: the default branch would not get it. When a PR from one of these two
   branch names targets `<default>`, the reason says to close it, never to
   merge it: that would skip the closing. No lot is ever stacked: the Step 0 facts of every spawn say "milestone run", and a
   dependency found at contract ends the lot with `skip: #<n> — blocked by
   #<m>`: it leaves its slot as step 6 says and, in autonomous mode, goes
   back to `ready-for-agent`. That line, the waiting lines (rule 5) and
   the refusals of `skillead branch` alone are judged again in the same run. The first goes once #m is closed or
   `integrated:`, never on the check, which does not see a dependency the
   body leaves out. #m already closed when
   the lot ends → `skip: #<n> — needs #<m>, closed without its code here`,
   kept. #m is selected next only when it is in `queue:`.
5. **Waiting issue** — a waiting line (step 1), direct or dependent, is
   judged again at each selection, with rule 4's check. Its question holds
   only that issue and those that depend on it. The last message of rule 8
   gives its reason, so the question's link.
6. **Up to date** — before each `contract` spawn, once `<integration>` is
   on origin and no `queued:` head is running (both use the integration
   worktree, one at a time): `git fetch origin`, then `origin/<default>` or,
   only when the run has a main PR, an existing
   `origin/<delivery>` is not its ancestor → ONE
   `skillead:loop-mechanic` merges them into it with `--no-ff` in the
   integration worktree and pushes. A fast-forward would leave the branch
   looking like another run's empty one. A conflict → it aborts the merge, writes the branch and the
   files in conflict to `<report-root>/closing/close.md`, and the lot
   `#closing` of § Closing step 1 resolves it before the `contract`. The main
   PR request fails → `origin/<default>` alone is merged, one line
   `🐢 main PR — <what failed>`, also in `to-know-<loop>.md`, says so, and the
   next `contract` spawn reads again.
7. **Merge** — in draft mode too, a lot whose step 4 holds enters the merge
   queue, which marks its PR ready first (step 4, **Merge queue**). A lot that ends
   otherwise, in either mode → `skip: #<n> — <reason>`, kept when the skip
   lines are rewritten: the issue is not selected again in this run (rule
   4's `blocked by` line, the waiting lines of rule 5 and the refusals of
   `skillead branch` excepted). Step 5 runs `skillead branch delete
   <the lot's branch>` before it closes the PR: exit 0 → close it if it is
   still open; exit 2 → the branch and its PR stay. On Plombir,
   `PLOMBIR.md`, **Duplicates** runs after each merge, before **Unchecked
   main PR**, and again after its push.

   **Milestone of the PRs** — you alone put each PR of the run in its
   milestone:
   - a lot's PR, `#closing…` included: once its `deliver` has returned
     `DELIVERED`, or step 4 has confirmed its flagged draft, before the
     merge queue;
   - the main PR, when one is open: each time **Unchecked main PR** is due,
     after it and whatever it did, even when no lot remains or the start then
     stops for want of an issue; and once `close` or `publish` has returned.

   Read the PR by its own route first: on GitHub an issue's number fails
   there, so nothing is ever written on an issue. Its `milestone` is null →
   set it. Not null → write nothing: a person chose it.
   ```bash
   # GitHub: read, then set (a PR's milestone goes through the issues route)
   gh api repos/<project>/pulls/<pr>
   gh api -X PATCH repos/<project>/issues/<pr> -F milestone=<key>
   # GitLab: read, then set
   glab api projects/<project>/merge_requests/<mr>
   glab api -X PUT projects/<project>/merge_requests/<mr> -F milestone_id=<key>
   ```
   `<key>` is the end of the name of `<report-root>` (rule 2), never a new
   list: it holds once the milestone is closed.

   On Plombir, the commands are those of `PLOMBIR.md` and the field is
   `milestone_id`. A failure there is handled as below, whatever **Refusal**
   and **No answer** say.

   A request fails, or the answer's `milestone` is still null → one line
   `🐢 main PR — <what failed>`, or `🐢 <the PR> — <what failed>` for a lot's,
   also in `to-know-<loop>.md`: the PR, the cause, and to set the milestone by
   hand on that PR. The run goes on. The main PR is tried again at its next
   moment, a lot's PR is not.

   **Unchecked main PR** — you alone run this, the main PR read afresh:
   after each merge into `<integration>`, fix lots included, once the
   `integrated:` line is written and before the next head's task; at each
   start that keeps `integrated:` lines, before any spawn; before each
   `close` and `publish`; after a `BLOCKED` of either. The main PR request
   fails → stop here, as for a main PR that cannot be read. No lot remains (rule
   2), or the last main PR is closed without being merged → nothing. Else,
   in this order:
   1. The main PR is open → make it a draft, write the title and text below,
      then read it back. It cannot be read, is not a draft, or its text still
      holds the mark or a closing keyword → stop here: no push. An unchecked
      draft whose new list alone was refused goes on to 2.
   2. `git fetch origin`, then, as a separate command, `skillead branch push
      <delivery> origin/<integration>`. Either one fails, whatever
      its exit code → stop here: no push after a failed fetch, and nothing is
      opened from a branch this push did not move. No issue is skipped for
      it; the next merge or restart tries again. A person's commit on the
      main PR is merged first by rule 6 or `close`; a branch that a person
      created stays refused until its name is free.
   3. No PR is open → open one from `<delivery>` to `<default>`,
      as a DRAFT, with that title and text. Refused → never a ready one
      instead.

   Any failure → one line `🐢 main PR — <what failed>`, also in
   `to-know-<loop>.md`, and the run goes on, the issue still `integrated:`.
   One exception: before `close` or `publish`, a main PR whose request failed
   or that 1 could not put back stops the run (§ Closing, step 4).

   **Text only** — a `publish` that rewrites the text alone (rules 3 and 8)
   starts only if no lot remains once this has run. One remains, a person's
   commit for example → the closing from its step 1 in its place, as a new
   `#closing` lot.

   Title: `milestone <title>: <k> issues`, k = the issues listed, or
   `milestone <title>: fixes` when there is none. Text, in the
   user's language, with no issue title and no commit message, which can hold
   a closing keyword:
   ```
   Milestone <title>

   This code is not checked yet: the full gates and the QA have not passed on it. Do not merge it.

   Merged into the integration branch so far:
   - #<n> (<its PR>)
   ```
   One line per `integrated:` issue that no merged main PR's head holds; no
   such issue → the PRs of the fixes instead.

   GitHub: `gh pr ready <pr> -R <project> --undo`, then `gh api -X PATCH
   repos/<project>/pulls/<pr>` with `title` and `body`. GitLab: a draft is the
   `Draft: ` prefix of the title, kept in every title until `publish` must
   make the MR ready.
8. **End** — no lot is in a slot, `held:` or `queued:`, and a selection
   that has just rewritten the skip lines leaves each `queue:` issue with
   its `integrated:` or `skip:` line (never one stopped by exit 1). The user
   ends the run earlier (« close the loop », « drain », « finish the lots in
   flight ») → that selection still runs once those lots have left, and each
   issue it would start gets `skip: #<n> — not started, the run was closed`
   instead. An issue with a `held:` line gets it at once, and that line goes.
   Then:
   - a lot remains (rule 2) → the closing, even when the main PR already
     holds everything or a person marked it ready;
   - else, the main PR is open → ONE `skillead:loop-shipper` `publish`, as
     lot `#closing` in a new report dir: its step 7 alone, text only,
     handed what § Closing step 1 hands over (rule 7, **Text only**, judges
     it first);
   - else → no closing and no main PR.

   The loop never merges the main PR, in autonomous mode too, never changes
   an issue's milestone, and keeps `integration:` and `integrated:`. Then drop `closing:`, free
   slot 1 as § Closing step 4 does, and stop as `drained`. One last message
   gives the main PR, when there is one, `#<n> — <reason>` for each
   issue left out, the issues merged unchecked, never as delivered, with
   those still open on the forge named for the user to close, and the 🐢
   lines of the main PR.

## Closing

The user's « close the loop » (in any language), or step 1 at the
end of the queue (a milestone run: § Milestone, rule 8), sets `mode: drain`
and `closing: asked` in `state.md`. Once `tick` reads `drained`, the
closing holds slot 1 as lot `#closing` (`slot 1: #closing <phase>
<agent> since <time> — <report-root>/closing`), so `tick` reads
`draining` and lets its phases and its fix lots run. Each lot opened
below, `#closing` or `#closing-fix-<k>`, gets a new report dir: the
`tests.md` of a former one would pass for its own.

Before a `#closing` lot opens, § Milestone, rule 6 included, or the fix lots
together: `skillead branch free <their branches>`. Exit 2 → no lot opens, the
`slot 1:` line stays as it is, the branch stop (§ Branches): the integrated
work stays, and the same command resumes there.

In a milestone run, § Milestone, rule 7's **Unchecked main PR** runs before
each `close` and `publish`, and after a `BLOCKED` of either.

1. ONE `skillead:loop-shipper` `close` (SHIPPER.md) on
   `<worktrees dir>/loop-<date>`, handed the `integrated:` lines and
   the slot count N (the `slot k:` lines of `state.md`), and in a
   milestone run the words "milestone run", the mode, the milestone's
   title, the `skip:` lines, the name of `<delivery>`, always, and the number
   of every main PR of the run, or "none" (§ Milestone, rule 2) →
   `QA-READY <qa-handoff.md>` (`ci/check` then the touched e2e specs
   ① ② green, SHIPPER.md § close; QA stack up), `DELIVERED`
   or, in a milestone run, the main PR stop of step 4 (no Breaker map: `close`
   ran step 7 of `publish` itself, straight to 4) or `BLOCKED <close.md>` (each red with
   the lot whose merge first reddens it; a conflict with the
   branch it merges → lot `#closing`, branch `issues/closing` from `origin/<integration>`,
   at step 3, handed close.md: `tests ship 0` (worktree and contract),
   `ship 0` (the merge), `tests ship 0` again (the merged tests; `RED` →
   `ship 0` once more), then `pack 1`. Its merge commit is never rebased
   or squashed, by the merge of its MR either: the next `close` would meet
   the same conflict).
2. `QA-READY` → ONE `skillead:loop-qa` with the handoff → verdict path →
   `skillead:loop-shipper` `publish` with it, and in a milestone run what
   step 1 handed over, its main PRs read again: the draft may have opened
   since.
3. Reds or a NO-GO → fix lots IN PARALLEL, one per group of specs
   (a Rust red: per crate; a NO-GO: per lot section), `#closing-fix-<k>`,
   each at `tests ship 0`, then `ship 0` (so `pack 1` and a full first
   review follow), in a free slot (as many as free slots, the rest wait;
   step 2's env file),
   branch `issues/closing-fix-<k>` from `origin/<integration>`,
   handed its rows of close.md or the verdict and the contracts of the
   lots they come from (the Navigator writes the lot's `contract.md` and
   its reproducing tests, `agents/loop-navigator.md`); each runs pack (test guard),
   review, deliver and the merge queue like any round. All merged → `close` again
   (a ② red: back to ②). Correctives at the closing
   are where tests get bent to go green (2026-10-15: one existing
   test re-seeded, +9 lines in an allowlist, unreviewed): no fix
   reaches `<integration>` outside that path. No cap on `close`
   passes: the closing runs until GO (user, 2026-10-21).
4. `publish` → `DELIVERED` with the MR `<integration>` → `<default>`
   (a NO-GO → `BLOCKED`, step 3). In a milestone run, a `publish` whose
   `skillead branch push` exits 2: the run has a main PR and the branch its
   message says is in the way is `<delivery>` itself → a person
   added a commit to it, step 1 again, never a fix lot; else → the branch
   stop (§ Branches). A push of `close` that is refused → a brake
   (§ Slowness is yours). `BLOCKED: main PR — <what> — <deliver.md>`, or a main PR that
   could not be read or put back before `close` or `publish` → no fix lot and no new
   pass: one 🐢 line, then the branch stop (§ Branches), as `stopped: branch —
   main PR — <what>`. Its message names what failed, and the PR when it is
   known, in place of a name to free. The `slot 1:` line, `integrated:` and the branches stay: the
   same command tries again. On Plombir, a `BLOCKED` of `close` or `publish`
   that quotes exit 1 of `skillead plombir passed` opens no fix lot, starts no
   new pass and does not stop, unless **Refusal** of `PLOMBIR.md`
   says so: the same phase, its step 7 alone, runs once the pipeline has passed (`PLOMBIR.md`,
   **Pipelines**).
   A milestone run → nothing is merged or deleted; after the summary line
   below, the end of § Milestone, rule 8, then the stop.
   Autonomous → ONE `skillead:loop-mechanic`: `skillead merge_gate <closing
   report-dir> origin/<default> <head sha> <Frontend app dirs>`,
   then the certifying status green on that sha (`close` ran the
   script), then merge PINNED → issues closed by the forge; confirm
   each `integrated:` issue closed, then delete `<integration>`
   (remote branch, worktree, its gates model: step 4's drop with `wt` =
   that worktree) and the `integration:`/`integrated:`/
   `closing:` lines. Draft → the MR stays draft, the user merges.
   Summary line `🏁 <integration> → <default> (!<mr>), <k> lots`, then
   the output of `skillead state count <state.md> <report dirs>`: each
   report dir of the `integrated:` and `done:` lines once, `#closing…`
   lots left out, run before those lines go. A `done:` line without a
   report dir, whose issue has no `integrated:` line → `#<n>: times
   incomplete`. The times never go in the MR. Last, in every run,
   `slot 1: free`, and the loop stops as `drained`: a `#closing` line left
   there would make the next start resume a finished run.

## Slowness is yours

Every stall of the loop is your defect to remove, never a fact to
report and wait out. A phase over its budget (§ Agents; `skillead state
tick` marks it 🐢 in `state.md` and the lot's `slowness.md`), a
report naming an obstacle outside the diff (stuck process, taken
port, stale or locked database, cold or purged target, missing env
var, workaround flag, tool missing from PATH), or the same cause in two
reports of any issue → it is
a **brake**: before the next phase spawn, remove it — a
`skillead:loop-mechanic` with the exact command (kill, free the port, migrate
the slot's database, restore the env, drop the flag) when it is
environmental; when it is code, one line `🐢 <cause> — <what it costs> — put
an issue for its fix in a milestone`, and the run goes on — and write
`brakes.md`: cause, action, hours lost. A flaky test seen red in two reports
is such a brake in the code, whatever each report concluded, never re-run
until it passes. A red inherited from `<default>` is no brake: Step 0
reports it. An agent that ends its turn
"waiting" on its own background gate is a brake too (RENDEZVOUS.md
§ Waiting). A brake you cannot remove (usage limit, a decision the
user owns: only money, a dropped criterion, an unspecified visible
behaviour, a production action — anything else is done, then
announced) is reported at once in one line `🐢 <cause> —
<what it costs per hour> — <the one action needed>`, never buried
in a relay line. Every brake handled is one line `🔧 <cause> →
<action>` in `to-know-<loop>.md`.

## Rules

- **Sequential by default: one agent in flight, ever.** One issue at
  a time, one phase spawn at a time, slot 1 only; the next spawn
  leaves only once the previous agent has reported. Parallel loops
  run only when the user asks for them in the invocation or the
  conversation ("in parallel", "N slots"), and then up to the
  number of slots they name. The user's own rule
  (2026-10-08, after three lots ran in parallel unasked): usage and
  disk are the binding constraints, and one agent at a time keeps
  both readable.
- When parallel was asked: each issue holds its slot, only on
  disjoint files, and every phase runs in parallel across slots,
  browser QA and `publish` captures included: each slot has its own
  console port (the launch pack's per-slot port) and each `skillead:loop-qa`
  opens its own `new_page` with an `isolatedContext` named after its
  slot, passing that `pageId` to every chrome-devtools call — never
  `select_page`, never a page it did not open. Never queue a QA
  behind another slot's. A blocked lot runs every phase that does
  not need its blocker, then leaves its slot (step 3): the N slots
  asked are N agents in flight at all times, every relay fills an
  idle slot (user, 2026-10-15: « there must always be 3 agents at the
  same time » — two slots sat idle behind one held lot).
- A slot never waits on a file overlap: the N slots asked are N
  lots in flight while the queue holds a selectable issue. Only a
  label starting with `blocked`, a declared `blocked by` (step 1) or
  the disk (§ The loop) keeps an issue out of a slot.
- Forge list calls narrowed on the first attempt (`per_page`,
  `labels`, `state`); an overflowing response is parsed from its
  persisted file.
- An open dependency MR never stops the loop. A declared one
  (`blocked by #<m>` in the body) is skipped at selection in both
  modes (step 1) until #m closes. Draft mode: an undeclared one
  found at contract stacks on it (step 3).
  A milestone run: § Milestone, rule 4.
  Autonomous: never stacks; an undeclared one is waited for at
  selection too (`blocked by #<m>`, step 1) until it merges, then
  the lot builds on `<integration>`.
- Never push to the default branch; only the closing MR merges into
  it (in a milestone run, by the user alone: § Milestone, rule 8),
  never with the certifying gate (or the trio) red, on a sha it
  did not certify, or without QA GO. Into `<integration>`, only the
  merge queue head merges, after its check, and never a lot with
  comply beyond listed FPs, an unpaid shape or a review not
  converged. A pipeline pending or red does NOT hold a merge whose
  local gate is green, except on Plombir (`PLOMBIR.md`, **Merge**). "Merge the drafts" covers only this session's MRs;
  a `[… not converged]` one, or another session's, is named back and needs its own yes.
- A fix to the repo's environment docs (the verify skill, a launch
  pack line) found during the loop never opens its own MR: agents
  read the main checkout's copy, so it travels in the next lot of
  that repo, listed under the MR's deviations.
- An inherited red — a gate red reproduced on `origin/<default>` —
  is not this loop's: `close` records it with the reproducing
  command. It still forbids the closing merge of an ordinary autonomous
  run: the PR stays open, and the last reply says why and that
  `/skillead:process` finishes it once `<default>` is green.
- **No phase of this loop ever opens an issue on the forge** (the
  periodic audit's grouped drafts alone, step 4, **Registry and audit**, go
  through the /issue publisher, labelled `needs-triage`). The
  queue grew by 101 issues in three days because every phase filed
  its leftovers (user, 2026-09-24: "I thought you'd stopped
  creating them and folded them into the open MRs"). A finding
  that removes or corrects code is fixed in the MR; one that adds
  behaviour is paid in the MR when it lands in a file the lot
  already touches, and otherwise written as ONE line under
  `## Unpaid findings` in the phase report — never filed, never
  referenced as `Refs #`. The MR never grows in review beyond that.
  "Adds behaviour" is not the whole test — three findings are fixed in
  the MR whatever they look like: a duplication THIS MR posted (the
  second copy is the MR's own debt, never a successor's), any finding
  inside a function the MR already rewrote, and any finding under
  fifteen lines that opens no new file and settles no scope question.
  Measured 2026-09-23 on the fifteen issues one evening opened: nine
  fit their own MR, seven of them under fifteen lines without a new
  file, and three of the five invisible debts were duplications the
  MR itself had just posted. An issue is for work a successor must
  scope, not for a remedy already under the author's hand.
- The user's words set `mode:` in `state.md`: « drain », « finish the
  lots in flight » → `drain`; « pause until <time> » → `pause-until
  <time as UTC ISO-8601, date -u +%FT%TZ>`; « resume » → `run`, but
  `drain` in a run resumed by § Start, case 2 (the same words in any
  language).
  `skillead state tick` alone reads it.
- Only user interruption ends the loop, the summary line of the last
  named issue started (step 1), or the disk, model, branch and drained
  stops (§ The loop, Step 0, § Branches); every way run
  `skillead loop_running stop` first. The reply then lists each waiting
  line, direct or dependent: `❓ #<n> — <reason>`, the question's link
  included. With a lot still in a slot or
  `queued:`, the reply shows its times so far: `skillead state count
  <state.md> <report dir of each such lot>`, `#closing…` lots left out.
  A run that ends without a closing, whatever stops it → the reply gives
  that command's output for every report dir of the run instead (its
  `Not run during the lot` lines included), and says that the full suite
  has not run on those lots. A lot without `lot-tests.log` in its report
  dir is named with why it stopped: none of its tests ran. A lot stopped
  before its last slice is named the same way: the tests of the slices it
  did not reach never ran. The
  acknowledging reply ends with `💡 /reflect — mine this run for
  skill deltas`.
