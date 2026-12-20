# Working in this repository

This file is for the agent that works here. The README says what jalon does
and where it stops; this file says how a change here is proved and judged,
and how it is merged. A reviewer holds a change to its rules and to no
instructions outside it. Every rule in it is one the maintainer, the
repository's owner on GitHub, has ruled, and its rulings and grants date from
2026-11-29 on. In the checkout, `jalon` is run as
`uv run --python 3.15 jalon`.

## What proves a change

The commands under `[tests]` in `jalon.toml`: the suite in the checkout, the
same suite in a clone made from a local path, and an export of the tracked
files through the leak check. `jalon status tests <n>` runs them at pull
request `<n>`'s head commit, as the default branch declares them, posts
`jalon/tests`, and states in one comment on the pull request the last line
each printed and its exit code, with the lines of each file the change
touches before and after.

## How a change is named

A pull request's title and a commit's subject read
`<type>[(<scope>)][!]: <subject>`, with a type `jalon.toml` declares under
`[commits]`, or, where it names none, one of the default list in
`src/jalon/commit.py`. `jalon/title` and this clone's hooks check it. A clone
places three hooks, as executable files in its hooks folder:

    # .git/hooks/commit-msg
    #!/bin/sh
    # Placed by hand until jalon installs its own hooks: the commit rules jalon.toml declares at HEAD.
    exec uv run --quiet --python 3.15 --project "$(git rev-parse --show-toplevel)" python -m jalon commit message "$1"

    # .git/hooks/pre-commit
    #!/bin/sh
    # Placed by hand until jalon installs its own hooks: the commit rules jalon.toml declares at HEAD.
    exec uv run --quiet --python 3.15 --project "$(git rev-parse --show-toplevel)" python -m jalon commit branch

    # .git/hooks/pre-push
    #!/bin/sh
    # Placed by hand until jalon installs its own hook: the leak check on every push.
    exec uv run --quiet --python 3.15 --project "$(git rev-parse --show-toplevel)" python -m jalon leak pre-push "$@"

## The rules a review holds a change to

1. jalon's part of a scan is which bytes gitleaks is handed, decoded how, and under what name; what gitleaks reads of them and matches is not held against a change.
2. Only a missed "Done when" line or a broken rule of this file blocks a change; anything else is a note, and a clean verdict may carry notes.
3. A test is shown failing without its fix for the answer to a review finding or to a defect a live run showed, once, and for nothing else.
4. New code is asked first: the issue says what new code the work needs and why nothing existing serves, or that it needs none.
5. Python 3.15 and the standard library only: no runtime dependency.
6. Every change goes through an issue and a pull request, small ones included, but one: a commit that touches only a data folder `jalon.toml` declares, which lands as "How a data commit lands" says.
7. A step is done by hand three times, on real work, before the command that does it is written.
8. A tag and a release are cut only on the maintainer's word.
9. Every piece of the build pushes through `jalon push`.
10. Every title, body and comment sent to this repository by hand passes `jalon leak text` first, as the very file that is sent.

## What a review does not report

- What a required status already shows.
- What the README states as a limit.
- What needs whoever runs jalon to work against themselves: a git setting, a ref name or a folder name that ordinary work does not produce. A private name that reaches GitHub by an ordinary slip stays reportable.

## How a change is merged here

`jalon status tests <n>` and `jalon status title <n>` post `jalon/tests` and `jalon/title`.

The statuses and the review of a pull request are run by `main`'s jalon, not by the pull request's own: in the checkout at its head, after `git fetch origin`, `jalon status` and `jalon review` are run as `uvx --python 3.15 --from "git+https://github.com/picosam/jalon@$(git rev-parse refs/remotes/origin/main)" jalon`.

Once a pull request is open, the maintainer is asked what it passes: no review, one review, or left open. Whoever built it says which it advises, and why.

The answer "one review" is an agent-relayed review window for that pull request at that head. Whoever built the change runs `jalon review <n> --model <model> --effort <effort>` once, with the model and effort put to the maintainer in that same question. On a verdict `jalon review` posts the record on the pull request itself, as written, after the private list.

Whoever built the change and holds that a finding of that review is wrong may reply to it once, at the same head, with `jalon review <n> --reply <file>`, each reply in the file naming its finding: the reviewer answers in that review's own thread that the finding stands or is withdrawn, and the reply is posted beside its answer as one comment. A finding that still stands after its reply goes to the maintainer, who settles it; jalon takes no second reply on it.

A record the private list refuses is not edited and not posted another way: the reviewer's words are not the author's to change.

A change reaches `main` as one commit. Where its branch holds more, whoever built it squashes them into one before the last test run and pushes that commit to the branch with `jalon push --force-with-lease`. The maintainer grants that forced push for the branch of one's own pull request, and for nothing else.

    git reset --soft "$(git merge-base origin/main HEAD)"
    git commit
    jalon push --force-with-lease origin <branch>

`jalon status review <n> --word "<words>" --head <commit>` posts `jalon/review`. It is run only on the maintainer's word, given for that pull request at that head, and it quotes the words on the pull request. `<commit>` is the full id of the pull request's head that word was given for, here and in `jalon land`. Where either command refuses a head that is another commit, nothing is posted or pushed, and the new head goes back to the maintainer.

On that same word, once the three statuses are on the head, whoever built the change runs `jalon land <n> --head <commit>`: it refuses a head that is not that commit, or not one commit on `main`, pushes the head commit to `main` through `jalon push`, and runs `jalon finish <n>` at once, without waiting for GitHub. GitHub then shows the pull request as merged, deletes its branch and closes its issue. No merge is armed, and none is run from the pull request.

## How a data commit lands

A commit that touches only a data folder `jalon.toml` declares, `decisions/` here, lands with no pull request. It is one commit on `main`'s head: `git show --format= --name-only --no-renames <sha>` prints paths in a data folder only.

No command of jalon's posts a status on a commit that no pull request holds, or lands one. Until one does, its statuses and its comments are posted by hand: each status with `gh api repos/picosam/jalon/statuses/<sha>`, each comment on the commit itself, and each description and comment passed through `jalon leak text` first, as rule 10 says.

Before any status or comment is posted on it, the commit is pushed through `jalon push` to a branch of its own, since GitHub refuses both on a commit it has never received: `jalon push origin <sha>:refs/heads/<branch>`.

- `jalon/tests`, once each command under `[tests]`, as `main` declares them, has passed in a clean checkout at that commit, with `main`'s jalon first on `PATH`; one comment on the commit states the last line each printed and its exit code.
- `jalon/title`, once the commit's subject has passed the private list (`jalon leak text`) and the vocabulary `jalon.toml` declares under `[commits]`.
- `jalon/review`, only on the maintainer's word for that commit, quoted in a comment on the commit.

Once the three are on it, the commit is pushed to `main` through `jalon push`: `jalon push origin <sha>:refs/heads/main`. Once `main` holds the commit, its branch is deleted through `jalon push`: `jalon push origin --delete <branch>`.
