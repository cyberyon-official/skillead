---
name: issue
description: >-
  Create a need-only, minimal-scope issue on the current project's GitLab,
  GitHub or Plombir. Use when the user asks to create an issue from a description, a
  finding, or a doc.
argument-hint: <free-text description of the issue>
---

# /issue — create an issue on the project's forge

Create an issue for the current project from this description:

> $ARGUMENTS

An issue states the NEED, never the how. Three qualities gate creation:

- **Minimal** — the smallest change that closes the acceptance criteria;
  every implication the ask carries is kept with its impact or cut with
  its reason.
- **Durable** — no file path, no line number, no pattern to mirror: the
  repo moves before the implementer reads the issue. Types, signatures
  and observable behaviour survive; paths don't.
- **Decided** — no open tension in a published body; the user rules on
  the draft in chat before anything is created.

## Your role

You route, validate with the user and never draft yourself. The
scoping and the draft run in an opus subagent (`skillead:issue-scoper`); a
opus subagent (`skillead:issue-reviewer`) judges the draft, cap 3 rounds;
both load `skillead:ponytail` as their only skill. Forge reads and the repo
check run in subagents pinned `model: "opus"`, forge writes in the
`skillead:issue-publisher` agent. You never read the repository, never load a skill
and never call the forge yourself.

Report routing: a subagent writes its report to a scratchpad file and
ends with ONE line — verdict + path. You read the file; never recopy a
report into the conversation, except the draft body at step 3.

## Session cache

`<scratchpad>/issue-cache.md` — forge, project path, label list, issue
language. The recon agent writes it on first run and reads it on later
ones.

## On GitHub Copilot CLI only

On any other platform, skip this section. On GitHub Copilot CLI, it
completes the parts it names:

- **Session cache** — no scratchpad there: create a new folder in the
  system's temporary directory and use it as `<scratchpad>`, never a
  folder of the repository.
- **Step 1** — the recon agent is a `general-purpose` agent with no
  `model`: it runs on the model the user chose in Copilot.
- **Step 3** — after each printed draft, end your turn and wait. Only a
  message the user writes after the latest one is a go. A refusal,
  no answer, an automatic answer (the user is "not available" or "away",
  "work autonomously") or an unattended run is not a go: stop, give the
  draft's path, publish nothing.
- **Step 4** — also hand the publisher the path of this `SKILL.md`: its
  instructions name it through `${CLAUDE_PLUGIN_ROOT}`, which Copilot
  does not fill in.

## Steps

### 0. Guard

Empty `$ARGUMENTS` → stop and ask what the issue is about. Never invent
a topic.

### 1. Recon — opus, one agent

Spawn ONE recon agent (`model: "opus"`, read-only) with `$ARGUMENTS`,
the cache path, a report path, and `RECON.md` (path). It ends
`RECON <duplicate-verdict> <repo-verdict> <path>`.

Rule on the verdicts yourself:

- **duplicate-open** → stop, report the existing URL (`#<n> on
  <address>` when the issue has none), ask whether to
  extend it instead. Do not create.
- **duplicate-closed** → proceed; the scoper prompt carries
  `> **Previously #N** — <one line: fixed or rejected, when>`; a fixed
  bug resurfacing is a regression — say so.
- **related** → the scoper prompt carries `> **Related to #N** — <one
  line how>`.
- **contradiction** (feature already there, bug not reproducible, ask
  conflicts with an ADR, forge not recognised or refusing) → stop and
  surface it; never write around it.

### 2. Scope, draft, review — `skillead:issue-scoper` ‖ `skillead:issue-reviewer`, cap 3

Spawn ONE `skillead:issue-scoper` (`subagent_type: "issue-scoper"`, never with
`model`) — it loads `skillead:ponytail` and weighs the ask on its ladder —
handed: `$ARGUMENTS`, the briefing path, a drafts dir, the
project language from the cache, and `SCOPER.md` (path). It ends
`DRAFTED <dir>` (one file per draft, `split.md` when it proposes a
split, `group.md` when it gathers several needs of the ask into one
issue, `variantes.html` to print by its `file://` link when a need changes the UI notably),
`CONTEST <path>` (a config change, an existing feature, a doc
fix, doing nothing or a direct fix under 15 lines covers the need) or `FAILED <path>`.

- **CONTEST** → print the file, ask the user; on "draft anyway",
  respawn with the ruling.
- **split** → `AskUserQuestion` with the titles, scopes and
  parallelism costs of `split.md`; a refused split → respawn with
  the ruling.
- **group** → an ask carrying several needs is never handed to the
  scoper as "one issue each": the count is the scoper's to weigh.
  Print `group.md` (which needs share an issue, which stay alone,
  why, the implementation cycles saved) and ask the user; a refused
  grouping → respawn with the ruling.
- **DRAFTED** → spawn ONE `skillead:issue-reviewer` (round `c`, never with
  `model`) handed: `$ARGUMENTS`, the briefing path, the drafts dir,
  `REVIEWER.md` (path). `DRAFT-OK` → step 3. `DRAFT-REWORK <path>` →
  respawn the scoper with that path (it amends the drafts, answers
  each finding in `<dir>/review-response-<c>.md`), then round `c+1`.
  `CONTEST` → as above. After review 3 → step 3 whatever the verdict,
  the open findings printed under the draft.

### 3. Validate with the user

Print the draft(s) in full — the body IS the deliverable. Under it,
list the decisions the draft carries that the user did not state
and would plausibly contest — the ones that change what
the user or a customer sees, or what runs automatically. Each in
plain words a reader understands without the draft: what happens,
then « otherwise: » the alternative. No IDs, no field names, no jargon;
skip the minor ones. Never ask about `ready-for-agent`: it is always
set. None → say so. The user
edits or accepts in chat; apply edits to the draft file without
re-scoping what was accepted, then print the amended draft in full and
wait for the user's go again. Nothing is created before this go.

**Milestone**, on GitHub and GitLab only. With the draft or drafts, ask one
question for all of them: which open milestone do they go in? The choices:
each open milestone of the recon report, a new one (the user gives or
accepts its title), or "none for now": the loop does not take an issue until
it is in a milestone. The recon could not list them → say why; the user can
still name one. The user already named an open milestone → no question; the
name is not in the list → say so and ask. A go that leaves the question
open → ask for the milestone alone, and create nothing before the answer. A
new milestone is created only once the user has accepted its title.

### 4. Publish — opus, one agent

Spawn ONE publisher (`subagent_type: "issue-publisher"`, never with
`model`: the issue-creation hook lets only that type create on guarded
repositories) with the draft paths, the cache
path, `RECON.md` (path — its § Forge commands), and the milestone's title,
with "create it" when the user agreed to a new one, or "no milestone". It
creates in
dependency order from the files, substitutes each `#{<slug>}` in the
draft file with the number the forge returned, links dependents (blocked-by), always adds
the `ready-for-agent` label when the project has it, and ends
`CREATED <url> [<url> …]` (`#<n> on <address>` for an issue without a
link) or `PUBLISH-FAILED <path>`, a file that gives the reason, what to do,
and the milestone and the issues already created. Print the URLs in
dependency order, or that file: nothing is retried, with or without the
milestone, before the user says so. You never call the forge: the body leaves the
reviewer once, as the file.

## Body template

≤ 40 lines (a grouped issue: ≤ 60, one `Current` / `Desired` line and
its own criteria per need). No file path, no line number, no pattern to mirror, no
ordered steps. A line that doesn't apply is omitted, never filled.
Never quote secrets or env values. A count is never a contract. A flow
the issue changes may carry ONE mermaid diagram of the touched sub-flow
under `Desired behavior`; never a file tree.

```markdown
**Category:** bug / enhancement
**Summary:** <one line: what must happen>

**Current behavior:**
<what happens today, for whom; link the source doc/finding.
Bug: repro steps + expected / observed>

**Desired behavior:**
<what the user observes once done; edge cases and error conditions named>

**Key interfaces:**
- `TypeName` / `functionName()` / config shape — the behaviour that
  changes and why, never "a new method"; the shared mechanism or
  generated type to reuse, by name, never by path

**Constraints:**
- <what a human or an ADR imposes, each line ending on its source:
  "text[] in DB (ADR-4)", "FR only (user)", "<rule> (CLAUDE.md)".
  Unsourced = a disguised how: cut it. Omit if none>

**Acceptance criteria:**
- [ ] <independently verifiable behaviour>

**Out of scope:**
- <implication cut> — <why: no impact today / cost / other issue>
```

Title: imperative, ≤ 70 chars; the type lives in the label, not the
title.
