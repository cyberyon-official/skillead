---
name: milestone
description: The only command that starts the implementation loop, on one milestone — /skillead:milestone <number or title> takes its open issues, blockers first, and delivers them in one main PR that the user merges. Without a name, lists the open milestones and stops.
---

# /skillead:milestone — the loop on one milestone

`<name>` below is what was typed after the command, word for word; it is
empty when nothing was typed.

1. Load the skill `skillead:process` without arguments. This is not an
   old command: it is case 1 of its § Start. Go to its § Milestone, with
   `<name>` as the milestone's name, empty included. Every rule of the run
   is there.
2. If the skill does not load, or you are not sure of `<name>`, start
   nothing: no agent, no command, never the loop from memory or from its
   file. Say that the loop did not start and why, and show the command to
   type: `/skillead:milestone <number or title>`.
