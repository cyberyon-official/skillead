# Adapt the hooks to a project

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
| `build_output` | `slot.py clear`, `slot.py disk` | The build output folders, relative to the worktree, for example <code>"build_output": ["target"]</code>. The loop deletes them in a slot each time a lot leaves it, so the next issue starts with a full build; the integration worktree keeps its own. Each one must be a real folder, ignored by Git, without any tracked file: any other path is left untouched, and a message says why. Write each name exactly as on the disk, upper and lower case included, here and in `.gitignore`: otherwise, a folder that Git does not ignore can be deleted. A Git repository inside a declared folder is deleted with it, unpushed commits included. Without this key, nothing is deleted. |
| `models` | `process`, on Claude Code | The model of each loop role you name, for example <code>"models": {"Reviewer": "sonnet"}</code>. Models: `haiku`, `sonnet`, `opus`, `fable`. Roles: the agents the loop spawns except the Publisher, named as in [CONTEXT.md](../../CONTEXT.md); the Breakers follow the QA executor. Driver is the Builder under another name: a model declared for either one applies to every Builder turn, and two different models stop the loop at start. A role you leave out keeps its default. The file is shared, so this decides what each user of the project spends. A choice can go below the role's default tier. If Claude Code replaces a declared model without reporting it, the loop cannot show it. |

A `<key>_extra` key appends to the default list instead of replacing it.
Examples: `skills/process/profiles/generic.json` and
`skills/process/profiles/rust-pnpm-monorepo.{json,md}`.
