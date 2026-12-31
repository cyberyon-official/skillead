# state.md — the loop's memory

`<report-root>/state.md` is the only state a loop keeps between turns,
compactions and sessions: a fresh session resumes from it, with the command
that SKILL.md § Start gives for the run. This file is its one grammar. SKILL.md and RENDEZVOUS.md say *when*
a line is written; the hooks (`skillead state …`) parse it; neither restates
the syntax below. `test_spec.py` checks the example against the parser.

Times are UTC ISO-8601 (`date -u +%FT%TZ`). One line per item, in any order;
no other line: brakes and history go to `brakes.md`, findings to
`findings.md`.

| Line | Written by | Read by |
|---|---|---|
| `mode: run` \| `mode: drain` \| `mode: pause-until <time>` | Step 0 (new run: `run`); a run resumed by SKILL.md § Start, case 2 (`drain`, also on « resume » and when a pause ends); the user's words (SKILL.md § Rules); the closing request, or step 1's refusal of the last named issue (`drain`) | `skillead state tick` |
| `slot <s>: free` | Step 0, a slot's lot leaving, the end of the closing | you; `skillead slot clear` (without this line, it deletes nothing) |
| `slot <s>: #<n> <phase> <subagent_type> since <time>[ until <time>] — <report dir>` | `since`: every spawn; `until`: the notification that carries the phase's result (§ Phase times) | `skillead state tick` (budget 🐢, appended ` 🐢 <spent>/<budget> min`; a finished phase never ages); `tick` and `count` (the lot's `times.md`) |
| `planned: <N> (+<k>)` | Step 0 (`+0`), each issue the loop creates (`+1`) | `skillead state count` |
| `queue: #<n> #<m> …` | Step 1 (the run's scope), each issue the loop creates | Step 1 |
| `done: #<n> <summary line>[ rework] — <report dir>` | Step 6, one line per lot: a lot that returns replaces its former line | `skillead state count`; the closing (the report dir) |
| `skip: #<n> — <reason>` | Step 1 (`on hold by label "<name>" …`, `blocked by #N`, `outside template`, a refusal of `skillead branch`, or a waiting line: `waiting issue, no answer yet — <question url>`, `blocked by #<m>, a waiting issue — <question url>`), a refusal of `skillead branch` at `deliver`, step 5 (a draft failure, a question); SKILL.md § Start, case 2 (`not started, needs a milestone` or its present reason, kept); in a milestone run, also SKILL.md § Milestone | Step 1; the last reply of a run (its waiting lines); in a milestone run, the main PR's text |
| `held: contract #<n> — <disk reason>` | the disk check before a new lot | the next lot's notification (retried first) |
| `stopped: <disk\|model\|branch\|drained> — <reason>` | the loop's stops | Step 0 of the next session (dropped there) |
| `integration: <branch>` | Step 0 (none yet: `loop/<UTC date>`); in a milestone run, only once the loop has created the branch (SKILL.md § The loop) | every phase (`<integration>`), the closing |
| `queued: #<n> !<mr> <sha> — <report dir>` | step 4, a verified lot leaving its slot for the merge queue (FIFO) | the merge queue's head |
| `queued: #<n> !<mr> <sha> merge <subagent_type> since <time>[ until <time>] — <report dir>` | the queue head's line, from its Mechanic's spawn | `skillead state tick` and `count`, as a slot's line |
| `integrated: #<n> !<mr> <report-dir>` | Step 4, per lot merged into `<integration>` | Step 1 (`LOOP_INTEGRATED`), the closing |
| `closing: asked` | « close the loop », or the end of the queue | the closing |
| `facts: <path>` | Step 0 | every spawn (the Step 0 facts) |

A new run keeps `mode:`, `planned:`, `done:` of a run in flight and drops
`stopped:`; `integration:`, `integrated:` and `closing:` survive until the
closing merges, which deletes them. In a milestone run (SKILL.md § Milestone),
`integration:` and `integrated:` live until its rule 3 deletes them: the main
PR is merged or closed, no lot remains and no other PR keeps the branches. A
slot's 🐢 stays while its phase is unchanged.

## Phase times

`tick` and `count` copy each `since` and `until` to `times.md` in the lot's
report dir; nobody else writes that file.

- A line with a `since` leaves, or takes the next phase, only after a `tick`
  or a `count` has read it, with its `until` when the phase ended.
- An agent that never reported gets no `until`: its run stays incomplete.
  A notification of its turn limit is an end, and writes the `until`.
- A stopped phase launched again keeps its name, with a new `since`. A
  contract rework is `contract-2`: `contract` is always the lot's first phase.
- The Navigator's phases are `tests-<k>` and `tests-ship-<r>`. From a step's
  first `DISPUTED` on, every later turn on that step, the Navigator's or the
  Builder's, ends in `-disputed` (`tests-1-disputed`, `build-1-disputed`,
  `ship-1-disputed`), one launched again after a `BLOCKED` included: `count`
  reads that suffix for the pairing time. A `DISPUTED` from a phase that
  already ends so is the step's second.
- A message to the same agent (the simplification pass, the shipper's missing
  items) keeps the line and its `since`, and removes its `until`; the next
  notification writes the new one.

## Example

```
mode: run
slot 1: #42 build-2 skillead:loop-builder since 2026-11-08T07:30:00Z — /r/issue-42
slot 2: #43 review-1 skillead:loop-reviewer since 2026-11-08T07:10:00Z until 2026-11-08T07:16:00Z — /r/issue-43
slot 3: free
planned: 5 (+1)
queue: #42 #43 #44 #45 #46 #47
done: #41 ✅ merged into loop/2026-11-08 — /r/issue-41
skip: #44 — blocked by #40
integration: loop/2026-11-08
integrated: #41 !12 /r/issue-41
facts: /r/step0.md
```
