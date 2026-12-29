# Run a milestone

```
/skillead:milestone <number or title>
```

The number is the last one in the milestone's web address, on GitHub or
GitLab. On Plombir, it is the one the list shows. Without a name, the command
lists the open milestones and stops.

This is the only way to start the loop. Every issue goes in a milestone, and
a bug goes in the milestone of a patch version, such as `1.0.1`. For a fix
under 15 lines, ask for it directly: it needs neither.

- **What it takes**: every open issue the milestone holds when you start,
  blockers first, with or without `ready-for-agent`. It leaves out an issue
  with a label starting with `blocked` (but `blocked-waiting` once its
  question is answered), one blocked by an issue still open and not
  merged into this milestone's integration branch, and one that already has an open PR: it names
  the PR and leaves it open. Merge it or close it, then start the milestone
  again. If the PR targets a `loop/<date>` branch, say "merge the drafts"
  instead of merging it yourself. If a PR from an `issues/<number>` or
  `agent/issue-<number>` branch targets the default branch, close it: merging it
  would skip the final gates and QA.
- **What you get**: each issue has its own reviewed PR, which the loop
  merges into the integration branch. One main PR to the default branch opens
  as a draft at the first merged issue and follows each merge, with one or
  two more CI runs each time. Its text says that the code is not checked yet
  and lists the issues without closing them. Once the full gates and the QA
  have passed on its exact content, its text says that it is checked, closes
  the issues delivered and gives those left out, with the reasons; in an
  `automerge` project, it also becomes ready. You merge it: the loop never
  does, in an `automerge` project too. If the draft cannot be opened or
  updated, the loop goes on, tells you, and tries again at the next merge or
  start. At the end of the run, it stops instead if it cannot read the PR, make
  it an unchecked draft again, write its final text or mark it ready. The work
  is kept, and the same command tries again.
- **The milestone shows the PRs**: on GitHub and GitLab, every PR the loop
  opens joins the milestone, and one that already has a milestone keeps it.
  GitHub counts PRs in the milestone's progress, so each issue counts about
  twice there. If a PR cannot be added, the loop goes on and tells you which
  one to add by hand.
- **The default branch is red**: the loop tells you and goes on with its own
  issues. It does not repair the branch: put an issue for the fix in a patch
  milestone and run that one.
- **Branches**: milestone `1.0.0` has two branches. The integration branch,
  `milestones/1.0.0`, receives each issue's PR. The delivery branch,
  `milestones/1.0.0-delivery`, follows it, and the main PR comes from there to
  deliver the work to the default branch. A main PR that comes from
  `milestones/1.0.0-checked` finishes under that name: you have nothing to
  rename. Each issue is built on
  `issues/<number>` (`issues/<number>-t<k>` for a task of a split issue), and
  the fixes of the closing on `issues/closing` and `issues/closing-fix-<k>`.
  Accents and special characters of the title are replaced: `R&D: v1.1` runs
  on `milestones/R-D-v1.1`. When no valid name is left, the milestone's
  number is used on GitHub, its global id on GitLab and Plombir. A CI filter or a branch
  protection on `agent/*` or `loop/*` does not cover these names: add
  `issues/*` and `milestones/*` to it. A protection must let the loop push
  to both, rewrite `issues/*` and delete both. A run begun without a
  milestone keeps its branch `loop/<date>`.
- **A branch already has the name**: the loop never takes over a branch it
  did not create. A new run stops before it changes anything and names the
  branch. Check it for undelivered work. If its run lives on another machine,
  continue there; otherwise rename the branch to keep the work, or delete it
  if nothing is left to deliver. If another milestone holds the name, you can
  rename yours instead. Then type the command again. A branch named exactly
  `milestones` or `issues` also stops the run. If the name taken is one the
  closing needs, the loop stops there, keeps the finished issues, and the
  same command resumes it once the name is free.
- **Draft mode**: the loop merges each finished issue into the integration
  branch, and the main PR stays a draft: its text alone tells you when it is
  checked.
- **An issue is left out**: only it and those that depend on it stop. The
  last message links its question, if it has one. Answer in a comment on
  the issue: a run still going takes it up when it picks its next issue.
  After the run, answer or remove what blocks the issue, then type the same
  command again, on the same machine. The loop closes its own unfinished
  PRs of that milestone and starts those issues over, but leaves open a PR
  to which someone has added a commit. It reads only the
  comments of people who can write to the project.
- **The main PR is still open**: the remaining issues of the milestone join
  it. A PR you were about to merge becomes an unchecked draft again, until the
  gates and the QA have passed again. A commit you add to it is not checked,
  even if the PR still looks ready: type the same command again to have it
  checked.
- **You close the main PR**: before its checks, the work is kept, and a main
  PR opens again only once they pass. After its checks, the next run with
  open issues deletes its branches.
- **You merge the main PR before its checks**: nothing prevents it, but that
  code has not passed the full gates and the QA, and its issues may be closed
  or still open. The loop tells you which ones: close those that are done, or
  a later run takes them again. The rest of the work goes into another main
  PR, which you merge.
- **The loop was interrupted**: the same command resumes it. It does not
  start while another run has an issue in progress: it names that run and
  the command that finishes it.
- **After the merge**: the next time you start any milestone on the same
  machine, the loop deletes both branches of the merged one and names them,
  even if the milestone you start is closed or has no open issue. It keeps a
  branch that may still be needed, and tells you why:
  - The milestone's run is unfinished, for example with a finished issue that
    the main PR does not hold: both stay. Type the command the loop gives to
    resume it. Do not delete them yourself, or that work is lost.
  - Another open PR uses one of them: both stay. If the PR targets the branch,
    close it or point it at the default branch: merged there, its work would
    not reach the default branch. If it comes from the branch, merge it or
    close it.
  - A branch holds a commit missing from the main PR and the default branch:
    it stays. Merge that commit or move it, or delete the branch if you do not
    need it. A new run of that milestone stops if it needs the name.
  - A branch goes beyond the main PR, but the default branch already contains
    all of it: it stays. Delete it yourself.
  - The forge refuses the deletion or does not answer: the branch stays, the
    loop says what to do and goes on, and the next start tries again.

  The milestone's worktree stays on your machine. The loop deletes it when you
  start that milestone again with open issues left in it, once nothing of it is
  still needed; otherwise, delete it yourself.
- **Your own permission rules**: for an unattended run, allow
  `Skill(skillead:milestone)` and `Skill(skillead:process)`, which it loads,
  and the commands your project needs (its gates, `git`, `skillead`, and `gh` or
  `glab` except on Plombir), or the run may stop on a permission prompt.
