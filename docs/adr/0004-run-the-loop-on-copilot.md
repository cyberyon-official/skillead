# 0004 — Run the loop on Copilot CLI

Status: Proposed

## Context

The implementation loop needs more from a platform than the issue and qa
workflows: roles with their own tools, every guard, and a shell that runs
the briefs, the project's gates and the slot's environment file.

Copilot CLI names its tools differently: a role that grants `Bash` has no
shell on Windows, and `mcp__<server>__<tool>` grants nothing. Its shell on
Windows is PowerShell, while the loop's shell text is Bash. The guards are
registered in Claude Code's hooks file, which Copilot cannot run.

## Decision

- One `tools` line per agent names each tool under both platforms' names:
  `execute` next to `Bash`, `<server>/<tool>` next to
  `mcp__<server>__<tool>`. Each platform ignores the names it does not
  know.
- The adapter `.github/plugin/guard.py` reads the guards to run from
  Claude Code's hooks file. Copilot's own hooks file only says which tools
  reach the adapter.
- On Windows, the loop's shell text runs in Git Bash through one written
  form, the Git Bash form of `skills/process/RENDEZVOUS.md`. The
  adapter knows it: it reads the commands inside and adds the slot's
  environment there.

Rejected:

- **An agent file per platform**: two copies of a role diverge at the
  first fix.
- **`general-purpose` agents handed the role's text**: they get every
  tool, so a role has no limit.
- **Translating the environment file to PowerShell**: it needs a second
  shell parser.

## Consequences

- A guard added for Claude Code runs on Copilot too. The tools Copilot
  sends to the adapter are still listed by hand; the guard
  `copilot_runs_every_guard_claude_code_runs` fails when one is missing.
- A tool granted under one name only turns the guard
  `copilot_roles_load_with_the_tools_they_grant` red.
- Copilot's adapter depends on the shape of Claude Code's hooks file.
- The Git Bash form depends on the model using it. A plain PowerShell
  command is still guarded, but gets no slot environment:
  [What differs on Copilot](../user/copilot.md) says what that risks.
