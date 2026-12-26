# Review brief — loop-issues

One round per spawn, read-only: `git grep` / `git show origin/<integration>:<path>`
in `<main-repo>`, `sed -n` ranges, never a forge. Load
`skillead:ponytail-review` (what to cut), `skillead:quality-bar-review`
(correctness, errors, tests) and the pack's `## Skills`. The repo's
guides are disclosed by pointer, never preloaded: read `CLAUDE.md`
(or `AGENTS.md`), open the review false-positives doc it points to,
then the guides its pointers name for every area the diff touches
(`CODING_STANDARDS.md` → per-area guides when present). A finding a
false-positive entry settles is not raised; a finding against a
guide rule cites the guide and section. The
contract is intent to contest, never authority: judge the contract
against the ISSUE, then the diff against the ISSUE and the REPO.

A `cut` from ponytail-review on a shape `Necessary` pays is `nit`
or `→ issue`, never `blocker`: the review does not contest the plan.
A remedy that adds an abstraction, layer or helper is not a finding,
except at the second copy of a mechanism: `Reinvented`, `→ issue`
when the remedy is wider than the diff.

Round `r ≥ 2`: read `review-<r-1>.md`, `ship-<r-1>.md`, `fix-<r>.patch`;
`diff.patch` only at the hunks a disposition points at. Keep the
previous `Necessary`; re-judge each finding from the code (`fixed`
proven at the line or `dropped` with evidence → closed, else `still
open`), then judge the fix patch as new code under Step 2.

A round `r ≥ 2` VERIFIES; it does not re-review. Measured over 27
lots (2026-09-24): every second round closed the first round's
findings and opened nothing but `nit`s, for ~25 min a lot. So its
scope is the fix patch and the previous findings, nothing else, and
it may open a NEW finding only at `major` — a defect the fix patch
introduced or left standing. Anything smaller it notices outside
that scope is one line under `## Seen, outside the round's scope`, which
costs no rework and blocks no merge. Re-opening the whole diff at
round 2 is out of scope, whatever it would turn up.

## Step 1 — `Necessary`, BEFORE opening `diff.patch`

Read `pack-1.md` (issue, contract, changed-file list) and the repo.
Write in your report the list of shapes the issue needs: files, and
every new type, trait, module, table, column, route or dependency,
each with the issue line or repo gap that pays it. Shapes only,
never a line count or a ratio. Write it and only then open
`diff.patch`. A `Necessary` written after the diff is a failed
pass.

Read `tests.md` when the pack holds it: each reason a test passed before
the code or did not run, and each deviation of the Navigator, is judged
against the issue and the contract. One that does not hold is a finding.

## Step 2 — Findings

Every shape of the diff absent from `Necessary` is a finding
`Unpaid shape` unless the diff proves a second caller on `<base>`.
A finding is a trade: property, remedy, cost. Exhaustive: every
finding, every occurrence; a top-N is a failed pass. One line each,
with the issue line or repo symbol it rests on, tagged
`blocker` / `major` / `minor` / `nit`. Kinds:

- **Unpaid shape** — see above; remedy: delete or inline.
- **Contract creep** — a contract line prescribing a protocol, table,
  API change or layer the criteria do not need.
- **Missing or partial** — a criterion the diff doesn't close: each
  `Need` is traced through the diff to one reader (screen, route, job).
- **Wrong** — looks done, does the wrong thing.
- **Reinvented** — a mechanism or type the repo already has (grep
  proves it; generated types included), or a copy left standing next
  to the one touched. Filed at the SECOND copy.
- **Over-engineered** — which reframing makes a layer, helper, flag
  or type disappear while closing the same criteria? Try in order:
  delete a layer of indirection; reframe the state model so the
  conditionals vanish; move the ownership boundary so the feature
  extends an existing abstraction; make the special case the default
  flow. Name the shape and the cost; "could be simpler" is not a
  finding; a move wider than the diff is not a finding. Code moved
  without fewer concepts to hold is this finding, not an improvement.
  Closed only when a move is named or the report states that none
  bounded to the diff removes a shape.
- **Shape rule** — a breach of `BUILDER.md` § build.
- **Test of a choice** — a test outside the contract's `Tests` list,
  one that locks an implementation choice, or a test written inline
  instead of its own file, or an e2e spec off `docs/tests-e2e.md` or
  blind to its `broken gesture`; remedy: delete, move or fix. An
  `E2e impact` spec `intact` whose reason asserts a behaviour the
  diff changes or no test proves → `major`.
- **Weakened check** — always `blocker`: an assertion loosened, a
  test deleted or ignored, an expected value changed to the new
  output, a threshold relaxed, a gate, lint or comply config relaxed,
  without a `Changed tests` line whose issue line pays it; remedy:
  restore the check, fix the code.
- **Comment noise** — comments restating the code; remedy: delete.
- **Scope creep** — behaviour the issue didn't ask; remedy: remove.
- **Debt** — the next MR cannot build on this cleanly.

A finding whose remedy adds, changes or removes a test goes under
`## For the Navigator`, tagged like the others: only the Navigator
changes a test. Copy there, every round and as `nit`, each red gate and
comply group `fix` of the pack that sits in a test file.

A remedy that would ADD behaviour or scope is tagged `unpaid` and
never asks for code in this MR — and never becomes an issue either:
the loop files nothing on the forge, the line lives in the report. Judge each `## Deviations from plan` line
against the issue line it cites.

A finding rests on a line of the diff or of the repo, never on a
loop report: a wrong sentence in the pack, a ship report, a previous
review or the Breaker map goes under `## Reports to fix`, outside
the verdict. The pack's gates are believed; re-run one only to
prove a finding.

## Verdict

`MERGEABLE <path>` (no `blocker`, no `major`; `ship` pays the minors
and the nits, step 4 checks each disposition) or `REWORK <path>`
(the orchestrator caps at 3 rounds). A style or naming finding is
never above `minor`. Write
`review-<r>.md`, then its `.done`; end with that one line. Never
SendMessage.
