# How does jalon land a change where a rule requires a pull request: by a push of the tested head, by GitHub's merge, or not at all?

Decision 92, closed 2026-12-19. Issue: https://github.com/picosam/jalon/issues/92

## Rulings

The maintainer's words, each with the clock read after it, quoted with the options put in the ruling comment on #92: https://github.com/picosam/jalon/issues/92#issuecomment-7871277261

- 2026-12-19 17:13:55 UTC, how jalon lands a change where a repository's rule requires a pull request and an approval: "Push the tested commit (Recommended)"
- 2026-12-19 17:13:55 UTC, filing this issue: "File it (Recommended)"

What jalon states as lost in the way ruled, from the runs of 2026-12-19 on #81 (https://github.com/picosam/jalon/issues/81#issuecomment-7866456952 and https://github.com/picosam/jalon/issues/81#issuecomment-7871229550):

The push needs an approval GitHub counts: a second account's, or one left by a workflow the repository's owner allows. Where a rule requires an approval and the repository has neither, GitHub refuses the push and jalon lands nothing there.

Under a rule that requires signed commits GitHub refuses an unsigned head: the head is signed before it is tested, and `jalon land` signs nothing.

GitHub's approval is not tied to one commit: it outlived a rebase that kept the diff. The commit an approval was given for is stated by the comment `jalon status review` writes, and by nothing of GitHub's.

A rule's `allowed_merge_methods` does not refuse a pushed head.

## Would overturn

- **The push of the tested head.** Not taken: "GitHub's merge button", where GitHub writes the landed commit, the three statuses stay on a commit outside the default branch, and the ruling "Local commit, tested first (Recommended)" of 2026-11-29 (#31) is reopened; "Not at all", which four accepted pushes contradict; "Rule later", which kept #81's fifth line open until its fourth is complete. Overturned by a measurement in which GitHub refuses the push of a head that is one commit on the default branch, holds its required checks and is approved by a second account; or by a team's rule that no push can meet, such as a merge queue, found in #81's three changes. Not measured when ruled: an approval by a second account, a rule with required reviewers or code owners, a merge queue, a signed head, and GitHub's merge under an approval in an organisation.
