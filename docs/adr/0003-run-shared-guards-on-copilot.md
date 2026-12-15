# 0003 — Run the shared guards on Copilot CLI

Status: Proposed

## Context

The issue workflow relies on a guard: on a guarded repository, only the
publisher creates issues. Copilot CLI can run that guard before a tool
call, with three differences. On Windows the command text is PowerShell,
while the guard reads Bash. A refusal by exit code loses its reason: the
reason has to be in a JSON answer. And a hook that fails denies the call,
where Claude Code lets it pass.

ADR 0002 says where a platform's hooks file lives. It does not say how a
shared guard reads another platform's calls, nor what happens when the
guard cannot run.

## Decision

- An adapter in Copilot's packaging, `.github/plugin/guard.py`, translates
  the tool call and the decision. The guard stays shared and unchanged, and
  the adapter holds no rule about who may create an issue.
- A guard that cannot run lets the call pass, as on Claude Code. The
  commands in `.github/plugin/hooks.json` turn a failure into a pass.

Rejected:

- **A second guard written for Copilot**: two copies of a rule diverge at
  the first fix.
- **Copilot's own denial when a hook fails**: on a machine without Python
  or Git Bash, every shell call of every session would be blocked, even
  with no guarded repository.

## Consequences

- A fix to the guard reaches both platforms.
- The hook tests check that both platforms get the same decision for the
  same action.
- A machine that cannot run the guard has no guard, and Copilot does not
  say so. A strict limit belongs in the forge's permissions.
- The adapter rewrites a few PowerShell forms only. `SECURITY.md`
  § Known limits names what it misses.
