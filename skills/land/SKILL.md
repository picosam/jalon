---
name: land
description: "How a change reaches the default branch under jalon: the hooks, the pull request, its statuses, its review, the landing, and what follows it. It grants nothing: a step that needs a permission waits for the project's own dated grant."
when_to_use: "Load before you open a pull request in a repository that holds a `jalon.toml`, post its statuses, ask how it is reviewed, squash or land it, open or land one that closes no issue, finish or deploy after it, place or check the clone's git hooks, or land a data commit."
---

# land: from a finished branch to the default branch

This text gives the mechanics of the jalon release it ships with. A project
copies it unedited. It grants no permission and holds no project's value.

## What the project gives

The project's file is the instruction file at the top of the repository
(`AGENTS.md` or `CLAUDE.md`), with any file it names for this. Read there:

- how `jalon` is run, at which pinned version: every `jalon` below is run so;
- the lines of the three hooks;
- the maintainer: whose word lands a change;
- the reviewer, model, effort and rounds of each review depth, and the paths
  always reviewed at `full`;
- the grants below, each with its conditions.

Read in `jalon.toml`, as the default branch holds it: `[tests]`, where the
tests run and which commands they are, and `[commits]`, the subject's
vocabulary and the data folders. Ask for a value neither file holds; never
fill it in from this text or from another project.

Each `gh` call below names the project's repository, its host included, read
from the checkout with `GH_REPO` left out, as jalon's own calls do:

    repo=$(env -u GH_REPO gh repo view --json url --jq .url)

## Grants

A step marked **Grant** applies only where the project's own file grants it,
with who granted it and the date. Where the file holds no such grant, stop at
the open pull request, say which grant is missing, and ask the maintainer.
This text is never that grant, nor is a grant in another project or an answer
given for another pull request. Grants add up and none replaces another: every
`jalon land` below needs the grant for landing. An unmarked step is the
author's own work, and takes whatever the project's rules ask first.

## The hooks

**Grant: hooks.** git clones no hook. A clone places three, as executable
files in the folder `git rev-parse --git-path hooks` prints, which its
worktrees share, each with the lines the project's file gives:

- `commit-msg` runs `jalon commit message "$1"`: the subject against
  `[commits]`;
- `pre-commit` runs `jalon commit branch`: a commit on the default branch
  touches data folders only;
- `pre-push` runs `jalon leak pre-push "$@"`: the leak check, which passes a
  push GitHub says goes to a private repository.

The first two read `jalon.toml` as `HEAD` records it, not as the default branch
holds it. git runs one file for each name: a file placed over another tool's
hook removes that hook.

## The pull request

1. Push the branch with `jalon push origin <branch>`, then
   `jalon open <issue> --title "<title>" --body-file <file>`.
2. In a clean checkout at the pull request's head, after `git fetch origin`:
   `jalon status tests <n>`, then `jalon status title <n>`.
3. The review and the landing each wait for their grant, below.

The tests that judge a pull request are the default branch's `[tests]`: one
that changes that list is not tested by its own.

On a repository GitHub does not report as `PRIVATE`, jalon's commands check the
titles, bodies and comments they send against the private list. What is sent by
hand they never see: `jalon leak text < <file>` checks it.

## The review

**Grant: review.** The depth is the issue's label, `none`, `quick` or `full`,
raised to `full` where the change touches a path the project always reviews
so. Each round is one run, on the terms the grant sets:

    jalon review <n> --model <model> --effort <effort>

It posts its record on the pull request and no status. A finding you hold to
be wrong gets one reply under the same grant, before any fix, since a reply
needs the head that was reviewed: `jalon review <n> --reply <file>`. It resumes
the reviewer and posts the exchange. jalon takes no second reply on a finding:
one that still stands is left to the maintainer, as the posted record says.

**Grant: no review.** Landing a head no review has read, whether its label is
`none`, the maintainer answered "no review", or a fix followed the last round.

## One commit on the base branch

`jalon land` takes a head that is one commit on the base branch's commit at
`origin`. Where the branch holds more, or the base branch has moved:

**Grant: force push.** It says whose branch may be pushed so.

    git fetch origin
    git reset --soft "$(git merge-base origin/<base> HEAD)"
    git commit -F <message file>
    git rebase origin/<base>
    jalon push --force-with-lease --force-if-includes origin <branch>

In that order: a rebase before the squash drops what a merge commit alone
holds. After a fetch, `--force-with-lease` alone overwrites a commit someone
else pushed to the branch; with `--force-if-includes` git refuses. Do it before the last test run. A status belongs to a commit: the new
head carries none, so post `jalon/tests` and `jalon/title` again.

## The landing

**Grant: landing.** It says who lands and on whose word. `<sha>` is the full id
of the head that word was given for:

    jalon status review <n> --word "<the maintainer's words>" --head <sha>
    jalon land <n> --head <sha>

Each refuses a head that is not `<sha>`: a push after the word moves the head,
and the word does not cover the new one. `jalon land` pushes nothing unless
the newest `jalon/tests`, `jalon/title` and `jalon/review` on the head are each
`success`. It does not read who posted them, so one posted by hand passes for a
run that never was. Its exit code says what happened:

| Exit code | The head | Next |
|---|---|---|
| 0 | landed, the clone tidied | nothing |
| 1 | not pushed, or git gave the push as failed | read the refusal; land again only once `git ls-remote origin refs/heads/<base>` shows the head is not there |
| 3 | landed, the clone not tidied | never land it again; `jalon finish <n>` once the cause it names is gone |

With a linked worktree, two shapes give a 3 at every landing: run in the
checkout that holds the pull request's branch while another holds the base
branch, and run in the checkout that holds the base branch while another holds
the pull request's branch. Once GitHub shows the pull request as merged:

1. in the checkout that holds the pull request's branch, `git switch
   --detach`, which leaves its files as they are;
2. `jalon finish <n>`, in the checkout the landing was run in.

A base branch held by another checkout stays where it was until that checkout
brings it to the remote's commit.

## A failed or absent test status

**Grant: test exception.** `jalon land <n> --head <sha> --no-statuses` lands a
head whose newest `jalon/tests` is `failure`, or that holds none, under every
condition this grant sets, and still by whom and on whose word the grant for
landing says. The command skips the read of all three statuses,
`jalon/title` and `jalon/review` included. This prints them, with the head:

    gh pr view <n> --repo "$repo" --json headRefOid,statusCheckRollup --jq '.headRefOid, (.statusCheckRollup[] | "\(.context) \(.state)")'

`jalon/tests` stays as it is. Where a rule of GitHub's requires it, GitHub
still refuses the push.

## A pull request that closes no issue

**Grant: no issue.** `jalon open` takes an issue's number, so once
`jalon push origin <branch>` has sent the branch, open it with
`gh pr create --repo "$repo" --head <branch>`: without `--head`, `gh` can push the branch
itself, past the leak check. `jalon review` refuses a pull request that closes
no issue: it lands on the grants for landing and for no review too, or gets an
issue through the `scope` skill.

## The deploy

**Grant: deploy.** jalon deploys nothing. After a landing, run the command the
project's file gives, for the changes and from the checkout it names.

## A data commit

**Grant: data commit.** Without it, the change goes through a pull request. A
commit that touches only data folders `[commits]` declares lands with none. It
is one commit on the default branch's head, and
`git show --format= --name-only --no-renames <sha>` prints paths in those
folders only. No command of jalon's posts its statuses, so by hand:

1. `jalon push origin <sha>:refs/heads/<branch>`, a branch of its own: GitHub
   takes no status on a commit it has never received.
2. Post each status on the terms the grant sets, its records included, the
   host, owner and name being those of `$repo`:
   `gh api --hostname <host> repos/<owner>/<name>/statuses/<sha> -f state=success -f context=<status> -f description="<text>"`
   - `jalon/tests` stands for the `[tests]` commands, passed in a clean checkout
     at that commit;
   - `jalon/title` for the commit's subject, checked against `[commits]`;
   - `jalon/review` for the maintainer's word for that commit.
3. `jalon push origin <sha>:refs/heads/<default branch>`.
4. Once the default branch holds it, `jalon push origin --delete <branch>`.
