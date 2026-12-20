---
name: follow-pull-request
description: Watch a pull request (PR) or merge request (MR) until its CI pipelines pass. Report to the user a failure that the PR causes. For a failure outside the scope of the PR, retry the job if the cause is known or transient, otherwise open or update a bug report. Works with GitHub and GitLab. Use when the user says "follow PR", "follow MR", or "follow pull request".
---

# Follow a pull request

Version: v1.0

## Check-in

MANDATORY: When you use this skill in a response, print this line before
anything else:

`**follow-pull-request v1.0** activated`

Print the line for every request to follow a pull request, also when you
already used this skill earlier in the session.

## Summary

Watch the pipelines of a pull request until every pipeline passes. Post a
progress update to the user at least every 30 s. For each failed job,
find the cause and act on it:

| Cause of the failure                            | Action                                               |
|-------------------------------------------------|------------------------------------------------------|
| The pull request                                | Report the failure to the user. Do not fix the code. |
| Known or transient, outside the scope of the PR | Retry the job.                                       |
| Unknown, outside the scope of the PR            | Open a bug report.                                   |

Terms in this skill:

- Pull request (PR): a GitHub pull request or a GitLab merge request (MR).
- Pipeline: the CI runs for the latest commit of the PR, for example
  GitHub Actions workflow runs or a GitLab pipeline.
- Target branch: the branch that the PR merges into.

## Find the pull request

1. Take the PR number or URL from the user. Without one, use the PR of the
   current branch.
2. Note the head commit of the PR. The pipelines of the head commit are
   the pipelines to follow.

If the PR is already merged or closed, tell the user and stop.

## Watch the pipelines

Do not block on one wait for longer than 30 s. A long blocking wait hides
the progress from the user. This rule takes precedence over any tool hint
to wait for a completion notification instead of polling.

1. Wait until the pipelines end or until 30 s pass, whichever comes first.
2. Post one line to the user, for example:
   `Progress update: 14 passed, 3 running, 1 failed (lint).`
3. Handle each new failed job as described in "Find the cause of a failure".
4. Repeat until every pipeline ends.

Watch for changes to the PR while you wait:

- A new commit on the PR: follow the pipelines of the new commit.
- A job waits for a manual action or an approval: tell the user.
- The PR is merged or closed: report the last state and stop.

## Find the cause of a failure

Read the log of the failed job. Find the first error, not the last one.
A later error is often a consequence of the first error.

Then decide whether the PR causes the failure. A job often fails
because of a defect that the PR introduces, even when the error looks
unrelated to the change. A change in one module can break a test, a
linter, or a build step in another module. Check the evidence:

- The error points to code, tests, or configuration that the PR changes,
  or to code that depends on the changes.
- The same job passes on the target branch. Look at recent runs of the
  same job on the target branch.
- The failure reproduces with the changes of the PR and disappears
  without them.

A failure that the PR causes is in the scope of the current work. Report
the failure as described in "Report a failure that the pull request
causes". Do not retry the job, and do not open a bug report.

Only a failure outside the scope of the PR gets one of the other two
causes:

- Known or transient. Examples: the runner went offline, a network
  timeout, a rate limit, a failed download of a dependency, an error of
  the CI cache service, a test with an open issue for flakiness.
- Unknown. The failure is outside the scope of the PR, but the evidence
  does not show a known or transient cause.

If you cannot decide whether the PR causes the failure, tell the user.
Do not open a bug report until the user agrees that the failure is out
of scope.

## Retry a job

Retry only the failed job, not the whole pipeline. Tell the user which job
you retried and why.

If the retry fails with the same error, treat the cause as unknown. Do not
retry the same failure a second time.

## Open a bug report for an unknown cause

Open a bug report only for a failure outside the scope of the PR. A bug
report for a defect that the PR introduces sends other developers after
a problem that the PR must fix.

Open the bug report where the project instructions say, for example in
`AGENTS.md`, `CLAUDE.md`, or `CONTRIBUTING.md`. Without such an
instruction, open an issue in the repository that hosts the PR.

Search the open and closed issues first. If an issue already describes the
failure, add a comment with the new occurrence instead of a new issue.

The bug report contains:

- the name of the job and a link to the failed run
- the commit
- an excerpt of the log with the first error
- the causes that you ruled out, with the evidence.

Remove tokens, passwords, and other secrets from the log excerpt. Give the
user the link to the bug report. Keep following the other jobs.

## Report a failure that the pull request causes

Do not change the code, push a commit, or retry the job. Report to the
user:

- the name of the job and a link to the failed run
- the first error
- the file and line in the PR that cause the error.

Keep following the other jobs.

## Finish

Stop when every pipeline of the head commit has ended. Report to the user:

- the final state of each pipeline
- the jobs that you retried
- the bug reports that you opened or commented on
- the failures that the PR causes.
