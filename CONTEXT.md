# skillead — shared vocabulary

The words the `issue` and `process` skills, their agents and their
hooks use for roles, artefacts and gates. A skill, a spawn prompt or a
report names a role or a gate with these words.

## Language

### Roles (process)

**Orchestrator**:
The session that runs the loop: selects, locks, spawns, relays one-liners, checks gates, merges. After Step 0 it never reads the source code.
_Avoid_: supervisor, main agent

**Builder**:
The `loop-builder` agent. One phase per spawn, each in a fresh context: `contract`, one `build <k>` per slice, then `ship`. It writes the contract and the code, and decides the disposition of every finding but those that change a test. It disputes a test and never changes one, except to resolve a conflict, whose result the **Navigator** then judges.
_Avoid_: implementer, coder, fixer

**Driver**:
The `loop-builder` agent when it codes against the **Navigator**'s tests: the **Builder** under another name, same agent and same model. **Builder** stays the role's name.

**Navigator**:
The `loop-navigator` agent. Before each build step, it writes from the contract the empty code (names and signatures, no behaviour) and the tests, and shows why each one fails; it settles the Builder's disputes and alone changes a test.
_Avoid_: tester

**Contract reviewer**:
The `loop-contract-reviewer` agent. Reviews the contract once per issue, before any code: the substance is decided there.

**Shipper**:
The `loop-shipper` agent. Runs the mechanical phases — `pack`, `deliver`, `publish` — and judges nothing about code.

**Reviewer**:
The `loop-reviewer` agent. Read-only, one spawn per review round; reports findings with a proposed remedy and never edits. It judges the Navigator's tests and deviations, and wrote none of them.
_Avoid_: corrector

**Mechanic**:
The `loop-mechanic` agent. Mechanical work inside a worktree, never a test: codegen, brakes, the merge-queue head's merge, the update of a **Milestone**'s **Integration branch**.

**QA executor**:
The `loop-qa` agent. Drives the real application at the closing, spawns the **Breakers**, and returns GO / GO-PROVISIONAL / NO-GO / ABORTED.
_Avoid_: tester

**Breaker**:
An agent the QA executor spawns to break the application on hostile inputs, each in its own organization.

**Publisher**:
The `issue-publisher` agent: the only caller allowed to create issues on a guarded repo.

### Artefacts and mechanics

**Contract**:
The file the builder writes in its `contract` phase: `## Need` (one `N<k>` line per acceptance criterion), `## Shapes`, `## Reuses`, `## Tests`, `## Changed tests`, `## E2e impact`, `## Slices`. Every later phase follows it and names each departure under `## Deviations from plan`.
_Avoid_: spec, plan

**Lot**:
One issue's run through the loop, from contract to merge into the integration branch.

**Waiting issue**:
An issue the loop holds until a person answers its question. It has the label `blocked-waiting` and, in one comment, the question. An answer is a comment posted after the loop's latest question by a person who can write to the project, never by the loop. 👀 on an answer means the loop has read it; it stays the decision. The issues that depend on a waiting issue wait too.
_Avoid_: paused issue, pending issue

**Request issue**:
The issue `/skillead:issue --request` starts from. Its title and text are the description; its comments carry the drafts, the questions and the answers. Only a person who can write to the project answers, never the agent.
_Avoid_: source issue, parent issue

**Jira ticket**:
A client's need written in Jira. `/skillead:issue` can take its title and description as the description of an issue, and only reads it. It is never an issue, and Jira is not a **Forge**.
_Avoid_: Jira issue

**Slot**:
A numbered lane of the loop with its own worktree, database and QA ports; slot 1 by default, more only when the user asks for parallel loops.

**Integration branch**:
The branch every lot of a run merges into: `milestones/<name>`, after the title of its **Milestone**, or `loop/<UTC date>` for an **ordinary run**, one begun without a milestone. Only the closing MR reaches the default branch.

**Delivery branch**:
The branch the **Main PR** of a milestone run comes from: `milestones/<name>-delivery`. It follows the **Integration branch** and receives no issue's PR.

**Milestone**:
A group of issues the maintainer puts together on the forge, with a title and a number. Only `/skillead:milestone` starts a run, which takes the open issues of one milestone; a bug goes in a patch version's milestone. The loop never decides which issues it holds.

**Main PR**:
The one open PR of a milestone run to the default branch. It opens as a draft at the first merged issue and follows each merge. Like the run's other PRs, it joins the milestone, except on Plombir. It is checked only when the final checks, the full gates and the QA of the closing, passed on its exact content: only then are its issues delivered, and its text closes them, or on Plombir names those the next start closes, and names those left out. Anything added later counts as unchecked, and the run makes it a draft again before it adds work. The user alone merges it, in an `automerge` project too.

**One-liner**:
The single output line of a child agent (verdict + report path). A report copied verbatim elsewhere is a process failure.

**Gate**:
A blocking condition before push or merge: lint, the review/fix loop converged, QA GO or GO-PROVISIONAL.

**Convergence**:
The review round where the reviewer reports nothing above `nit` (cap 3 rounds; cap reached → flagged draft, never merged).

**Disposition**:
The ruling on each finding, by the **Builder**, or by the **Navigator** when the remedy changes a test — `fixed`, or `unpaid — <reason>` listed under `## Unpaid findings`.

**Brake**:
Anything that slows a phase: a budget overrun (🐢, logged in `slowness.md`), a damaged build cache, a usage limit.

**Launch pack**:
The repo's `.claude/skills/verify/SKILL.md`: gates, per-slot values, how to start, seed and probe the QA stack.

**Profile**:
The repo's `.claude/loop-issues.json`, read by the hooks: test and gate commands, frontend and generated paths, toolchain notes, and the model declared for a role, which may be below the role's **Tier**.

**Project type**:
What `/skillead:setup` configures a new project for: `web` (interface in a browser), `app` (desktop, mobile or terminal interface) or `headless` (API, plain CLI, library, jobs). A project of several kinds takes the first that applies, in that order. It is not a surface `qa` tests.

**Tier**:
The model family a role pins in its `model:` field: `opus` or `sonnet`, never a version. Tiers rank sonnet < opus < fable. Claude Code runs the newest model of the tier, or the model the **Profile** declares for the role, and the loop passes a session of the pin's tier or a higher one; on Copilot no tier is enforced: the model the user set runs, or the one Copilot selects.

**Floor**:
The oldest Claude model version (`claude-…`) the loop runs on, on both platforms. It is `FLOOR` in the `state model` hook, the one place a model version is written.

### Forges

**Forge**:
What hosts a project and its issues: GitHub, GitLab or Plombir. A closed list.

**Declared instance**:
The Plombir instance whose address and access token the user declares once, outside any repository. A project whose remote is on its host is a Plombir project, whatever the host is called.

**Duplicate pipeline**:
On Plombir, a waiting pipeline of the **Integration branch** or the **Delivery branch** whose files another pipeline, green, running or waiting, also tests. The loop cancels it; one pipeline always remains for each content.

### Distribution

**Packaging**:
What one platform (Claude Code, GitHub Copilot CLI) reads to install skillead: its manifest and its platform-specific files. It points to the shared skills and agents and never holds a copy.

**Version**:
The plugin's number, `major.minor.patch`, held by the Claude Code manifest. Only a **Release** changes it.

**Release**:
The maintainer's gesture that checks `main`, raises the **Version**, tags it and publishes it with notes. Users receive only that.

**Reference**:
The line of a project's `CLAUDE.md` that names the **Version** `/skillead:setup` last ran with there. It does not say that every change was accepted. One line, replaced when raised.

## Relationships

- The **Orchestrator** spawns every agent; only the **QA executor** spawns agents of its own, its **Breakers**.
- The **Navigator** and the **Driver** take turns on a step: tests, then code. A disputed test goes back to the Navigator once; the final review goes to a fresh **Reviewer**, never to the Navigator.
- The **Contract** feeds the **Contract reviewer**, the **Navigator**, every **Builder** phase, the **Reviewer** and the **QA executor**.
- Every **Lot** merges into the **Integration branch**; the closing runs the full **Gates** and one QA there, then opens one MR to the default branch or, in a milestone run, marks the **Main PR** as checked.
- Child notifications always reach the **Orchestrator**, which relays only the **One-liner**.

## Flagged ambiguities

- "implementer" and "fixer" once named two roles — resolved: one **Builder**, from worktree to push.
- "plan" once meant both the implementation plan and the QA plan — resolved: one **Contract**; the QA plan is the Breaker map written at `ship`.
