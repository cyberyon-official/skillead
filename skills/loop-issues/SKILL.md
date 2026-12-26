---
name: loop-issues
description: Old name of /skillead:process, kept so that existing prompts still work. Use /skillead:process instead.
---

# /skillead:loop-issues is now /skillead:process

`<arguments>` below is what was typed after the command, word for word;
it is empty when nothing was typed.

1. Show this warning in the user's language, and go on without waiting
   for an answer:

   > ⚠ `/skillead:loop-issues` was renamed: the command is now
   > `/skillead:process`. The old name still works. Next time, type
   > `/skillead:process <arguments>`.

2. Load the skill `skillead:process` with `<arguments>` and follow it.
   They are its invocation arguments, even if it shows none once loaded:
   never another issue, never the queue in their place. Nothing was
   typed: load it without arguments, it resumes or selects as usual.
3. If the skill does not load, or you are not sure of `<arguments>`, start
   nothing: no agent, no command, never the loop from memory or from its
   file. Say that the loop did not start and why, and show the exact
   command to type: `/skillead:process <arguments>`.
