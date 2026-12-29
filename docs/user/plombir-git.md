# Plombir Git

`/skillead:setup` sets up a project hosted on GitHub, GitLab or a
[Plombir Git](https://github.com/Nettechnologys/plombir-git) instance, and
`/skillead:issue` and `/skillead:milestone` work on all three. Declare your
instance once, in this file of your home folder:

- Linux and macOS: `~/.skillead/plombir.json`
- Windows: `%USERPROFILE%\.skillead\plombir.json`

```json
{"address": "https://git.example.com", "token": "<access token>"}
```

Create the token on your instance, with the `repo` scope, on an account
that can write to your projects. A project is on Plombir when its
`upstream` remote, or else `origin`, is on the host of that address. `setup`
looks at `origin` first: on `github.com` or `gitlab.com`, it proposes that
forge.

The token is sent to that address only. Keep the file readable by you
alone (`chmod 600 ~/.skillead/plombir.json` on Linux and macOS) and never
put it in a repository. skillead reads one instance, and does not go
through the proxy set in your environment. `setup` needs no token: the
address is enough for it to recognise a project.

`/skillead:milestone` needs Plombir v0.5.1 or later, and starts nothing on an
older instance. What differs from GitHub and GitLab:

- **CI has to be on.** The loop merges a PR only once its pipeline has passed.
  Without a pipeline, or while one waits for a person's approval, it waits and
  tells you. At least one job has to have run on the commit, else the loop does
  not merge and tells you what to do.
- **Issues close at the next start.** Plombir closes none when you merge the
  main PR: the loop does, the next time you type `/skillead:milestone` on the
  project, whatever the milestone. It names those it could not close.
- **`origin` has to be the project of the milestone.** The loop does not start
  from a clone whose `upstream` is another project.
- **The PRs stay out of the milestone.** Plombir does not let the loop put a PR
  in a milestone yet: only the issues are in it.
- **Duplicate pipelines are cancelled.** On the milestone's two branches, the
  loop cancels a waiting pipeline when another one, green, running or waiting,
  has the same files. One pipeline always remains for each content. If a
  protection rule then refuses the merge of the main PR, retry its cancelled
  pipeline on the instance: the loop never cancels a retry.
- **What the token may not do stops the loop.** It tells you what the instance
  refused and what to do, and never tries another way. Two exceptions, where
  the run goes on: it may not delete the branches of a finished milestone, or
  may not cancel a duplicate pipeline, which the loop then names.

`setup` adds a pipeline, `.plombir-git-ci.yml`, that runs the merge gate on
every push:

- Jobs must run in Docker, which is off by default: `docker = true` under
  `[ci]` in the instance's configuration, or an external runner that has
  Docker.
- The pipeline does not check that accepted ADRs are unchanged: a job
  cannot read the Git history. Run `python3 ci/check.py` locally for that.
- If the project already has a workflow that a push starts, in
  `.forgejo/workflows`, `.gitea/workflows` or `.github/workflows`, Plombir
  runs that workflow instead.
