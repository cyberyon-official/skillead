# 0005 — Support Plombir Git as a third forge

Status: Proposed

## Context

The workflows know GitHub and GitLab, each reached through a client that
holds its own sign-in (`gh`, `glab` or an MCP server). Plombir Git is
self-hosted: each instance has its own host name, which says nothing of the
forge. No equivalent client was found for it, so its address and its access
token have to come from the user.

A repository's content is not trusted: it must not be able to choose where
the token goes.

## Decision

- The forge is a closed value: `github`, `gitlab` or `plombir`.
- The user declares one instance, address and token together, in one file of
  their home folder: `~/.skillead/plombir.json`.
- A project is on Plombir when its remote's host is the declared address's
  host. This rule comes before the one that reads `gitlab` in a host name;
  `github.com` and `gitlab.com` never reach it.
- `skills/loop-issues/hooks/plombir.py` is the one place that reads the
  declaration and calls the instance, through its REST API. The token goes
  to the declared address only: no redirect is followed, no proxy is used.

Rejected:

- **A plugin option**: it reaches the hooks, not the agents' shell, and
  Copilot CLI has none.
- **Environment variables**: a repository's settings can change the address
  alone and receive the token.
- **Plombir's MCP server**: no tool to list labels was seen in it, and the
  loop's agents use no MCP server for a forge.
- **A generic forge layer**: three forges reached in three ways share no
  code to put in it.

## Consequences

- GitHub and GitLab projects keep their clients and need nothing new.
- A second Plombir instance cannot be declared.
- An instance reachable only through a proxy is not supported.
- Two services on one host, on different ports, are not told apart.
- No agent opens the declaration: only the script reads the token.
