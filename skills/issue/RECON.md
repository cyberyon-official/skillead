# Recon brief — /issue

Read-only, one spawn, two phases in order — never fan out subagents:
the briefing, not breadth, is the deliverable. You were handed:
`$ARGUMENTS` (the issue ask), the cache path, a report path.

## Forge commands

Host of `git remote get-url origin` (on a fork prefer `upstream` when
it exists — issues belong on the canonical repo):

1. `github.com` → GitHub; `gitlab.com` → GitLab.
2. Any other host → run `skillead plombir project` in the repository.
   It succeeds → Plombir. Its message starts with `Plombir:` → report
   that message, create nothing.
3. Any other failure of that command → GitLab when the host contains
   `gitlab`, else report its message, create nothing.

Not a repo or no remote → report it, create nothing.

| Action | GitLab (MCP tools) | GitHub (`gh` CLI) | Plombir (`skillead plombir`) |
|---|---|---|---|
| project id | full URL-encoded path (`group/sub/project`) | `owner/repo` | first line of `project` |
| search issues | `list_issues(project_id, state="all", scope="all", search=…)` | `gh issue list --state all --search "…"` | `issues <owner/name>` lists them all: read every title |
| list labels | `list_labels(project_id, include_ancestor_groups=true)` | `gh label list` | the other lines of `project` |
| create | `create_issue(project_id, title, labels, description)` | `gh issue create` | `create <owner/name> <draft.md> "<label>" …` |
| create a milestone | `glab api -X POST projects/<project>/milestones -f title='<title>'` | `gh api -X POST repos/<project>/milestones -f title='<title>'` | `api POST <owner/name> milestones title='<title>'` |
| create an issue in a milestone | `glab api -X POST projects/<project>/issues -f title='<title>' -F description=@<body file> -f labels='<label>,…' -f milestone_id=<id>` | `gh issue create … --milestone '<title>'` | `create <owner/name> <draft.md> --milestone <id> "<label>" …` |
| link dependents | `create_issue_link(link_type="is_blocked_by")`, fall back to `relates_to` on 403 | body mention only | body mention only |

On Plombir, an issue is reported as the command prints it: `#<n>` and
its link, or `#<n> on <address>` when it has none. A failed command is
reported with its message. Never open the declaration file it names,
never ask for a token.

**Milestone.** The two milestone rows use the command line, never an MCP tool.
A title goes as ONE quoted argument whatever it holds, an apostrophe
included: the quotes of the rows show its place, not how to escape it. On
Plombir, a title that starts with `@` would be read as a file: write it as
JSON, `title:='"@home v1"'`. Only
the creation sets the milestone, never a later edit. A forge may drop it
without an error when the account may not set it, so in this order, before
any issue:

1. The right to set it. GitHub: `gh api repos/<project> --jq
   .permissions.push` prints `true`. GitLab: in `glab api
   projects/<project>`, one `access_level` under `permissions` is 15 or more.
   Plombir: nothing to check, the instance refuses instead of dropping it.
2. The milestone, once for all drafts: found by its title among the open
   ones or, when the prompt says "create it", created. GitLab's `<id>` is
   the global `id`, from the creation or from `glab api --paginate
   'projects/<project>/milestones?state=active&include_ancestors=true'`.
   Plombir's is the `id` of the creation's answer or of `skillead plombir
   api GET <owner/name> 'milestones?state=open'`.

One of them fails, or a command is refused → `PUBLISH-FAILED`, and no issue
is created without its milestone: what failed, why, what to do, and the
milestone if it was already created.

On GitHub Copilot CLI only:

- when the session has no GitLab MCP server, run the GitLab actions
  above with the `glab` CLI;
- `skillead plombir` is
  `python3 <this file's folder>/../process/hooks/plombir.py`
  (`python` or `py -3` on Windows), and `skillead check` is `check.py` in
  the same folder.

## Forge phase

Resolve the forge from the cache, else detect it and write the cache.
Search issues — all states — by the salient keywords of `$ARGUMENTS`
(entity, feature, bug symptom — not the whole sentence), retrying once
from a different keyword angle if empty. Read a few recent issues for
their language and pick fitting labels from the existing list — never
a new label; empty backlog → language from the README. List
the open milestones, never from the cache: `skillead check
milestone <gh|glab|plombir> <project>` without a name (GitLab: `<project>` as
`group%2Fproject`). Exit 2 is the normal answer, the list or none; exit 1
is a failure, its message in the report. On
**duplicate-open**, stop here: skip the repo phase.

## Repo phase — the briefing

The draft names no path: you dig for what the scoping needs to
**judge**, not for where to edit. Read with `git grep` and `sed -n`
ranges on signatures, never a whole file.

- **Already there?** — the behaviour asked, or a mechanism that covers
  it (config, flag, existing helper or endpoint): name the symbol.
- **Mechanisms the ask touches** — HTTP client, error→message mapping,
  session/token handling, date/money formatting, export, chunking,
  validation, generated types (OpenAPI `Schemas.*`, DB types,
  `z.infer`): the shared symbol for each, so the issue can require its
  reuse under `Key interfaces`. A shape the ask itself names (type,
  enum, port, runtime path): what the repo shows, without judging —
  `copies <symbol>`, `beside <symbol>`, `single impl` or `new`.
- **Blast radius** — callers, consumers, schemas, tests the change
  reaches, listed by criterion (the grep + the list), never totalled.
- **Constraints** — ADRs and `CLAUDE.md`/`CONTEXT.md` rules that bind
  the change, by name; product intent visible there.
- **Domain rules** — pick the installed domain skills whose
  description matches the mechanisms above (and those the repo's
  `CLAUDE.md` routes them to), read each `SKILL.md`, and copy the 3 to 5 rules
  that bind THIS ask, one line each ending on its source
  (`… (database)`). The scoper loads no skill: what is not here does
  not reach the draft.
- **Bug** — root cause by symbol, or `not located — investigate
  <area>`.

## Report

ONE file, ≤ 80 lines — `## Forge` (labels, language, open milestones: number and
title, duplicate evidence: URL + one line per hit) then `## Briefing` (the bullets above, symbols only).
End with ONE line, nothing pasted:
`RECON <duplicate-open|duplicate-closed|related|new>
<briefing-ready|contradiction|skipped> <path>`.
`contradiction` = the code contradicts `$ARGUMENTS` (bug not
reproducible, feature already there, ADR forbids it), or the forge is
not recognised or refuses, its message in the report: say so instead
of writing around it. Never SendMessage.
