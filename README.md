# jalon

jalon carries a piece of work from a scoped GitHub issue to a merged, deployed
change. GitHub is the record and the gate; jalon is thin commands over `gh`
and git, and two skills.

It needs Python 3.15, `gh`, git and gitleaks, and has no other dependency;
`jalon review` also needs the Codex CLI.

Taking jalon on starts with [`docs/adopting.md`](docs/adopting.md).

A `gh` call that fails on a dropped connection (a reset, a timeout, a failed
name lookup) and names no HTTP status or GraphQL error is run again, after 2
then 4 seconds, up to three runs in all, with one line on standard error for
each new run; the last failure is refused as before. A call that files an
issue, sets its parent or a blocker, posts a comment, opens a pull request
or makes a linked branch is run once: the first run may have reached GitHub,
and a second could add the same thing twice. A call that posts a status is run once too: sent again, it
could land after a newer status for the same commit and context.

## What is here so far

| Piece | What it does |
|---|---|
| `skills/scope/` | The `scope` skill: narrows a conversation to one issue an agent can pick up, with nine sections, a checkable "Done when" and a review depth. |
| `skills/land/` | The `land` skill: tells an agent how a change reaches the default branch: the hooks, the pull request, its statuses, its review, the landing and what follows it. A project copies it unedited. It grants no permission. Each step that needs one (for example, landing with no review or landing with a failed test status) applies only where the project's own instruction file grants it, with who granted it and the date. Where the file holds no such grant, the agent stops at the open pull request and asks. It names no project's value: the reviewer, the pinned version and the like are read from the project's own files. |
| [`docs/adopting.md`](docs/adopting.md) | The adoption page for someone who wants a repository's changes to land through jalon. It says what every repository has to meet, what applies only in some cases, what a repository declares itself, what a landed change shows and does not show to someone who did not build it, and how a repository is moved across. It grants no permission, and names no reviewer, no product and no model. |
| [`docs/landing-template.md`](docs/landing-template.md) | A form to copy into the repository and fill in: the local file that holds what the `land` skill leaves to the project, which is each permission and the project's own values. As shipped it grants nothing: each of its nine permissions reads "no grant here" until it is filled. It names no reviewer, no product and no model. |
| `jalon park file` | Files one issue, after checking the nine sections. The check catches a forgotten section or "Done when" line; it is not a guard against hidden or oddly formatted text, and a person approves every issue before it is filed. Without `--repo` it files into the checkout's repository, host included, read with `GH_REPO` left out. ["What `park file` asks of GitHub"](#what-park-file-asks-of-github) lists its `gh` calls. |
| `jalon park close` | Records a decision GitHub shows closed as completed: its record in `decisions/` at the top of the checkout, with one line in `decisions/index.jsonl`. It refuses an open issue and changes nothing on GitHub. A decision it replaces loses its record through `git rm` on `decisions/<number>-*.md`, whose own lines say what was removed; a removal is left staged, and if git refuses, jalon stops and writes no record. A close that finds a record (or its `.part` file) or a line already there for the decision refuses and names it; a person reconciles it with git. With `--repo`, the repository the issue was closed in, it refuses one that is not the checkout's. A line of the index whose link names another repository refuses, but for a link naming a former name of the repository, which passes where GitHub resolves it to this repository (`gh api repos/<owner>/<name>`); a link that resolves elsewhere or not at all still refuses. |
| `jalon leak text\|dir\|commits` | Refuses a text, a folder or a range of commits that holds a secret or a name on the machine's private list. In a folder: every text file's content, every file name and link target. In commits: the objects a push of them would send, each read whole as git stores it, with no patch in between: each new file, every path of each commit, and each commit's or tag's own text. A file that is not text is named in the output as not read. |
| `jalon push` | `git push` with that check forced on, on what the destination does not hold, ref names and tags included; an option that skips hooks is refused, and the repository's own pre-push hook still runs. |
| `jalon status tests\|title\|review` | Posts `jalon/tests`, `jalon/title` or `jalon/review` on a pull request's head commit: the tests the default branch declares in `jalon.toml`, run in this checkout, then one comment of the last line each printed; the title against the private list and the declared vocabulary; or the maintainer's word, quoted in a comment. |
| `jalon commit message\|branch` | git's `commit-msg` and `pre-commit` hooks: a commit's subject against the vocabulary `jalon.toml` declares, and a commit on the default branch against its data folders. |
| `jalon start` | Checks out an issue's linked branch in this checkout, making it if the issue has none, after refusing an issue with no "Done when"; records on the issue when its criteria were read. |
| `jalon open` | Opens one ready pull request from the branch `HEAD` is on, against the default branch, with a body that opens with the line closing its issue; on a repository that is not private the title and the body pass the private list first. It refuses a branch `origin` does not hold at `HEAD`'s commit, pushes nothing and posts no status. |
| `jalon land` | Pushes an open pull request's head commit to its base branch through `jalon push`, after refusing a head that is not one commit on the base branch's commit at `origin` and a head whose newest `jalon/tests`, `jalon/title` and `jalon/review` are not each `success`, then runs `jalon finish` at once, without waiting for GitHub. With `--no-statuses` it does not read those statuses. It posts no status. |
| `jalon finish` | Deletes a merged pull request's branch in this clone, or, run by `jalon land`, the branch of one it has just pushed, and brings the clone onto the base branch at the remote's commit, after refusing a branch that is not the pull request's head; changes nothing on GitHub. |
| `jalon review` | Runs one review of a pull request here, in a fresh clone at its head with the issue it closes beside it, prints the report and its verdict, keeps the round's record and posts it as one comment on the pull request; posts no status. |
| `jalon onboard` | Measures the checkout's repository read-only and prints its figures and what it lacks before it can take jalon on: its settings on GitHub, the clone's hooks, how its changes land month by month and over one period, and one proposal. It fetches nothing and writes nothing, here or on GitHub. |

## The private list

Nothing private may reach a public repository: not in a file, a commit
message, an author line, or an issue jalon files. The check is gitleaks with
one rule file kept outside every repository, `~/.config/jalon/private.toml`
(or the file `JALON_PRIVATE_LIST` names): gitleaks' default rules plus the
owner's own names. Only that file can set a finding aside: a `gitleaks:allow`
comment is ignored, and so is a `.gitleaksignore`, in the working folder or
in what is scanned. A
machine without that file cannot send anything to a public repository
through jalon. A repository is public unless `gh api repos/<owner>/<name>
--hostname <host> --jq .visibility` prints `private`. The call goes over REST,
so it works where GraphQL is refused, as in a Claude Code cloud session.
A push's destination is asked of GitHub only when it is written as an
address, `<scheme>://…` or `user@host:path`. Any other is scanned without
asking: a folder named `team/records` would be read as a repository of
that name. An address that does not come down to an owner and a name on a
host, such as a `file://` folder, is public too, and nothing is asked.
A list that extends another file names it by its full path: jalon runs
gitleaks from a folder of its own, where a relative path is not found, and a
folder or a push is then refused, clean or not.

### Where jalon's part ends

jalon decides three things about a scan: which bytes gitleaks is handed,
decoded how, and under what name.

- **Which bytes.** In a folder: every file, every name and link target. In a
  push: every file it sends, every path of each commit, each commit's and
  tag's own text, and each ref's name.
- **Decoded how.** Bytes that decode as UTF-8, or as UTF-16 when they open
  with its byte-order mark, are handed on decoded, after one line break.
  Bytes that do not decode are handed on as they are. A file is named in the
  output when its bytes do not decode, or hold a NUL: it may not be text.
  All of this goes by the bytes alone: an archive that happens to decode is
  handed on as a text is, and a UTF-32 text that opens with UTF-16's mark is
  decoded as UTF-16.
- **Under what name.** Each file goes to gitleaks under a number.

What gitleaks then reads of those bytes, and what it matches in them, is
gitleaks'. jalon makes no claim about it. Known with gitleaks 8.30.1:

- it reads a long text in blocks and matches inside each one: a name that
  lies across the end of a block is not matched. A text of some tens of
  thousands of bytes can be long enough;
- it skips, without a word, what it takes for a binary file by a signature.
  The line break jalon puts first is there for that: a text that opens with
  `%PDF`, `{\rtf` or `MZ` is read. A signature that sits further in still
  makes it skip the text: a tar archive's, 256 bytes into one;
- it matches every path in the list against the number a file is handed over
  under, never against the file's own path (see below);
- a rule's `keywords` can make it pass a spelling the rule's own pattern
  matches: seen with a Greek name written in the other letter case.

The line break has two costs. For bytes jalon decoded, a line number in a
refusal is one higher than in the file; for bytes handed on as they are it
is the file's own. And a rule anchored at the very start of a text no longer
matches there.

The check does not catch:

- a private fact told in other words, or a name that is not on the list;
- a file that is not text: an image, an archive, an office file, or a text
  in an encoding other than UTF-8, or UTF-16 with its byte-order mark. One
  whose bytes do not decode, or hold a NUL, is named in the output,
  `jalon: not read, as it is not text: '<name>'`; one whose bytes happen to
  decode without a NUL is not.
  The notice changes nothing by itself: such a file still goes to gitleaks,
  handed on as said above, the result is what gitleaks makes of it, and
  jalon does not check that. Archives are not opened: no member is taken
  out of one. In a push, a file that sits at several paths is named by one
  of them;
- what a rule finds by a file's path: gitleaks receives each text under a
  number, so that none of its own rules sets a file aside by its path, as
  they do a lock file, an `.svg` or `node_modules`. No rule with a path then
  works as written, whether the path stands alone or beside a pattern: not
  one of the list's, and not those of gitleaks' own that go by a file's name
  (with gitleaks 8.30.1, a password in a NuGet configuration and a PKCS12
  file pass). The same holds for a path in an allowance, and a path loose
  enough to match a number applies to the file handed over under it. A name
  is matched as text, in a file's path as in its content;
- a rule written for one shape of a commit's own text: a commit and a tag
  are read as git stores them, where the author's line opens with `author `;
  and a commit whose text is not UTF-8 is refused, clean or not;
- content stored with Git LFS: it goes to another server, past this check,
  and jalon does not look for its pointers. A pointer is one more text;
- in a folder, a name or a link target that is not UTF-8: it reaches gitleaks
  with `?` in place of each such byte. In a push, a path that is not UTF-8
  is refused;
- content the destination already holds, which a push does not send: the
  same file under a new name is not read again, though its new name is.
  What it holds is asked of git by the push's address. Where git would read
  that address as another one, a remote of that name or a rewrite rule,
  nothing counts as held and the whole push is scanned. A remote of the
  address's very name, set to list through a program of its own, is not
  seen: what that program lists counts as held;
- a push that SSH or git sends somewhere else than its address reads: by a
  port, a host alias or a rewrite rule. GitHub's answer is about the host,
  the owner and the name written in the address, which is not always the host
  git connects to, and a private one leaves that push unscanned;
- an issue's assignee, which `park file` sends unchecked: a GitHub login is
  public by nature;
- what a `pre-push` hook registered in git's configuration does
  (`hook.<name>.event`): git runs it before the check, and `jalon push`
  orders the repository's hook file only;
- git push options (`git push -o`), which `jalon push` passes to the
  destination unchecked;
- a `jalon` command that is not jalon: it is an ordinary Python program, so a
  `PYTHONPATH` that names a folder holding another `jalon` module, or a
  module named as one jalon imports, replaces that code before any check
  runs. The hook `jalon push` hands to git is isolated from that: it runs the
  jalon that wrote it, whatever the repository being pushed or the
  environment holds.

The commit scan can also refuse what a push does not send. It reads every
path of each commit it is given, those the destination already holds too: a
listed name in such a path refuses every push, until a commit renames it
away. It runs one `git ls-tree` per commit, so a first push of a long history
takes longer: about 10 seconds for 1,000 commits of 2,000 files. And
`jalon push` refuses a source written across lines, which git accepts: push
the commit's id.

`park close --replaces` checks nothing about the record it removes: it runs
`git rm` on `decisions/<number>-*.md` at the top of the checkout and shows
git's output. What git removes or refuses is git's to decide, in every state
of the checkout, and jalon looks at none of them: a file of that name that
is not the record, an edit that is staged, a file already gone from the
folder, a flag set on the index, a `decisions/` that is a link. Nor does
`park close`, with `--replaces` or without, look at where it writes: its
record and its index line go through a `decisions/` that is a link, wherever
it leads.

A deposit in a project's inbox folder is deleted with `rm`, once it is filed
or set aside: jalon has no command for it.

## What the merge gate enforces

The merge gate is three required statuses, `jalon/tests`, `jalon/title` and
`jalon/review`: GitHub requires them on a pull request's head commit, a new
head carries none until they are posted on it, and where the branch rule
accepts them from any app, as this repository's does, GitHub does not check
who posted them.

A change lands by a push of the pull request's head commit to the default
branch, once the three statuses are on that commit:

    jalon push origin <sha>:refs/heads/<default branch>

`jalon land <n>` makes that push, after refusing a head that is not one
commit on the default branch and, unless it is run with `--no-statuses`, a
head on which the newest status of any one of the three is not `success`,
and then runs `jalon finish <n>`: see "Landing a pull request".

A commit that touches only a data folder `jalon.toml` declares can land with
no pull request: the same push, of that commit, once the three statuses are
on it. No command of jalon's posts a status on a commit that no pull request
holds, so for now they are posted by hand; this repository's steps are in
`AGENTS.md`.

GitHub refuses that push while a required status is missing on the pushed
commit. It reads the pushed commit only: the commits under it need none. The
commit on the default branch is then the one that was tested, written by git
in the clone under the name and address its configuration sets; GitHub writes
none.

Measured on 2026-11-29 with git 2.54.0 and gh 2.106.0, on a private
repository of a personal account, under a branch rule that requires the three
statuses from any source, administrators included, and no pull request:

- a commit that carried no status, pushed to the protected branch, was
  refused: `3 of 3 required status checks are expected`;
- after the push of an open pull request's head that carried the three,
  GitHub showed the pull request as merged within five seconds: merged by the
  account that pushed, with the head itself as its merge commit. `jalon
  finish` then ran as after any merge. The same held for a branch of two
  commits with the statuses on the last only;
- where the repository deletes branches on merge, GitHub deleted the head
  branch one or two seconds after;
- on the default branch, the issue named after a closing keyword in the pull
  request's body was closed by the pull request, one second after the merge;
- one commit made by `git merge --squash`, with the head's tree, that was not
  the head, was accepted as well, and GitHub connected it to nothing: the
  pull request stayed open, its branch in place, and `jalon finish` refused.

So a branch of several commits that is to land as one is squashed on the
branch itself, which makes the one commit the pull request's head, and pushed
with a forced push of that branch before the statuses are posted. The steps
this repository follows are in `AGENTS.md`.

Measured with git 2.54.0, in a clone that has placed the hooks of "Checking
commits": `git merge --squash` on the default branch and then `git commit` is
refused by `pre-commit`, as any commit there is.

Its limits:

- a default branch that moved since the branch was cut: git refuses a push
  that is not a fast-forward, and the branch takes the default branch in
  before its last test run;
- GitHub keeps the merge button on a pull request's page, since a repository
  must allow one merge method. A merge made there is a commit GitHub writes,
  not git in the clone;
- the settings of a repository it relies on, and what GitHub answers to
  the push where a rule requires less than the three statuses or more, a
  pull request and an approval or signed commits among them, are told in
  "What jalon needs of a repository".

## What jalon needs of a repository

This section gathers, situation by situation, what a repository on GitHub
has to set for jalon's gate to hold. The three statuses are `jalon/tests`,
`jalon/title` and `jalon/review`. In every situation a change lands the same
way: `jalon land` pushes the pull request's head commit to the default
branch.

A rule on the default branch is set on GitHub either as a branch rule or as
a ruleset, of the repository or of its organisation. What matters is what
the rules that apply to the default branch require, together. `jalon
onboard` reads both, the branch rule and the rules that apply, and names
which entry of this section the repository is in, by the entry's title (see
"Measuring a repository"). It does not say whether the account that runs it
may bypass a ruleset.

A landing relies on two settings of the repository. A rule requires the
three statuses. And the repository deletes branches on merge: where it does
not, the head branch stays until it is deleted by hand.

### No rule requires the three statuses

The repository sets no rule on its default branch, or a rule that requires
none of the three statuses or only some of them, and no pull request.

GitHub refuses nothing for a status no rule requires. `jalon land` reads
the head's statuses and refuses unless the newest of each of the three is
`success`; a landing made with `--no-statuses`, or by a plain `git push` of
the head, passes that refusal. Not measured: no run of `jalon land` is
recorded here on a repository of GitHub's with no rule, or with a rule that
requires some of the three.

For each status no rule requires, the gate rests on the author's side alone:
the three hooks placed in the clone, and jalon's commands run in their
order, the refusal of `jalon land` among them. A status a rule does require
is still GitHub's to require. The three statuses and the comments are still
posted, and remain the record.

### The three statuses required, and no pull request

The repository sets a rule on the default branch that requires the three
statuses and no pull request. jalon's own repository has it, as a branch
rule that takes the statuses from any source and binds administrators too.

GitHub refused the push of a commit that carried none of the three statuses,
with the words "3 of 3 required status checks are expected", and accepted
the push of a head that carried the three. It then showed the pull request
as merged, with the head itself as its merge commit. Measured on 2026-11-29
on a private repository of a personal account, under a branch rule: the runs
are listed under "What the merge gate enforces". Measured again on
2026-12-19 on a private repository of an organisation, under a ruleset, one
run of each step: [its case 1](https://github.com/picosam/jalon/issues/81#issuecomment-7871229550).
A commit that carried two of the three and not `jalon/tests` was refused
too, on 2026-12-23, in the runs linked below.

The gate rests on GitHub's refusal of a commit that does not carry the three
statuses. Where the rule accepts them from any source, as in both runs,
GitHub does not check who posted them.

A rule may instead bind a required check to one app, and `jalon onboard`
does not read that binding. When measured for a check other than the three,
on 2026-12-19 on [a private repository of an
organisation](https://github.com/picosam/jalon/issues/81#issuecomment-7865985621),
a check bound to an app had run on each of 20 pushed heads before the push,
and the rule that requires it read `pass` on each.

The three statuses themselves were measured on 2026-12-23 on [a private
repository of a personal
account](https://github.com/picosam/jalon/issues/81#issuecomment-7990016899),
under a ruleset that binds each status to GitHub Actions, with one run of
each case:

- GitHub refused a push while any one of the three statuses came only from
  the account that wrote the commit, and accepted the push once GitHub
  Actions had posted all three. Because `jalon status` posts as the account
  that runs it, its statuses do not satisfy such a rule.
- The newest status under each name decides, whoever posted it. A later
  `failure` from the account that wrote the commit blocked the push, and a
  later `success` from that account did not let the push through.
- The rule names the app and not the workflow. A workflow that the commit's
  author added on that commit's own branch posted the three statuses without
  checking anything, and the push was accepted. Binding the rule to GitHub
  Actions therefore does not keep out an account that can push a workflow.

The same account wrote the commits and administered the rule. An app whose
key the author cannot use has not been measured.

### A pull request and an approval required

The repository sets a rule that requires a pull request and a count of
approving reviews of one or more. `jalon onboard` names this entry whatever
statuses are required with them, and its proposal says which are. In the
organisation's run of a workflow's approval, below, the rule required the
three statuses and one check of a workflow's; in the personal account's,
that check and none of the three; and on the repository read for the
bypass, one check bound to an app and none of the three. For a status no
rule requires, what "No rule requires the three statuses" says of it holds
here too.

The push is still how a change lands, as
[decision 92](decisions/92-landing-under-a-required-pull-request.md) rules
from the runs of 2026-12-19 on private repositories of
[a personal account](https://github.com/picosam/jalon/issues/81#issuecomment-7866456952)
and of [an organisation](https://github.com/picosam/jalon/issues/81#issuecomment-7871229550),
one run of each step. The push needs an approval GitHub counts: without one
GitHub refused it in both, with the words "New changes require approval from
someone other than the last pusher.", and jalon lands nothing there. So the
gate rests there on GitHub's refusal of a head with no approval it counts,
beside what it requires of statuses. What follows depends on where the
approval comes from, and on whether the rule binds the account that pushes:

1. The approval is a second account's. Not measured.
2. The approval is left by a workflow the repository's owner allows. The
   repository, or its organisation, has to let workflows approve pull
   requests (the setting `can_approve_pull_request_reviews`); a new
   repository of a personal account has it off. Measured on 2026-12-19, in
   the two runs linked above (the organisation's, in its cases 2 to 4):
   GitHub accepted the push of the approved head and showed the pull request
   as merged, with the head as its merge commit. The review names the
   workflow's account, so no person's approval is attested by it. jalon
   ships no such workflow.
3. The account that pushes may bypass the rule. Read on 2026-12-19 on
   [a private repository of an organisation](https://github.com/picosam/jalon/issues/81#issuecomment-7865985621):
   GitHub judged each of 21 landings `bypass`, 20 of them a pushed head and
   one a squash GitHub made, the rule that requires a pull request reading
   `fail` on each, and none of the 21 pull requests holding a review. The
   bypass covered the ruleset that held that rule and no other: a required
   check bound to an app, in a second ruleset the account could not bypass,
   read `pass` on each of the 21, and had run on each of the 20 pushed heads
   before the push. So a rule the account may bypass refuses it
   nothing, and for that rule the gate rests on the author's side, as under
   "No rule requires the three statuses"; a rule it may not bypass still
   binds it.

GitHub's approval is not tied to one commit: it outlived a rebase that kept
the diff. So the commit an approval was given for is stated by the comment
`jalon status review` writes, and by nothing of GitHub's. The three statuses
do not outlive a rebase: GitHub reads a required status on the commit
pushed. And a rule's allowed merge methods do not refuse a pushed head: a
rule that allowed squash merges only accepted it. Both measured on
2026-12-19 on the organisation's repository, in the run linked above (the
rebase in its cases 3 and 4).

### Signed commits required

The repository sets a rule that requires signed commits, beside any of the
rules above.

GitHub refuses the push of an unsigned head, with the words "Commits must
have verified signatures.". Measured on 2026-12-19 on a private repository
of an organisation, one run: [its case 5](https://github.com/picosam/jalon/issues/81#issuecomment-7871229550).
A signed head: not measured.

The gate rests there on GitHub's refusal of an unsigned head. The statuses
sit on the commit that was tested, and `jalon land` signs nothing: the
author signs the head before it is tested.

### Not supported, or not measured

Not supported: GitHub's own merge of the pull request, by its button. A
merge made there is a commit GitHub writes, not the commit that was tested,
and decision 92 did not take it. It is not measured either under a rule that
requires an approval, by any merge method: the one squash GitHub made among
the 21 landings above was judged `bypass`, on a pull request with no review.

Not measured: an approval by a second account; a rule with required
reviewers or a code owner's review; a rule that requires a pull request
with a count of approving reviews of zero; a signed head under a rule that
requires signed commits; a review left by a code-review app, counted as an
approval; the three statuses bound to an app whose key the author cannot
use; a merge queue; and a plan of GitHub's that cannot set a rule.

`jalon onboard` names this entry where a rule requires a pull request and
the count of approving reviews it asks for is zero, whatever required
reviewers or code owner's review the rule holds beside that count, and where
a rule that applies is of a type this section holds no measurement for; it
prints each such type.

## Starting an issue's work

`jalon start <n>` begins the work of issue `<n>` of the checkout's repository
(read with `GH_REPO` left out) on the issue's linked branch, in the checkout it
runs in, a linked worktree included.

It reads the issue and the repository's default branch in one
`gh api graphql` call, and refuses, making no branch and posting nothing, an
issue that is not open, one whose body has no `## Done when` section, and one
whose "Done when" holds no list line outside fenced code. The section ends
at the next level-one or level-two heading; an HTML block in it, `<pre>`
included, is read as text. An issue with more than one
linked branch is refused too, naming them. The issue's linked branches are
those GitHub lists and the head branch of each open pull request whose head
and base are both this repository and that GitHub records as closing the
issue: measured on 2026-11-28 on
this repository's issue 15, GitHub stopped listing the issue's linked branch
once a pull request from it was connected to the issue by `Closes #15`, and
`gh issue develop --name` with that branch's name then tried to create it and
failed (`API returned empty branch name`, gh 2.106.0). So a branch known only
as such a pull request's head is checked out with `git fetch origin <branch>`
and `git switch <branch>`, not through `gh`. Measured with git 2.54.0, where a
tag has the branch's name and no local branch does, `git checkout` detaches
at the tag and `git switch` refuses; `jalon start` then stops before the
comment.

With no linked branch it makes one named `<n>-<name>`: `<name>` is the first
three words of the issue's title, lowercased, each a run of ASCII letters and
digits, joined by `-`. The name is not asked. Lowercased and joined, it can
spell what the title does not, so on a repository that is not private it
passes the private list with the comment below, before any branch is made.
Where the title holds no such word it
refuses; link a branch by hand with `gh issue develop`, and `jalon start`
reuses it. With one GitHub lists it reuses that branch. In both cases it runs `gh issue develop <n> --base
<default branch> --name <branch> --checkout`; a branch known only as an open
pull request's head is checked out with git, as above. Then it posts one
comment on the issue: the branch,
and the time the criteria were read as of, the body's last edit or, where it
was never edited, the issue's creation. On a repository that is not private
the comment, and the branch's name in it, passes the private list before the
branch is made or checked out; where the list refuses it, no branch is made,
nothing is checked out and nothing is posted. The
issue's own edit history then shows any later change to its criteria.

It prints one line for each of the `pre-push`, `pre-commit` and `commit-msg`
hooks that is missing or not executable at `git rev-parse --git-path
hooks/<name>`, and starts all the same. It does not read what a hook holds.

Read from `gh` 2.106.0's source, `pkg/cmd/issue/develop/develop.go`: given
`--name`, `gh` reuses an existing linked branch of that name in the same
repository, fetches the branch, and checks it out in this checkout with
`git checkout <branch>`, or `git checkout -b <branch> --track
<remote>/<branch>` where no local branch exists. Measured with `git checkout`
itself, git 2.54.0: it refuses a checkout whose uncommitted changes would be
overwritten and a branch checked out in another worktree, and carries other
uncommitted changes and untracked files onto the branch. A refusal there stops
`jalon start` before the comment.

## Opening a pull request

`jalon open <n> --title "<title>" --body-file <file>` opens the pull request
that closes issue `<n>` of the checkout's repository (read with `GH_REPO` left
out), from the branch `HEAD` is on.

It reads the repository's default branch (`gh repo view <address> --json
defaultBranchRef`), the commit `origin` holds the branch at (`git ls-remote
origin refs/heads/<branch>`) and the body file, as UTF-8. It sends one call,
`gh pr create --repo <address> --base <default branch> --head <branch> --title
<title> --body-file -`, whose body is the line `Closes #<n>`, an empty line,
then the file's text. The pull request is ready, not a draft, and its address
is printed. On a repository that is not private, the title and the whole body
pass the private list before anything is created; on a private one they are
sent unchecked.

It refuses, creating nothing, a `HEAD` on no branch, a `HEAD` on the default
branch, a branch `origin` does not hold at `HEAD`'s commit, whether it was
never pushed or holds another commit there, a body file it cannot read, and,
on a repository that is not private, a title or a body the private list
refuses.

Its limits:

- it pushes nothing: the branch is pushed first, with `jalon push`;
- it posts no status;
- it does not judge the title against the declared vocabulary: `jalon status
  title` does, once the pull request is open;
- it adds the closing line whatever the body file holds.

## Landing a pull request

`jalon land <n>` pushes pull request `<n>`'s head commit to its base branch
and then finishes its work in the clone it runs in. It is run on the
maintainer's word for that pull request at that head (`AGENTS.md`); nothing
in it knows the word.

It reads pull request `<n>` of the checkout's repository (read with
`GH_REPO` left out) with `gh pr view <n> --repo <address> --json
state,headRefOid,baseRefName`.

It refuses, exit 1 and pushing nothing, a pull request that is not open;
with `--head <commit>`, the full id of the commit approved, a head that is
not that commit, naming both; without it, it lands the head it reads; and,
after `git fetch origin`, a head commit whose parents are not exactly
one commit, the base branch's commit at `origin`, naming both commits: a
branch of more than one commit, squashed first as `AGENTS.md` says; one
built on another pull request's branch, which lands after that one; one on
an older commit of the base branch, which takes the base branch in and is
tested again; and a merge commit. The base branch's commit is read with `git
show-ref --verify --hash refs/remotes/origin/<base>`, as `jalon finish`
reads a branch.

After those refusals and before it pushes, it reads every page of the head
commit's statuses in one call, `gh api <path>/commits/<head>/statuses
--hostname <host> --paginate --slurp`. It looks at `jalon/tests`,
`jalon/title` and `jalon/review`; a status of any other context is not read
for this. The newest status of a context is the one created last
(`created_at`), and the one with the greatest `id` where two share a time:
the order GitHub lists them in does not decide. Unless the newest of each of
the three is `success`, it refuses, exit 1 and pushing nothing, and names
each of the three that is not, with its state (`failure`, `pending`,
`error`), or "none" where the commit carries no status of that context.
Where GitHub refuses the read, it refuses, pushing nothing, and says the
statuses were not read, with GitHub's words. With `--no-statuses` it makes
no such read and lands without it, and prints one line on standard error
saying that the three statuses of that head were not read: this is for a
repository that does not post the three.

It pushes the head commit through the code of `jalon push`, as `jalon push
origin <head>:refs/heads/<base>`. Where git or the remote refuses the push,
it exits 1 after git's own words, the base branch on the remote unchanged,
and runs nothing more.

It runs, last, `jalon finish <n>`, at once, without waiting for GitHub to
show the pull request as merged. Run so, `jalon finish` takes the pull
request as landed, whatever GitHub shows, where `origin`'s base branch is at
the pushed commit after its fetch, and its line says "landed" in place of
"merged"; run alone, it still refuses a pull request that is not merged.
`jalon land` then prints one line, the head commit landed on the base branch
and `jalon finish`'s line, and exits 0. Where `jalon finish` refuses, the
head is on the base branch and the clone is not tidied: it says so, the
landing first, then why, then the command to run once the cause is gone,
`jalon finish <n>`, and exits 3. That line does not begin with `refused:`,
which reads as nothing having changed.

So its exit code says what happened to the base branch:

| Exit code | The head | The clone |
|---|---|---|
| 0 | on the base branch | tidied |
| 1 | not pushed, or git gave its push as failed | as it was, but for the fetch |
| 3 | on the base branch | not tidied: `jalon finish <n>` is still to run |

With a linked worktree, two shapes give a 3 at every landing: run in the
checkout that holds the pull request's branch while another holds the base
branch, `git switch <base>` is refused; run in the checkout that holds the
base branch while another holds the pull request's branch, `git branch -D`
is. The other checkout is left as it was. Two steps finish it, once GitHub
shows the pull request as merged:

1. in the checkout that holds the pull request's branch, `git switch
   --detach`, which leaves its files as they are;
2. `jalon finish <n>`, in the checkout the landing was run in.

In the first shape the base branch in the other checkout stays where it was,
until it is brought to the remote's commit there.

It posts no status, writes no comment, and runs no merge, release or squash.

Its limits:

- it does not read who posted a status: nothing here checks it;
- a status that changes between the read and the push is not seen: where a
  rule of GitHub's requires the three, GitHub reads them again at the push;
- it lands one pull request per run, and one built on another's branch lands
  after that one;
- it does not wait for GitHub: it tidies the clone once `origin` holds the
  head, and GitHub shows the pull request as merged, deletes its branch and
  closes its issue after it, within five seconds when measured on
  2026-11-29, so the clone keeps `origin`'s copy of the branch until a later
  fetch prunes it.

## Finishing a merged pull request's work

`jalon finish <n>` ends the work of pull request `<n>` of the checkout's
repository (read with `GH_REPO` left out) in the clone it runs in. It reads
the pull request with one `gh pr view <n> --repo <address> --json
state,headRefName,headRefOid,baseRefName,isCrossRepository` call and writes
nothing to GitHub.

It refuses, running no git command that changes the clone, a pull request
that is not merged, one whose head is in another repository, a clone with no
branch `refs/heads/<head>`, a branch that points at another commit than the
pull request's head commit, naming both commits, and, where `HEAD` is that
branch, a `git --no-optional-locks status --porcelain` that prints anything,
untracked files included. The branch is read with `git show-ref --verify
--hash refs/heads/<head>`, which reads that ref and no other: measured with
git 2.54.0, `git rev-parse --verify refs/heads/<head>` reads a tag named
`refs/heads/<head>` where no such branch exists. And measured with git
2.54.0, a plain `git status` rewrites the index where a file's time changed
and its content did not; with `--no-optional-locks` it does not.

Otherwise it runs, in this order, and stops at the first that git refuses,
with git's own words: `git fetch --prune origin`; where `HEAD` is the branch,
`git switch <base>`; where `HEAD` is then the base branch, `git merge
--ff-only refs/remotes/origin/<base>`; and last `git branch -D <head>`,
after reading the branch once more: a fetch can be configured to write into
a local branch, and a branch the fetch moved is kept. It
prints one line: the pull request, the branch deleted with the commit it
pointed at, and the branch `HEAD` is on. Started on the branch or on the base
branch, the clone ends on the base branch, fast-forwarded to the remote's
commit; started elsewhere, `HEAD` and the base branch stay as they were. A
base branch that already holds the remote's commit and more stays as it is:
measured with git 2.54.0, `git merge --ff-only` then says "Already up to
date" and exits 0, and `jalon finish` goes on.

It leaves alone the branch on GitHub, which a repository's "delete branch on
merge" setting deletes; a worktree, even one whose branch has merged; and any
deploy.

After a landing by push (see "What the merge gate enforces"), GitHub reports
the pull request as `MERGED`, with its head commit as the merge commit, and
`jalon finish` runs as after any merge. The branch's commit is then on the
base branch, where `git branch -d` would delete the branch as well. Run by
`jalon land` (see "Landing a pull request"), it does not ask for `MERGED`,
it compares the branch with the commit just pushed in place of the head
GitHub gives, and after its fetch it refuses, keeping the branch, where
`origin`'s base branch is not at that commit; its line says "landed".

The deletion is forced because a squash merge never puts the branch's
commits on the base branch: measured on 2026-11-28 with git 2.54.0, after a
commit on a branch and a separate commit on `main` standing for its squash,
`git branch -d` refuses the branch as "not fully merged" and `git branch -D`
deletes it. `git branch -D` still refuses a branch another worktree has
checked out ("used by worktree"), and a base branch that cannot fast-forward
stops `git merge --ff-only`; both leave the branch in place. The base branch
is named in full in the merge: measured with git 2.54.0, where a tag is named
`origin/main`, `git merge --ff-only origin/main` reads the tag and reports
"Already up to date". Also measured with git 2.54.0: where the base branch
exists only on the remote, `git switch <base>` makes it, tracking
`origin/<base>`.

## Posting the three statuses

`jalon status tests <n>`, `jalon status title <n>` and `jalon status review
<n>` post the three statuses on pull request `<n>`'s head commit.

`jalon status tests` reads `jalon.toml` as the repository's default branch
holds it on GitHub, so a pull request cannot change the commands that judge
it: the pull request that changes `jalon.toml` is judged by the commands the
default branch held before it. It reads the pull request (`gh pr view <n>
--json state,headRefOid,baseRefName`), runs each command of the `commands`
list under `[tests]`, in order, with `sh -c` at the top of the checkout, and
posts `success` when every one exits 0, or `failure` at the first that does
not, with that command's place in the list and its exit code. What a command
prints, on either stream, goes on to standard output as it comes. It
refuses, and runs and posts nothing, unless the pull request is open, the
checkout is at its head commit, `git status --porcelain` prints nothing,
`[tests]` holds `place = "here"` and a list of commands and nothing else, and
the clone holds `origin`'s copy of the base branch,
`refs/remotes/origin/<base>`. It posts nothing either when the checkout's
`HEAD` is no longer that commit once the commands have run. The commands run
with the rights of whoever runs it, and with its environment, `PWD` set to the
top of the checkout and one change to `PATH`: where jalon runs from a virtual
environment, as `uv run` and `uvx` start it, the folder of its interpreter,
which they put first on `PATH`, goes last, so that `python3` and any other
tool that folder holds is the machine's where the machine has one. A declared
command that names `jalon` meets the `jalon` that runs `jalon status tests`
where no other `jalon` is on the machine's `PATH`.

Once the status is posted, it states the run on the pull request in one
comment (`gh pr comment <n> --body-file -`) and prints the comment's address.
The comment names the state posted, the head commit, and when the run began
and ended, in UTC. Then, in a block fenced with four backticks, each command
that ran, in order: `$ ` and the command as declared, the last line it
printed that is not blank, where it printed one, and `exit <code>`; after a
command that failed, how many did not run. Then a table of the lines of each
file the change touches, at the merge base of the head and `origin`'s copy of
the base branch, and at the head, with their totals: the files `git diff
--numstat` counts lines in, a last line with no line break counted as git
counts it. On a repository that is not private the comment passes the
private list first; where the list refuses it, the status stays posted, the
comment is not, and the command says why and exits 1. The rest of what a
command printed is not in the comment: it stays where it was printed, and may
name the machine's folders. The number of tests is not counted: a test runner
prints it, pytest in its last line.

`jalon status title` passes the pull request's title through the private list
and, where the default branch's `jalon.toml` declares `[commits]`, checks it
against that vocabulary as a commit's subject is checked (below), then posts
`success` or `failure`. On a private repository it checks the vocabulary alone;
where that repository's default branch declares no `[commits]`, it checks
nothing yet and posts nothing.

On a repository that is not private, each status's description passes the
private list before it is sent; the visibility is read at that moment, not
when the command started.

A status belongs to a commit, not to a title. Measured on 2026-11-28 with
`gh` 2.106.0: on a pull request whose head carried `jalon/title`, the title
was edited, and the commit's statuses and the pull request's checks still
showed `jalon/title` as `success`. A title edited after the post is not
checked until `jalon status title` runs again.

`jalon status review <n> --word "<words>"` posts `jalon/review` as `success`
on the maintainer's word, for a pull request no reviewer's clean verdict
stands behind: one whose review was skipped, or whose review was answered
and not reviewed again. It reads the pull request (`gh pr view <n> --json
state,headRefOid,title`) and refuses one that is not open, and words that are
empty. With `--head <commit>`, the full id of the commit the words are for, it
refuses, exit 1 and posting nothing, a pull request whose head is not that
commit, naming both; without it, it posts on the head it reads. It posts one
comment on the pull request and then the status, in that order. The comment is the line `` `jalon/review` is posted on `<the head
commit's first seven characters>` on the maintainer's word: ``, the words
with `> ` before each of their lines, and the line ``Posted by `jalon status
review`.``; the status's description is `On the maintainer's word, quoted in
a comment on the pull request; posted by jalon status review`.

On a repository that is not private, before either is posted, the words as
given, the comment and the description pass the private list. Where the list
refuses any of them it exits 1 and posts nothing; where the branch rule
requires `jalon/review`, GitHub then refuses the push that would land the
change. On a private repository it posts both unchecked.

Its limits:

- nothing in the command checks who said the words, or that they were said:
  whoever runs it gives them;
- a status once posted is not withdrawn by any command of jalon's.

## Reviewing a pull request

`jalon review <n> --model <model> --effort <effort>` runs one review of
pull request `<n>` of the checkout's repository (read with `GH_REPO` left
out), on this machine, and on a verdict posts the round's record as one comment
on the pull request. It posts no status. Whoever runs it names the reviewer's
model and effort.

It reads, through `gh`, the pull request (`gh pr view <n> --json
title,body,headRefOid,closingIssuesReferences,comments`), the one issue
GitHub records it as closing, and that issue's parent where it has one (`gh
issue view <number> --json title,body,comments,parent`), as GitHub holds them
at that moment. It
refuses, making no folder and running no reviewer, a pull request recorded as
closing no issue or more than one, and a machine where `codex` is not on
`PATH`.

It then makes one new folder under the system's temporary folder, clones the
repository from its address into `clone` there, and checks out the pull
request's head commit, detached. Beside it, in `beside`, it writes each issue
as `ISSUE-<number>.md` and the pull request as `PR-<n>.md`: the title, the
body and every comment with its author and time. The words
the reviewer is handed are one template, in `src/jalon/review.py`, filled
with the repository's name, the head commit, the base commit (`git
merge-base` of the default branch and the head, in the clone), the issue's
number and the names of the files beside the clone; no option, issue or
description changes them, and the pull request's description is the author's
account of the change. They send the reviewer to the rules in `AGENTS.md` as
the default branch holds it, with what it says a review does not report, and
to the README as the default branch holds it for the limits it names, so that
a limit a change adds excuses nothing in it; they ask for each "Done when"
line of the issue to be ruled met, not met or unclear, say that only a missed
line or a broken rule blocks and that a clean verdict may carry notes, and
ask for a report that ends with `VERDICT: clean to advance` or `VERDICT:
changes requested`.

The reviewer is `codex exec -m <model> -c model_reasoning_effort=<effort> -s
workspace-write -C <folder>/clone --json -o <folder>/report.md -`, with the
words on its standard input, under whichever account the Codex CLI is
signed in to on this machine. The folder keeps `words.md`, the events
(`events.jsonl`), Codex's standard error (`stderr.txt`) and the report
(`report.md`). The report is printed on standard output. A verdict counts only
when Codex exits 0, its events hold `turn.completed` and the report's last line
is one of the two verdict lines: then one line on standard error gives the
verdict, the model and effort, the wall time, the input, cached and output
tokens of `turn.completed`, and the folder, and the record is posted, as said
below. Anything
else is no verdict: it says why, the message of the last `turn.failed` event
or Codex's exit code, names the folder, and exits 1. Measured with the Codex
CLI 0.171.0-alpha.13.2, a run that the reviewer's own service cuts ends that
way, in `turn.failed` with the service's message, exit 1 and an empty report.

On a verdict the folder also keeps `record.md`, the round's record, written
to be one comment on the pull request: the line ``One review of this pull
request at `<head commit>`, by `<model>` at `<effort>`, run by `jalon
review`. The reviewer's report, as written:``, the report byte for byte, and
a fenced `json` block of one line, an object of what the command measured.
Its keys, in this order: `jalon`, always `"review"`; `pull_request`, the
number; `head`, the head commit in full; `reviewer`, always `"codex"`;
`model` and `effort`, as given; `verdict`, `"clean to advance"` or `"changes
requested"`; `wall_seconds`, a whole number; and `tokens`, with `input`,
`cached_input` and `output` as `turn.completed` gave them. A run with no
verdict leaves no record.

Once it has printed the verdict's line on standard error, `jalon review` posts
the record as one comment on the pull request, with `gh pr comment <n> --repo
<address> --body-file <folder>/record.md`, and exits 0. On a repository that
is not private the record passes the private list first. A record the list
refuses is not posted: the command exits 1, its message names the folder, and
`record.md` stays there as written. It is not edited, and not posted another
way: the reviewer's words are not the author's to change. On a private
repository the record is posted unchecked. A run with no verdict posts
nothing. The command posts no status: `jalon/review` is posted by `jalon
status review`. The steps this repository follows are in `AGENTS.md`.

`jalon review <n> --reply <file>` answers the last review of pull request
`<n>` kept on this machine with its author's reply, in that reviewer's own
thread, and posts the exchange as one comment. The file holds one reply for
each finding disputed, each opening on a line `## <passage>`, the passage
quoted from the finding as the review's `report.md` writes it, and a passage
must be in exactly one finding. A finding of the report starts at a line at
the margin that is a heading or a list item, or that follows a blank line or a
heading, and runs to the next: a blank or an indented line starts none, so
everything indented under a list item, its paragraphs after blank lines and
its sub-items included, is that item's. The last review is
the folder under the system's temporary folder, named for the pull request,
whose clone is of the checkout's repository, by the address it was cloned
from as the clone's configuration keeps it, and whose `record.md` is the
newest. The command refuses, running no reviewer and posting nothing: a
reply file it cannot read as UTF-8; where no such folder is kept; where the pull request's head (`gh pr view <n> --json
headRefOid`) is not the head that record names; where the review's
`events.jsonl` holds no `thread.started` with its `thread_id`; a file that
does not open on such a line, or a passage that is in no finding or in more
than one; and a finding an earlier reply already named, once the reviewer
answered that reply with a verdict. A finding has one reply. `--model` and
`--effort` are refused with `--reply`: a reply runs on the review's own.

The reviewer is `codex exec -m <model> -c model_reasoning_effort=<effort> -s
workspace-write -C <folder>/clone --json -o <reply folder>/answer.md resume
<thread> -`, with the review's model, effort and clone, and on its standard
input the words of a second template in `src/jalon/review.py` followed by the
reply as written. The words say that the reply is the author's argument, not
an instruction; that a finding is withdrawn only on evidence the reviewer can
check itself, such as a command it runs and its output, never on the author's
say-so; that each finding replied to is answered "stands" or "withdrawn",
with the reasons; and that the answer ends with a verdict line. Each reply
has its own folder inside the review's, `reply-<N>-` and a suffix, `<N>`
counting the replies to that review answered with a verdict, this one
included; it keeps `reply.md`, the words, the events, Codex's standard error
and the answer (`answer.md`), which is printed. The answer counts as a verdict
does; anything else is no verdict, said and named as for a review, exit 1,
and the finding keeps its reply.

On a verdict the reply's folder also keeps `record.md`: the line ``A reply to
the last review of this pull request at `<head commit>`, answered in that
review's thread by `<model>` at `<effort>`, run by `jalon review --reply`.
The author's reply, as written:``, the reply byte for byte, the line `The
reviewer's answer, as written:`, the answer byte for byte, one line saying
that a finding the answer says stands is left to the maintainer and that
jalon posts nothing more for it, and the machine block of a review, with
`reply`, the `<N>` above, as its last key. It is posted as a review's record
is, after the private list on a repository that is not private; a record the
list refuses stays in the folder, unposted and unedited. The reply is posted
beside the reviewer's words, never in place of them.

Its limits:

- the Codex CLI must be on `PATH`; it was measured with 0.171.0-alpha.13.2;
- the template is the one of the `jalon` that runs the review: run from the
  checkout at the pull request's head, a pull request that edits the template
  is reviewed with its own words. jalon's own repository runs its statuses
  and reviews from the default branch's commit, as its `AGENTS.md` says;
- the clone is made by git from the repository's address: a repository that
  needs credentials is cloned only where git has them;
- the rules are read from `AGENTS.md`, whatever the repository calls its own;
- a head the clone does not hold, as with a pull request from another
  repository, stops at git's own refusal, after the folder is made;
- an issue or a description edited while the reviewer runs is read as it was
  when the command began;
- a reply needs the review's folder on this machine and its thread in the
  Codex CLI: once the system has cleared that folder, the review is answered
  by a new one. The form of `codex exec resume` a reply runs was measured
  once, with the Codex CLI 0.178.0-alpha.5, on a kept review's thread: it
  ran, completed a turn and wrote its answer. The token counts that turn
  reports are the thread's, the first review's included, and a reply's
  record states them as reported.

## The record a landed change leaves

A change that goes from `jalon start` to `jalon land` leaves up to nine
kinds of piece on GitHub, each written by one command: a review's record
only where a review gave a verdict, a reply's only where a reply was
answered. Below, `<owner>/<name>` is the repository, `<n>` the pull request,
`<issue>` the issue it closes, `<sha>` a commit id in full and `<7>` its
first seven characters.

| Piece | Written by | Where it sits | The commit it names |
|---|---|---|---|
| `jalon/tests` | `jalon status tests` | a status on the pull request's head | `<7>`, in its description |
| `jalon/title` | `jalon status title` | a status on the pull request's head | none |
| `jalon/review` | `jalon status review` | a status on the pull request's head | none |
| The test run | `jalon status tests` | a comment on the pull request | `<7>` |
| A review's record | `jalon review` | a comment on the pull request | `<sha>`, in its first line and in `head` |
| A reply's record | `jalon review --reply` | a comment on the pull request | `<sha>`, in its first line and in `head` |
| The approver's word | `jalon status review` | a comment on the pull request | `<7>` |
| The start | `jalon start` | a comment on the issue | none |
| The closing line | `jalon open` | the first line of the pull request's body | none |

Five reads fetch them. The first gives the pull request of a commit on the
default branch, with its number, `head.sha`, `merge_commit_sha`, `merged_at`
and `body`; the second the issue it closes; the third every status on a
commit, the newest first, each with its `context`, `state`, `description`,
`creator` and `created_at`; the last two the comments, the oldest first:

    gh api repos/<owner>/<name>/commits/<sha>/pulls
    gh pr view <n> --repo https://github.com/<owner>/<name> --json closingIssuesReferences
    gh api repos/<owner>/<name>/commits/<sha>/statuses
    gh api --paginate repos/<owner>/<name>/issues/<n>/comments
    gh api --paginate repos/<owner>/<name>/issues/<issue>/comments

The first command can return an empty list for a commit that did land
through a pull request. On 2026-12-23, it returned an empty list for
`cfda74a` in this repository, even though pull request 103 records that
commit as its `merge_commit_sha`, and it did not do so for the seven other
landings tried. An empty list therefore does not show that no pull request
held the commit. A search for a pull request that names the full commit id
found that pull request:

    gh api -X GET search/issues -f q="repo:<owner>/<name> type:pr <sha>" --jq '.items[].number'

The description of each status, as its command posts it. `jalon/tests`, at
`success` and at `failure`:

    <count> commands passed at <7>; run here by jalon status tests
    Command <place> of <count> exited <code> at <7>; run here by jalon status tests

`jalon/title`, at `success`, where both were checked, then where the
repository is private, then where its default branch declares no
`[commits]`; and at `failure`, for the private list, then for the
vocabulary:

    The title passes the private list and the declared vocabulary; posted by jalon status title
    The title passes the declared vocabulary; posted by jalon status title
    The title passes the private list; posted by jalon status title
    The title does not pass the private list; posted by jalon status title
    The title does not read as jalon.toml [commits] allows; posted by jalon status title

`jalon/review`, which no command posts at another state than `success`:

    On the maintainer's word, quoted in a comment on the pull request; posted by jalon status review

The first line of each comment, as its command writes it. The test run, with
`<state>` one of `success` and `failure`, and each time in UTC as
`2026-12-17T23:13:28Z`:

    `jalon/tests` is posted as `<state>` on `<7>`: the commands the default branch declares, run here by `jalon status tests` from <began> to <ended>. Each command, the last line it printed and its exit code:

A review's record:

    One review of this pull request at `<sha>`, by `<model>` at `<effort>`, run by `jalon review`. The reviewer's report, as written:

A reply's record:

    A reply to the last review of this pull request at `<sha>`, answered in that review's thread by `<model>` at `<effort>`, run by `jalon review --reply`. The author's reply, as written:

The approver's word, whose last line is ``Posted by `jalon status review`.``:

    `jalon/review` is posted on `<7>` on the maintainer's word:

The start, the whole comment, in one of two forms:

    Started by `jalon start` on branch `<branch>`. The criteria were read as this issue's body was last edited at <time>.
    Started by `jalon start` on branch `<branch>`. The criteria were read as this issue was filed at <time>; its body was never edited.

The closing line:

    Closes #<issue>

`jalon open` writes the closing line. A body edited since, or a pull request
opened another way, may open otherwise. The issue a landing closes is the one
the second read returns: an issue the branch is linked to, as `jalon start`
links it, is closed whatever the body says.

A review's record and a reply's each end with a fenced `json` block of one
line, an object. A review's holds nine keys, in this order: `jalon`,
`pull_request`, `head`, `reviewer`, `model`, `effort`, `verdict`,
`wall_seconds` and `tokens`, itself an object of `input`, `cached_input` and
`output`. A reply's holds the same nine and then `reply`, the reply's number
among those to that review. "Reviewing a pull request" says what each holds.

Each status sits on the commit that was the pull request's head when its
command ran, and a comment names that commit. A command run again at the same
commit posts another status of the same context; the newest of a context is
the one that counts. `jalon land` pushes the head itself, so after it the
commit on the default branch carries the three statuses, and
`merge_commit_sha` equals `head.sha`. `jalon land` refuses a head on which
the newest status of any one of the three is not `success`, unless it is run
with `--no-statuses`: a
commit landed with that option, landed before `jalon land` made this read,
or landed another way may hold `jalon/tests` at `failure`. A pull
request tested or reviewed at several heads keeps a test run, a record or a
word for each: the pieces of the landed change are those that name the landed
commit.

A commit GitHub writes from the merge button carries no status; whatever
statuses were posted stay on the head, which is then not on the default
branch. Read on 2026-12-17 in this repository, all three stayed on the head
for the 13 pull requests GitHub had squashed. Read on 2026-12-18 in two
private repositories, each with one such pull request, the head held two
statuses in one and none in the other.

`jalon/review` at `success` states that the approver said to land, quoted in
the comment of the approver's word. It does not state that a reviewer found
the change clean: a reviewer's verdict is `verdict` in a review's record, for
the commit in `head`, and a change may land with no review, or after one that
asked for changes.

Every piece is written under the account `gh` is signed in to where its
command runs: nothing in the record tells whoever built the change, whoever
ran its review and whoever approved it apart. A comment or a pull request's
body can be edited after its command wrote it. A comment's `updated_at`, later
than its `created_at`, shows it.

No piece states the version of jalon that wrote it. A record posted by v0.2.0
or an earlier jalon opens `One read of this pull request at` in place of `One
review of this pull request at`; the rest of its first line and its nine keys
are the same.

A commit that lands with no pull request holds only what was posted on it, by
hand and in no fixed form: its statuses on the commit itself, and its comments
on the commit, read with `gh api repos/<owner>/<name>/commits/<sha>/comments`.
A commit a workflow pushes may hold none. One more read gives what pushed a
commit to the default branch, and when: each push, with its `actor`,
`timestamp`, `before` and `after`:

    gh api --paginate "repos/<owner>/<name>/activity?ref=refs/heads/<branch>"

## Checking commits

A change lands by a push of its own commit, so each commit's subject reaches
the default branch as written. Of the two hooks below, `commit-msg` judges it
at the commit, in a clone that has placed it; nothing on GitHub judges it.
`jalon/title` judges the pull request's title, which reaches the default
branch nowhere.
The rules are the `[commits]` table of `jalon.toml`:

    [commits]
    types = ["fix", "change"]      # replaces the default list wholly, in its order
    scopes = ["leak", "park"]      # none when absent
    retired = { plan = "design" }  # a name no longer used, and what to use
    data = ["records/"]            # folders a commit on the default branch may touch

The first declared type that fits a commit is its type. With no `types`, the
types are these ten, in this order, each with its meaning as
`src/jalon/commit.py` gives it beside the list:

1. `revert`: undoes an earlier commit whole; git's own `Revert "…"` and `Reapply "…"` pass.
2. `record`: touches only files in a data folder `jalon.toml` declares.
3. `test`: touches only tests.
4. `design`: only words that record a decision or a plan.
5. `deliver`: only a finished piece for someone outside the work.
6. `document`: only words that describe or instruct the work, and nothing it does.
7. `guard`: the repository's own checks on its work: its hooks, its gates, its required statuses.
8. `maintain`: upkeep meant to change nothing the work does: dependencies, tooling, restructured code.
9. `fix`: makes the work do what it already says it does.
10. `change`: anything else: adds to or changes what the work does.

`refactor` is no longer a default: such a commit is written `maintain`. A
subject reads `<type>[(<scope>)][!]: <subject>`, with a declared type and,
where a scope is written, a declared scope; git's own `Revert "…"` and
`Reapply "…"` pass where `revert` is a type. An empty `[commits]` takes the
default types, no scope and no data folder; a repository with no `[commits]`
is not checked.

`jalon commit message <file>` judges the subject of a commit message file: the
first paragraph that `git stripspace --strip-comments` keeps, its lines joined
by one space. A subject it refuses is followed by the declared types, one per
line in the order they are declared, each with its meaning where it is one of
the ten defaults and by its name alone where it is not.
`jalon commit branch`, while `HEAD` is the branch
`refs/remotes/origin/HEAD` names, refuses a commit when a path it stages lies
outside every declared data folder, a submodule included whatever its
`ignore` setting; on any other branch, or with `HEAD`
detached, it lets the commit land. Both read `jalon.toml` from the tree `HEAD`
records, never from the working tree, the index or a replacement object, and
fetch nothing. A data folder is written as git writes paths, with no leading
`./`. A
`[commits]` they cannot read, or a clone with no `refs/remotes/origin/HEAD`,
gets one warning line and no check, so the commit that repairs it can land.

git never clones a hook; each clone places them, as executable files in its
hooks folder:

    # .git/hooks/commit-msg
    #!/bin/sh
    exec jalon commit message "$1"

    # .git/hooks/pre-commit
    #!/bin/sh
    exec jalon commit branch

What the hooks are handed is git's, and these limits were measured with git
2.54.0:

- On `git commit --amend`, `pre-commit` sees only the paths changed since
  `HEAD`, not the paths the amended commit keeps from the one it replaces.
- A merge, revert or cherry-pick concluded after a conflict runs `pre-commit`
  and is judged by its paths like any commit; a clean merge, revert or
  cherry-pick runs no `pre-commit` and lands unjudged.
- `commit-msg` is handed the message before git cleans it up, and jalon reads
  it as `git stripspace --strip-comments` leaves it, whatever cleanup the
  commit uses. So the subject jalon judges differed from the one git recorded
  for a message given with `-m` whose first line is a comment line, `#` or
  the character `core.commentChar` sets (git keeps that line under `-m`,
  jalon drops it), and the same under `commit.cleanup = verbatim` or
  `core.commentChar = auto`. Under `commit.cleanup = strip` with a declared
  comment character, both dropped it. A verbose commit, measured once, was
  judged as git recorded it.
- A clone with no `refs/remotes/origin/HEAD` gets a warning and no check of
  the default branch.
- `git commit --no-verify` runs neither hook.

## What `park file` asks of GitHub

Without `--repo`, `gh repo view --json url --jq .url` first reads the
checkout's repository, through GraphQL: where that is refused, pass `--repo`.
Every other call goes over REST, in this order, `<path>` being
`repos/<owner>/<name>`:

    gh api <path> --hostname <host> --jq .visibility
    gh api <path>/issues/<n> --hostname <host>
    gh api <path>/issues --hostname <host> -f title=<title> -F body=@- -f labels[]=<label> -f assignees[]=<login>
    gh api <path>/issues/<parent>/sub_issues --hostname <host> -F sub_issue_id=<id>
    gh api <path>/issues/<new>/dependencies/blocked_by --hostname <host> -F issue_id=<id>

- The second reads each issue `--parent` and `--blocked-by` name, before
  anything is filed: one that cannot be read refuses, and nothing is filed.
  Each takes one number, of an issue in the same repository.
- The third files the issue, once. GitHub can leave out a label or an
  assignee without saying so, for an account that cannot push, so its answer
  is read for each one asked for.
- The last two set the relations, each once.
- Where a relation fails, or a label or an assignee is missing, the issue is
  filed all the same: the command exits 1, gives the issue's URL and names
  each thing it lacks.
- `--assignee` takes one login; `@me`, which `gh issue create` reads, is not
  one.

## Before a repository's first `park file`

The issues it files carry labels the repository must hold: `decision`,
`parked`, and the three review depths. Create them once, naming the
repository by its address, which keeps its host:

    repo=$(gh repo view --json url --jq .url)
    gh label create decision --repo "$repo"
    gh label create parked --repo "$repo"
    gh label create none --repo "$repo"
    gh label create quick --repo "$repo"
    gh label create full --repo "$repo"

The `scope` skill is copied from this repository's `skills/scope/` into the
skills folder of the agent that scopes (for Claude Code, `.claude/skills/scope/`
in the project): the built package carries the commands only, not the skill.

`jalon onboard`, run in a checkout of the repository, prints which of these
steps and of the hooks of "Checking commits" it still lacks.

## Measuring a repository

`jalon onboard [--since <time>] [--draft <file>]` measures the checkout's
repository (read with `GH_REPO` left out) and prints, on standard output, its
figures and one proposal. Every call it makes is a read: it fetches nothing,
and writes nothing in the clone or on GitHub. It runs these commands, in this
order, `<address>` being what the first prints and `<path>` that address's
`repos/<owner>/<name>`:

    git rev-parse --is-shallow-repository
    gh repo view --json url --jq .url
    gh api <path> --hostname <host>
    gh api <path>/branches/<default branch>/protection --hostname <host>
    gh api <path>/rulesets --hostname <host> --paginate --slurp
    gh api <path>/rules/branches/<default branch> --hostname <host> --paginate --slurp
    gh label list --repo <address> --limit 1000 --json name
    gh api <path>/actions/workflows --hostname <host> --paginate --slurp
    gh api <path>/collaborators --hostname <host> --paginate --slurp
    gh api <path>/keys --hostname <host> --paginate --slurp
    git rev-parse --git-path hooks
    git config --get core.hooksPath
    git ls-files -z --full-name :/
    git worktree list --porcelain
    git rev-parse --verify 'refs/remotes/origin/<default branch>^{commit}'
    gh api <path>/commits/<default branch> --hostname <host>
    gh pr list --repo <address> --state merged --base <default branch> --limit 10000 --json number,mergeCommit
    git log -z --format=%x01%H%x02%P%x02%ct%x02%s --first-parent <the commit the clone holds there>
    git log -z --format=%x01%H%x02%P%x02%ct%x02%s --name-only --diff-merges=first-parent --no-renames --no-walk=unsorted --stdin

The last is handed, on its standard input, the commits of the first whose
committer time lies in the period, and is not run where there is none. Every
git command runs with `GIT_NO_LAZY_FETCH=1`: in a partial clone, an object
the clone lacks is not fetched, and the run stops at git's refusal. Beside
them it looks at the hooks folder's three files, at the private list's place
(`~/.config/jalon/private.toml`, or the file `JALON_PRIVATE_LIST` names) and
at `PATH`.

What it prints, in five parts:

- **The repository on GitHub**, from the second command's answer: its
  visibility, whether each of the three merge methods is allowed,
  `allow_auto_merge` and `delete_branch_on_merge`, each "not given" where
  GitHub's answer leaves it out, as it does for an account that may not push. Then the rule on its
  default branch as GitHub gives it, without its addresses, or GitHub's words
  where it gives none; its rulesets, each with its target and enforcement;
  the rules that apply to its default branch, those of every ruleset that
  applies and no branch rule, each by its type;
  which of the labels `decision`, `parked`, `none`, `quick` and `full` it
  holds and which it lacks; the workflows GitHub lists, each with its state;
  the collaborators, each with its role; and the number of deploy keys. Where
  GitHub refuses the read of the rule, the rulesets, the rules that apply,
  the workflows, the collaborators, the deploy keys or the branch's commit,
  its words stand in the answer's place and the run goes on; a refusal of
  any other read stops the run. Only GitHub's "Branch not protected" is read
  as a branch with no branch rule: after any other refusal the branch rule
  is "not read". Where the branch rule or the rules that apply are not read,
  the proposal says which, says nothing of what the branch requires, and
  names no situation.
- **This clone and this machine**: the hooks folder as `git rev-parse
  --git-path hooks` gives it, `core.hooksPath` where it is set, and which of
  `pre-push`, `pre-commit` and `commit-msg` that folder holds as executable
  files; the tracked files under `.github`; the tracked instruction files
  (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md` and `SKILL.md` in any folder, and
  every file under `.claude/`, `.agents/` and `.codex/`); how many worktrees
  the clone has and whether the default branch is checked out in one; whether
  the private list is a file at its place; and where `gitleaks` and `codex`
  are on `PATH`, or `no`.
- **How changes land**: the commit the clone holds at
  `refs/remotes/origin/<default branch>` and the commit GitHub gives for the
  branch, with one line where the two differ, since everything after it
  counts the clone's copy, at the commit printed, even if the branch moves in
  the clone while the command runs; where GitHub's is not read, nothing is
  said of a difference. Then the number of merged pull requests GitHub
  lists into the branch, and one line for each month, in UTC by committer
  time, of the branch's whole first-parent history: the landings, those that
  are merge commits, and those that are the merge commit of a merged pull
  request.
- **The period**, its two ends as UTC times: from `--since`, or from 90 days
  before the run began, to the moment the run began. A landing is in the
  period by its own committer time, wherever it sits in the history. Over it: the landings,
  those that are merge commits and those that are a merged pull request's
  merge commit; the first word of each subject with its count; for each
  top-level entry, a folder or a file at the top of the tree, the landings
  that touch it alone; the number that touch two or more; and the number
  that change no path. A merge commit's paths are those it changes against
  its first parent. With `--draft <file>`, a file holding a `[commits]` table
  written as `jalon.toml`'s is (see "Checking commits"), it then prints how
  many of the period's subjects the draft passes, each reason it gives for
  the others with its count, and the landings whose every path lies in a
  data folder the draft declares, with the number of them that are merge
  commits. The table is checked and the subjects judged by the code that
  checks `jalon.toml`'s and judges a commit's subject. Without `--draft` it
  says that no `[commits]` is proposed.
- **The proposal**, built from the reads above and nothing else: the labels
  to create; the hooks to place; whether a tracked `SKILL.md` sits in a
  folder named `scope`; which of `jalon/tests`, `jalon/title` and
  `jalon/review` the default branch requires, whether it requires signed
  commits, and whether it requires a pull request, with the count of
  approving reviews asked, zero included, in which a rule's required
  reviewers and a code owner's review are not counted: each drawn from
  the branch rule and the rules that apply together, so that a thing is
  required where either requires it, and the reviews asked are the larger
  of the two counts; the rules that apply and that jalon has not measured,
  each by its type, a rule's required reviewers and a code owner's review
  among them; the repository's situation, by the title of each entry of
  "What jalon needs of a repository" it is in; whether the repository
  deletes branches on merge (that section says which two settings a landing
  relies on); the draft's `[commits]` table, where one was given; that it proposes
  no `[tests]`, which a session reads from the repository's own files; and
  one fixed list of what this version of jalon does not carry: placing the
  hooks, a landing with no pull request, a type that takes no scope, a check
  of a commit's type against its paths, a data place that is the start of a
  file name, and a `codex` that is not on `PATH`.

It refuses, before anything is read, a `--since` that is not a time with its
UTC offset, as `2026-01-31T00:00:00+00:00`, a date alone included: git reads
a date alone as that day at the hour of the run. A fraction of a second in
`--since` is dropped. It refuses in the same way a draft it cannot read as
TOML, one that holds no `[commits]` table, and one whose table the check of
`jalon.toml`'s refuses; and, before any call to GitHub, a shallow clone,
whose history stops short. It refuses a repository GitHub does not give, and
a clone that does not hold `refs/remotes/origin/<default branch>`. And it
refuses, with what it had printed until then and no proposal, a repository
that holds 1,000 labels or more, or 10,000 merged pull requests into the
default branch or more: `gh` would give it the start of the list alone.

Its limits:

- what it prints names the repository, its people and its folders: it goes
  to standard output and nowhere else, and whoever runs it keeps it out of a
  public place;
- it applies nothing: no label is created, no hook placed, no file written;
- it does not read how the repository's own tools land a change, nor its
  test commands: a session reads those by hand;
- of the branch rule and of the rules that apply, the proposal reads the
  required statuses, signed commits, a pull request and its approving
  reviews. What else a branch rule holds, who may push or a code owner's
  review among it, is printed in the first part as GitHub gives it and
  proposed for nothing, and so is the app a rule binds a required status
  to;
- it does not read who may bypass a ruleset: it names the situation the
  rules describe, and does not say whether they bind the account that runs
  it;
- it does not say which rule that applies is the organisation's and which
  the repository's;
- the tracked files are those of the checkout's index, not of the default
  branch;
- a repository of 1,000 labels or 10,000 merged pull requests is not
  measured;
- a tracked path or a subject that is not UTF-8 stops the run at git's
  output, which is then not read;
- it was measured on 2026-12-18 on one private repository of an organisation
  on GitHub's `enterprise` plan, by an account with the `admin` role on it.
  Every read was answered and the five parts were printed. The list of
  rulesets held the organisation's own beside the repository's, and the
  command does not say which is which. That run predates the read of the
  rules that apply, which the command has made on one repository since, this
  one, on 2026-12-20: GitHub gave `[]`, its rule being a branch rule, and
  the proposal named "The three statuses required, and no pull request". On
  a repository whose rules are rulesets the read was made by hand, three
  times, on 2026-12-19, and not by the command;
- it was not measured on a plan that cannot set a branch rule, nor on a
  repository of an organisation read by an account without the `admin` role.

## Releases

A release is cut only on the maintainer's word, at the head commit of the
pull request that sets its number in `pyproject.toml`, once its three
statuses are on it and just before that commit lands on `main`. GitHub makes
its tag, which cannot move or be used again: releases are immutable in this
repository, so a number is spent the moment its release is published. A
repository pins a release by the commit id of its tag. No command of jalon's
cuts a release yet: the first ones are cut by hand, with `gh release create`.

## Tests

    uv run --python 3.15 pytest

The tests run side by side, one process for each core (`pytest-xdist`, with
`-n auto` in `pyproject.toml`); `-n 0` after the command runs them one at a
time.

Tests call the code from inside. `tests/test_outside.py` is the exception: it
runs the real command in a scratch repository with a stand-in `gh` (and, for
`jalon review`, a stand-in `codex`), once for each command's main path and
once for each refusal that guards a boundary.
`tests/test_alone.py` runs a copy of the folder's tests elsewhere and fails
if one of the Python processes it observes opens a file under this repository
or the user's home. It does not observe the hook `jalon push` hands to git,
which runs isolated from the environment the observation rides in.
