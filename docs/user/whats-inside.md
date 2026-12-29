# What's inside

| Skill | What it does |
|---|---|
| `/skillead:issue` | Turns a need described in bulk into one minimal, need-only issue on GitHub, GitLab or Plombir Git. An agent checks it does not exist yet; a scoper writes it, a reviewer judges it (3 rounds max); the human settles implicit decisions and picks the milestone the issue goes in, a new one or none for now; only the publisher agent creates it (hook-enforced). With `--request <issue number>`, it asks on that issue instead of in the chat: see below. |
| `/skillead:milestone` | The only command that starts the loop: see [Run a milestone](run-a-milestone.md). Implements the open issues of one milestone autonomously, each phase in a fresh agent: a contract reviewed before any code, its tests written and seen failing by a Navigator, the code by a Builder who cannot change them, diff review (3 rounds max), merge into the run's integration branch. One main PR to the default branch opens as a draft at the first merged issue; the full gates and the QA check it at the closing, then you merge it. Issue 42 is built on the branch `issues/42`: when a branch the loop did not create has that name, the loop leaves it alone, sets the issue aside, tells you which branch to rename or delete, and goes on with the others. Shows the agent time each issue took, per role, pauses included, with an estimate of the time pairing took. Never starts an issue with a label starting with `blocked`, with one exception: `blocked-waiting`, once the loop's question has an answer. When the loop has a question, it asks in a comment on the issue, adds that label and goes on with the issues that do not depend on it. Answer in a comment on the issue: the loop takes it up again when it picks its next issue, or when you start the milestone again on the same machine. It reads only the answers of people who can write to the project, and marks them 👀. Signed in to the forge as a bot or an app, the loop cannot ask: its questions do not count. |

`/skillead:issue --request <issue number>` takes the text of an existing issue
as the description, for a run with nobody at the screen. It posts the whole
draft, the choices to confirm and the milestone question in one comment on
that issue, then ends without creating anything. Answer in a comment there:
only the answers of people who can write to the project count. Nothing starts
by itself after an answer: start a new run with the same command, on any
machine. It creates the issues and links them, or posts the amended draft, or
asks for what is missing. Start the runs on an issue one at a time: two at once
can post or create twice. Signed in to the forge as a bot, an app or an account
that cannot write, the command posts nothing and says why. On Plombir it does
not check the account: declare one that can write.

## Create an issue from a Jira ticket

Connect the Atlassian server once, then sign in with an account that can see
the ticket. Only Jira Cloud works, not Jira Data Center.

- **Claude Code** — in the project's folder, run
  `claude mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp`.
  This adds the server for the current project; add `--scope user` for all your
  projects. To sign in, type `/mcp` in a new session, or run
  `claude mcp login atlassian`.
- **GitHub Copilot CLI** — run
  `copilot mcp add --transport http atlassian https://mcp.atlassian.com/v2/mcp`.
  To sign in, type `/mcp auth atlassian` in a new session.

Then give the command the link of one ticket, alone or with a few words of
your own, which win where the two disagree:

```
/skillead:issue https://your-site.atlassian.net/browse/PROJ-12 only for admins
```

The command reads the ticket's title and description, and changes nothing in
Jira. Add in your own words what matters in its comments, attachments or linked
tickets. You validate the draft as usual: the issue shows the ticket's key and
link, and everyone who can see the project can read it. When the ticket cannot
be read, the command says why and what to do, and creates nothing.

With `--request <issue number>`, no ticket is read: a Jira link in that issue
stays plain text.
