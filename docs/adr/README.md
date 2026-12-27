# Architecture decisions

Read before settling an architecture question. One decision per file,
`NNNN-title.md`, numbered without gaps, in the format of
`0000-template.md`.

- **A status is `Proposed`, `Accepted` or `Superseded by NNNN`**, the same in the file and in its row below. Check: guard `adrs_are_indexed`.
- **An accepted ADR is frozen: only its status line changes, to `Superseded by NNNN`.** A typo or a dead link stays as it is: a frozen body is checkable, a "minor" edit is not. The freeze starts at the first commit that says `Accepted`, so an ADR under review stays `Proposed`. The comparison with the accepted version needs the git program and the whole history: a partial checkout can be refused even when it lacks no accepted version. Check: guard `adrs_are_indexed`.
- **A decision changes through a new ADR that supersedes the old one.** The new ADR lists what it replaces in a `Supersedes NNNN[, NNNN]` line; the commit that accepts it adds that line and sets the status of each listed ADR. The successor is accepted, or its own chain of successors ends on an accepted ADR, never back on itself. A `Supersedes` line in a fenced code block is an example and is not read. A superseded decision keeps its file; the form of its title and of its `Supersedes` line is no longer checked. Check: guard `adrs_are_indexed`.
- **A partial change supersedes the whole ADR**, and the new one restates what still holds. Check: review.
- **An ADR cites no issue, MR or epic number, and no date.** It stands on its own: its context states the reason in prose, and Git links the decision to its MR. A superseded ADR is exempt: it is the record of a past decision and keeps its accepted text. Check: guard `rules_have_no_history`; epic numbers: review.

| No. | Decision | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-package-for-copilot-cli.md) | Package for GitHub Copilot CLI | Proposed |
| [0003](0003-run-shared-guards-on-copilot.md) | Run the shared guards on Copilot CLI | Proposed |
| [0004](0004-run-the-loop-on-copilot.md) | Run the loop on Copilot CLI | Proposed |
| [0005](0005-support-plombir-git.md) | Support Plombir Git as a third forge | Proposed |
| [0006](0006-serve-only-releases.md) | Serve only releases | Proposed |
