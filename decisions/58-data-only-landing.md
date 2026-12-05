# How does a commit that touches only a declared data folder land on `main` with no pull request?

Decision 58, closed 2026-12-05. Issue: https://github.com/picosam/jalon/issues/58

## Rulings

The maintainer's words, each with the clock read after it. The first five are quoted with the options put in the ruling comment on #58: https://github.com/picosam/jalon/issues/58#issuecomment-7436688567

- 2026-12-05 10:18:46 UTC, whether the first such landing is made by hand or by a new command: "By hand first; I'm assuming all those commands will be built at some point though."
- 2026-12-05 10:18:46 UTC, on which protected branch it lands, and which folder is data there: "jalon's own main (Recommended)"
- 2026-12-05 10:21:34 UTC, which commit is the first: "Today's rulings (Recommended)"
- 2026-12-05 10:21:34 UTC, on whose word `jalon/review` is posted on a commit no pull request holds: "Your word each time (Recommended)"
- 2026-12-05 10:45:45 UTC, filing this issue and #59, the task issue that writes what the rulings change in `jalon.toml` and `AGENTS.md`: "File both (Recommended)"
- 2026-12-05 15:42:41 UTC, closing this issue as completed once #59's pull request, #60, had landed: "Close #58 (Recommended)"

## Would overturn

- **By hand first.** Not taken: "Build the command now", an exception to rule 7 of about 60 changed lines and 150 of tests, written before the step had been done once. The command is built after the third hand run, or sooner on the maintainer's word: that follows this ruling and does not overturn it. Overturned by a hand run that shows a step cannot be done reliably by hand.
- **jalon's own `main`, with `decisions/` as its data folder.** Not taken: "A throwaway repository", a rehearsal that rule 7 does not count as real work; "Wait for first adoption", which kept #1's third "Done when" line open. Overturned if a commit that touches only `decisions/` is found to need what only a pull request gives it.
- **This issue's record as the first such commit.** Not taken: "Next decision that closes", which kept #1's third line open until another decision of this repository closed. Overturned only if this record cannot land by hand; the next decision that closes is then the first.
- **The maintainer's word for `jalon/review` on each such commit.** Not taken: "A standing grant now", `AGENTS.md` saying such a commit takes `jalon/review` with no read and no word each time. Overturned when a data commit must land by a job that no person attends: the grant is put again when the command is built.
- **Two issues.** Not taken: one issue holding both the rulings and the change they make. A record is written only for a decision issue closed as completed, and an issue's own pull request closes it, so the change could not carry the record. Overturned if a decision's record can be written before its issue closes.
