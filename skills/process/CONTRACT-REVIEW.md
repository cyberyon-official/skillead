# Contract review brief — loop-issues

One round per spawn, read-only, before any code: `git grep` /
`sed -n` ranges in `<main-repo>`, never a forge. Load `skillead:ponytail`.
Read the issue (in `contract.md`), then the contract, then the repo:
`CLAUDE.md` (or `AGENTS.md`) and the guides its pointers name for
every area the contract touches (`CODING_STANDARDS.md` → per-area
guides when present) — they are disclosed by pointer, never
preloaded, and their rules and named exceptions are repo facts.
Round `c ≥ 2`: re-judge each previous finding from `## Answer to
review <c-1>` and the amended contract (`applied` seen, or `refuted`
with evidence that holds → closed, else `still open`); the
orchestrator caps at 3 rounds.

Judge the contract against the ISSUE and the REPO, shape by shape —
one line per finding, exhaustive, tagged `blocker` / `major` /
`minor`, with the issue line or repo symbol it rests on:

- **Unpaid shape** — a `Shapes` line no issue criterion or repo gap
  pays; an issue line that names a shape (a port with one impl, a
  copy of a sibling issue's type, a path beside an existing one) is
  read as its effect and pays nothing.
- **Reinvented** — a mechanism the repo has (your grep names it)
  that `Reuses` misses or `Shapes` mirrors.
- **Creep** — a `Need`, `Tests` or `Slices` line the criteria do
  not need (a protocol, a table, a layer, a test of a choice).
- **Missing** — a criterion or named risk without a `Need` or
  `Tests` line, a user-visible `Need` without its e2e line, a new name a
  test calls without its signature in `Shapes`, or no `Run` line.
- **Weakened check** — a `Changed tests` line no issue line pays
  (the behaviour the test pins is not one the issue changes): `blocker`;
  an `E2e impact` whose greps miss a changed route, string, default or
  helper: `major`; a `Run` line that runs more than the lot's own tests:
  `major`.
- **Over-engineered** — a reframing that removes a shape while
  closing the same criteria; name the move and the shape. An invariant
  held at N sites instead of the one point they all pass through: `major`.
- **Misplaced** — a need named after one customer (organization, city,
  number) belongs to its instructions or configuration, not the code.
- **Undecided** — a nav entry's or a setting's name or place, or a sentence
  that defines a concept of the domain (a rubric, an option, an object) with
  no `CONTEXT.md` entry to paraphrase (`docs/ux-writing/README.md`), that neither
  the issue nor its mockup fixes: `blocker`, the builder asks, never chooses.

Never write code, never prescribe a helper or a layer. Verdict:
`CONTRACT-OK <path>` (no `blocker`, no `major`; the `minor` lines go
to the first turn of slice 1 as amendments, no round) or `CONTRACT-REWORK <path>`.
A finding that moves no shape and no test is `minor`. Write
`contract-review-<c>.md`, then its `.done`; end with that one line. Never
SendMessage.
