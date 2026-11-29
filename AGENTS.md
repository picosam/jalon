# Working in this repository

This file is for whoever works here, a person or an agent. The README says
what jalon does and where it stops; this file says how a change here is
proved and judged, and how it is merged. Every rule in it is one the
maintainer has ruled. In the checkout, `jalon` is run as
`uv run --python 3.15 jalon`.

## What proves a change

The commands under `[tests]` in `jalon.toml`: the suite in the checkout, the
same suite in a clone made from a local path, and an export of the tracked
files through the leak check. `jalon status tests <n>` runs them at pull
request `<n>`'s head commit, as the default branch declares them, and posts
`jalon/tests`; the pull request states what each printed.

## How a change is named

A pull request's title and a commit's subject read
`<type>[(<scope>)][!]: <subject>`, with a type `jalon.toml` declares under
`[commits]`; the README's "Checking commits" lists the types. `jalon/title`
and this clone's hooks check it.

## The rules a review holds a change to

1. jalon's part of a scan ends where the README's section "Where jalon's part ends" says; what lies past it is not held against a change.
2. Only a missed "Done when" line or a broken rule of this file blocks a change; anything else is a note, and a clean verdict may carry notes.
3. A test is shown failing without its fix for the answer to a review finding or to a defect a live run showed, once, and for nothing else.
4. New code is asked first: the issue says what new code the work needs and why nothing existing serves, or that it needs none.
5. Python 3.15 and the standard library only: no runtime dependency.
6. Every change goes through an issue and a pull request, small ones included.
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

Once a pull request is open, the maintainer is asked what it passes: no read, one read, or left open. Whoever built it says which it advises, and why.

A change reaches `main` as one commit. Where its branch holds more, whoever built it squashes them into one before the last test run and pushes that commit to the branch with `jalon push --force-with-lease`. The maintainer grants that forced push for the branch of one's own pull request, and for nothing else.

`jalon status review <n> --word "<words>"` posts `jalon/review`. It is run only on the maintainer's word, given for that pull request at that head, and it quotes the words on the pull request.

On that same word, once the three statuses are on the head, whoever built the change pushes the head commit to `main`: `jalon push origin <sha>:refs/heads/main`. GitHub then shows the pull request as merged, deletes its branch and closes its issue. No merge is armed, and none is run from the pull request.
