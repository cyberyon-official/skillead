# 0002 — Package for GitHub Copilot CLI

Status: Proposed

## Context

skillead ships as a Claude Code plugin. GitHub Copilot users want its
skills too, the method skills first and the workflows later. Copilot has
several surfaces and manifest formats, and they do not allow the same
things: the issue workflow must stop for the user's approval before it
publishes, and only part of the skills is ready for Copilot.

Copilot CLI also scans default paths. A `hooks/hooks.json` written for
Claude Code would load there, where its `args` are not honoured: the hook
would run plain `bash` on the tool call's payload.

## Decision

Each platform has its own packaging, which points to the shared `skills/`
and `agents/` and never copies them.

- The Copilot surface is GitHub Copilot CLI. Its packaging is
  `.github/plugin/plugin.json`, which names one by one the skills Copilot
  gets.
- The Claude Code packaging is `.claude-plugin/`. Copilot CLI reads the
  marketplace file there too.
- A platform's hooks file lives in its own packaging and its manifest
  names it. It never sits at `hooks.json` or `hooks/hooks.json`, which
  Copilot CLI loads by default.

Rejected:

- **Copilot cloud agent**: no user is there to answer a question, so the
  issue workflow could not wait for approval.
- **The Agent Plugins manifest format**: it always loads the whole
  `skills/` folder, so it cannot declare a subset.
- **Installing straight from the repository**, without the marketplace:
  Copilot CLI marks it as deprecated.

## Consequences

- A skill or agent has one source. A new platform adds a packaging, not
  copies.
- A skill reaches Copilot only once the manifest and the README's
  requirements table both name it; the guard
  `copilot_packaging_matches_the_skills` fails when they differ, or when
  the skill is missing or duplicated.
- Copilot has no skillead hook until one is written for it. A
  [user page](../user/copilot.md) lists what differs on Copilot.
