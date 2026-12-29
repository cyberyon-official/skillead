# Plombir — loop-issues

Read on a Plombir project only. These rules win over any `gh` or `glab`
command of a brief, in every phase. No other way reaches the instance: no
MCP server, no `curl`, and nobody opens the file that declares it.

## Commands

`<project>` is `owner/name`, as it is, never encoded. A path starts after the
repository: `issues/<n>`, `pulls/<n>`. A field is `<key>=<text>`,
`<key>=@<file>`, `<key>=@-` for stdin, or `<key>:=<JSON>` for anything but
text. A text that starts with `@` would be read as a file: write it as JSON,
`title:='"@home v1"'`. A `GET` prints every page of a list; a path that names
`page=` gives that page alone.

| Gesture | `skillead plombir …` |
|---|---|
| read an issue, its comments | `api GET <project> issues/<n>`, `… issues/<n>/comments`; `labels` is a JSON text, or null |
| comment an issue | `api POST <project> issues/<n>/comments body=@<file>` |
| set the labels of an issue | `api PATCH <project> issues/<n> 'labels:=["<label>", …]'`, see **Labels** |
| create a label | `api POST <project> labels name=<label> 'color=#d93f0b'` |
| list PRs | `api GET <project> 'pulls?state=open'`; `merged` and `closed` are two other states, no `state` gives them all |
| open a PR | `api POST <project> pulls title='<title>' head=<branch> base=<branch> draft:=true body=@<file>` |
| rewrite a PR | `api PATCH <project> pulls/<n> title='<title>' body=@<file>` |
| draft, ready, close a PR | `api PATCH <project> pulls/<n>` with `draft:=true`, `draft:=false` or `state=closed` |
| comment a PR | `api POST <project> pulls/<n>/reviews action=comment body=@<file>` |
| merge a PR | `merge <project> <n> <full sha>`, see **Merge** |
| read a pipeline | see **Pipelines** |
| judge the pipelines of a commit | `passed <project> <full sha>`, see **Pipelines** |
| cancel a duplicate pipeline | `cancel <project> <pipeline id>`, see **Duplicates** |

`skillead check` takes `plombir` as its forge. A link is the `html_url` of
the answer; none → `#<n>`.

## Rules

- **Project** — `<project>` is the first line of `skillead plombir project`,
  which reads `upstream` when the clone has one, else `origin`. With an
  `upstream`, compare the two addresses: the same host, whatever the user and
  the port, and the same last two parts of the path, without `.git`.
  `https://<host>/git/g/p.git` and `git@<host>:g/p.git` are one project. They
  differ → nothing starts. The user reads the host and the path of both, never
  the whole address, which can hold a token; why (the loop pushes to `origin`
  and opens its PRs on `<project>`); and what to do: start again from a clone
  whose `origin` is the project of the milestone, without another `upstream`.
- **Start** — `skillead plombir start <project> <default>` runs before
  `skillead check milestone`, every time. Exit 1 → its message to the user,
  nothing starts. Its lines go to the user, on a start that then stops too,
  and in the last message. An issue `left to close` is delivered: never in
  `queue:`, and its number joins `LOOP_INTEGRATED`.
- **Pull requests** — always opened with `draft:=true`, a field: never a
  prefix of the title. A comment is a review with `action=comment`, never an
  approval. The main PR is found on `head_branch`, `base_branch` and a null
  `head_repo_id`, which says that it is no fork's; its commits include one
  when `git merge-base --is-ancestor <commit> <head_sha>` passes, after a
  `git fetch origin`. A lot's PR was merged as its `merge_commit_sha`.
- **Pipelines** — for every read: at `deliver`, in `publish` steps 7 and 8,
  and for the default branch in Step 0. `skillead plombir api GET <project>
  'pipelines?per_page=100&page=1'` gives the newest first: keep the rows of
  that `commit_sha`, the next page when there is none and `has_next` is
  true. `pipelines/<id>` gives the jobs, and
  `pipelines/<id>/jobs/<job id>/log`, field `content`, the first error lines.
  `manual` and `waiting_approval` → "waiting for a person's approval" with
  the link, in `deliver.md` and to the user: never passed, never red.
  Before reporting a `success`, open `pipelines/<id>`: every job `skipped` →
  "no job ran" with the link, never passed.
  A `canceled` row is judged by `skillead plombir passed <project> <commit>`,
  never red from the row alone: the loop cancels its duplicates.
  In `publish` step 7, which `close` can run too, `passed` on the certified
  sha comes before any push, opening or rewriting, text only excepted.
  Exit 2 → the `BLOCKED: main PR — …` of that step. Exit 1 →
  `BLOCKED <deliver.md>`, which quotes the command, its exit 1, its message
  and the certified sha.
  On that exit 1, **Refusal** comes first. Otherwise, the orchestrator gives
  the message to the user once: no fix lot, no new closing pass, no stop. The
  `slot 1:` line stays, phase name included. At each wake-up it runs the same `passed`: exit 1 → still
  waiting; exit 0 → the same phase again, `close` or `publish`, its step 7
  alone, handed that `deliver.md`; exit 2 → the stop of `BLOCKED: main PR`.
  A session that resumes meanwhile follows `SKILL.md` § Milestone, rule 3:
  `close` runs again in full, `publish` with its `qa-handoff.md`.
- **Duplicates** — the orchestrator alone runs this: one pass each time an
  agent or a command that pushed or merged into `<integration>` has returned,
  before **Unchecked main PR**, and one each time `<delivery>` was pushed,
  rule 6, `close` and `publish` included. A pass: read
  `api GET <project> 'pipelines?per_page=20&page=1'`, again for one minute at
  most while the new commit has no row on its branch, then `cancel` each
  `pending` row of these two branches. Exit 2 → nothing said. Exit 1, or a failed
  list → one line
  `🐢 pipeline <id, or both branches> not cancelled, or not recorded — <stderr>`.
  The run goes on, no retry, whatever **Refusal** and **No answer** say.
- **Captures** — as on GitHub: their paths in the report, no upload, no
  embed. Never adapt the upload command of `PRESENTATION.md`: no agent
  handles the token.
- **Labels** — the `PATCH` replaces the whole set: read it, then send it all
  with the label added or removed. A label the project lacks is created
  first; exit 2 with status 409 = it exists.
- **Merge** — the pipeline gates the merge here, unlike on the other forges.
  Once the pipelines have passed, at least one job has to have run on the
  commit, else exit 2.
  The mechanic alone runs `skillead plombir merge <project> <n> <sha>`, in
  place of the merge itself in the launch pack's command, on the reviewed
  head, or on its merge with `<integration>` that this task has just judged
  and pushed. Merged only when it prints `merged <sha>`. Otherwise its
  `BLOCKED` quotes the exit code of `merge` and the message. Exit 2 → an
  ordinary `BLOCKED`. Exit 1 → its message to the user, the head keeps its
  place, the same command at the next wake-up; **Refusal** comes first.
  Plombir records a push with a delay. An exit 2 that names as head the
  former commit, the one before the loop's own push, is handled as exit 1.
  In `publish`, a main PR read back at that commit is read again for one
  minute before it counts as a failure.
- **Refusal** — a message that says `refused the token`, or a `git push` that
  the instance refused twice (its stderr says so, not a local hook) → the
  branch stop of `SKILL.md`, `stopped: branch — <stderr>`, for the main PR
  too. The user reads what was refused and what to do. Never try another
  way. Three refusals do not stop the run: an issue `left to close` by
  **Start**, a deletion of the cleanup (`SKILL.md` § Milestone, rule 1), and
  a cancellation refused in **Duplicates**.
- **No answer** — the instance does not answer → `🐢 <stderr>`, the same call
  at the next wake-up. Look before a second `POST`: the first may have been
  done. Nothing is written as merged or closed without the `merged` or
  `closed` line of the command.
- **End** — a merge into the default branch closes no issue here, whatever
  `SKILL.md` says: the next start does. The last message adds: once you have
  merged the main PR, its issues are closed the next time you type
  `/skillead:milestone` on this project, whatever the milestone.
