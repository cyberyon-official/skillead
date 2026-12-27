# 0006 — Serve only releases

Status: Proposed

## Context

Claude Code and Copilot CLI both read `.claude-plugin/marketplace.json` on
`main`, and installed users follow that file. When its entry points to
`main` itself, every merge can reach users, and a tag or a GitHub release
alone changes nothing for them.

## Decision

- The marketplace file stays on `main`. Its entry's `source` names a
  release tag, `skillead--v<version>`, through an HTTPS address.
- One run of `.github/workflows/release.yml` makes a release. The
  maintainer chooses patch, minor or major; `ci/publish.py` does the rest.
- The version is raised once, by the release. No PR changes it, nor the
  served source. Check: guard `only_a_release_changes_the_version`.
- The order is: tag, release page, then `main`. The push to `main` is the
  only step that switches users.
- A new run finishes a release that stopped after its tag was pushed,
  before any other version is raised.
- Until the first release, the entry points to the marketplace's own
  repository (`./`) and the version is 0.19.0.

Rejected:

- **A release branch as the channel**: installed users read `main`, and
  would have to add the marketplace again.
- **A `github` source**: Claude Code documents no fallback to HTTPS for it
  when a user without an SSH key installs from a session.
- **`claude plugin tag`**: it makes the same tag, but the job that can write
  to the repository would install an npm package.

## Consequences

- Work merged on `main` waits for the next release.
- A release needs the right to push to `main`. Without it, the run fails
  and users keep the previous version.
- The gate runs on the commit a release starts from. The release's own
  commits, which change only the two manifests, start no workflow.
- Copilot's manifest holds no version, and how Copilot detects an update is
  undocumented: the README gives the commands to type.
