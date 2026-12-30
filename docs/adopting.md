# Adopting jalon

What a repository has, declares and does before its changes land through
jalon. It takes your own repository and four things of one commit of jalon:
the README, the `scope` and `land` skills, and this page. Beyond the tools the
README lists, nothing else is needed.

Three roles: the **maintainer**, whose word lands a change; the **author**,
who makes it; the **reviewer**, who did not make it and rules on it.

This page grants nothing. A step that needs a permission waits for the
repository's own.

## What every repository meets

### The tools

A machine that runs jalon has the tools [the README](../README.md) lists at
its opening, which also says which one only a review needs. Before anything
is sent to a repository that is not private, the machine has the private
list too: README, ["The private list"](../README.md#the-private-list).

### On GitHub

- The instruction file says whether the repository is private or public, and
  `gh repo view --json visibility` agrees.
- The protections the repository has are kept.
- The local landing file records the rule on the default branch and the
  rulesets that apply to it. `jalon onboard` prints the rule, the rulesets,
  and, apart, the types of the rules that apply: it does not say which
  ruleset a rule comes from. A repository with more than one ruleset reads
  that on GitHub. In a public repository the file records only what may be
  public.
- The same file tells what GitHub enforces from what rests on procedure:
  which of `jalon/tests`, `jalon/title` and `jalon/review` a rule requires,
  what else a rule requires, and who may bypass it, which `jalon onboard`
  does not read. For a status no rule requires, GitHub refuses nothing.
  README, ["What jalon needs of a
  repository"](../README.md#what-jalon-needs-of-a-repository), gives the
  cases jalon supports and the limits of each.
- `jalon onboard`, run in a checkout, prints these two lines whole:

      labels held: decision, parked, none, quick, full; lacking: none
      branches deleted on merge: yes

  Read the first to its end: `none` is one of the labels, and also what an
  empty list prints. README, ["Before a repository's first `park
  file`"](../README.md#before-a-repositorys-first-park-file), gives the
  commands that create the labels.

### The instruction file

The reviewer reads `AGENTS.md` at the top of the repository, as the default
branch holds it. The rules a review holds a change to stand there.

The instruction file a session always reads holds a section "How a change
lands here". Where that file has another name than `AGENTS.md`, the two hold
one text. The section gives:

- every route onto the default branch, who may use it, and where its
  conditions stand;
- when the `land` skill and the local landing file are read: before any step
  the skill covers, which are placing or checking a hook; opening, testing,
  reviewing, squashing or landing a pull request; finishing or deploying after
  it; and landing a commit with no pull request;
- what binds before work starts: what is never tracked, which checkout a
  piece of work uses, who may process what.

Ordinary work, on the ordinary route, is:

1. an issue with criteria a reader can check and a review depth, filed
   through the `scope` skill;
2. the change, on the issue's branch, taken through the `land` skill;
3. one commit on the base branch's tip;
4. the maintainer's approval of that exact commit. A head that moved needs
   approval again.

### The landing file and the two skills

One local landing file, started from [the template](landing-template.md) and
named by the section above, holds what the `land` skill leaves to the
repository. It names one commit of jalon, by its full id, and the run line
every `jalon` command and every hook uses. For example:

    uvx --python 3.15 --from git+https://github.com/picosam/jalon@<commit> jalon

Every agent taking part can read the whole `scope` and `land` folders of that
commit, unedited, supporting files included. For each place a folder is
installed, this exits 0 and prints nothing:

    diff -r <a checkout of that commit>/skills/<skill> <that place>

A link inside the repository counts where it resolves to the tracked copy.

### The hooks

The source of `commit-msg`, `pre-commit` and `pre-push` is reviewed and
tracked. Each of the three runs the pinned check the `land` skill gives for
it, and keeps the repository's existing checks in their order. git runs one
file for each name, from one folder: before a file is placed or the folder
changed, list what runs today, and see that every other hook the repository
needs still works.

Five things are verified apart, in every checkout concerned, each clone and
each linked worktree:

1. **The folder** git runs hooks from: `git rev-parse --git-path hooks`.
2. **The executable modes** of the files in it.
3. **What each hook needs**: the run line works there, with the tools its
   check calls.
4. **The reference to the default branch**: `git symbolic-ref
   refs/remotes/origin/HEAD` prints it. Without it the check on a commit to
   the default branch gives a warning and passes.
5. **The activation**: `cmp <tracked source> <installed copy>` exits 0 for
   each of the three. Where git runs the tracked files in place, read them
   there.

The hooks line of `jalon onboard` reports the folder git runs hooks from, the
hooks-path setting, and which of the three names are executable there. It
establishes neither what the hooks hold nor which commit they run.

### What stays in the tree

Rulings, what would overturn them, instructions in force and needed evidence
are kept. Spent material (a finished plan, a hand-off, an exchange that is
over) leaves once it is shown recoverable and nothing depends on it: git
holds the whole of it at a commit the remote has, and a search of the whole
tree, tests and generated files included, finds nothing that names it.

## What applies only in some cases

For each case below that the repository is in, its own files name four
things: the **authority**, who ruled on it and when; the **checks**; what the
checks **need** to run; and what they leave **uncovered**. A case it is not in
takes nothing.

| Case | Named beside the four |
|---|---|
| Material kept out of git | where it may sit, and what may be derived from it and tracked |
| A scan for secrets or private names | what it covers: the staged changes, the committed tree, or what a push sends |
| Generated files | the inputs that rule them, and the command that makes them again |
| Checks that need local state | the state, and the checkout that holds it |
| A route that lands with no pull request | which commits may take it |
| A deploy or a publication | its command, and the landing or the word it follows |
| Limits on who may process what | the material, and the roles, tools or accounts allowed |
| Actions that run by themselves | what starts each one, and what it may change |

## What a repository declares itself

This page gives none of these values.

### In `jalon.toml`

README, ["Checking commits"](../README.md#checking-commits) and ["Posting the
three statuses"](../README.md#posting-the-three-statuses), gives the form.

- `[commits]`: the types the repository declares; its scopes, or none; under
  `retired`, the redirect of each name it no longer uses; under `data`, the
  data folders it authorizes. A data folder lets a commit be made on the
  default branch. Landing that commit still takes the grant for it.
- `[tests]`: `place = "here"`, and `commands`, the commands that judge a
  change.

A change to the test list is judged by the list the default branch holds, not
by its own. Its pull request also shows the proposed commands run at the
candidate head, each with its last line and its exit code, beside the default
branch's gate.

### The review policy

In the local landing file: for each depth, the reviewer's role and how the
model, the effort and the rounds are set; and the paths the repository
protects.

Always reviewed at `full`: the categories the `scope` skill names for that
depth, both skills as installed, the local landing file, and `jalon.toml`. A
repository may ask for more review, or for fewer rounds.

### Its evidence and its exceptions

- **Local evidence**: what a test run or a check leaves outside the pull
  request, where it is kept, and who can read it.
- **Dated exceptions**: each departure from this page, with its reason, who
  ruled it, the date, and what would end it.

## What a landed change shows

Five claims, each for someone who did not build the change:

1. The tests that judged the change were the default branch's, not the
   change's own.
2. A reviewer that did not write the change ruled on each "Done when" line,
   and its report is on the pull request as written.
3. The approval names who gave it and the exact commit it was given for.
4. The commit on the default branch is the commit that was tested and
   approved.
5. Nothing private was sent to a public place on the way.

On each route a claim is in one of four classes:

- **enforced**: a command of jalon's refuses to go on without it;
- **established by procedure**: someone took a step that leaves the evidence
  named below; nothing refuses where the step was skipped;
- **unverified**: nothing on record establishes it; what is missing is named;
- **inapplicable**: the route does not make the claim.

Each claim has two parts, classed apart: one class for both would overstate
the weaker or hide the stronger. A claim holds as far as its weaker part does.
The classes are those of a change taken through jalon's commands as the
`land` skill gives them. They say nothing of one taken another way: a status
posted by hand passes for one of jalon's, since `jalon land` reads its state
and not who posted it. What GitHub adds comes after.

| Claim, part by part | Reviewed pull request | No review | Closes no issue | Test exception | Data commit |
|---|---|---|---|---|---|
| 1. The commands that judged the change were the default branch's | enforced | enforced | enforced | enforced for a failed run on record; unverified with no run | established by procedure |
| 1. The files those commands ran were the default branch's | unverified | unverified | unverified | unverified | unverified |
| 2. A reviewer ruled on each "Done when" line, its report posted as written | established by procedure | inapplicable | inapplicable | established by procedure where the landed head was reviewed; inapplicable where it was not | inapplicable |
| 2. That reviewer did not write the change | unverified | inapplicable | inapplicable | unverified where the landed head was reviewed; inapplicable where it was not | inapplicable |
| 3. The approval names the commit | enforced | enforced | enforced | enforced | established by procedure |
| 3. The approval names who gave it | unverified | unverified | unverified | unverified | unverified |
| 4. The commit that landed is the one given for landing | enforced | enforced | enforced | enforced | established by procedure |
| 4. That commit was tested and approved | unverified | unverified | unverified | unverified | unverified |
| 5. The pushes and the texts jalon's commands sent to a public place passed the scan | enforced | enforced | enforced | enforced | enforced |
| 5. Nothing private reached a public place | unverified | unverified | unverified | unverified | unverified |

A repository that declares another route gives the same five answers for it,
beside the route's conditions.

### 1. The tests

**The commands.** `jalon status tests` runs those the default branch's
`jalon.toml` declares, so a change does not choose the commands that judge
it. The evidence is the comment it posts: each command that ran, its last
line and exit code, and each text file the change touches.

**The files they ran** are those of the commit under test. A test, or a
script a command runs, that the change touches is the change's own, and no
command says so. What is missing is a reading of the commit's diff against
the files the commands run.

- **Test exception**: it establishes no passing test. A failed run on record
  still shows which commands judged the change; with no run, what is missing
  is a run at the landed commit. The evidence taken in its place is what the
  exception's own record gives.
- **Data commit**: no command of jalon's runs the tests for a commit no pull
  request holds. The evidence is the record of the run made by hand at that
  commit, as the repository's grant asks for it.

### 2. The review

**The ruling.** The evidence is the review's record, a comment on the pull
request: `head` is the commit reviewed, `verdict` what the reviewer concluded,
and the report stands as written. Compare `head` with the landed commit. A
line that holds only after the landing is left out of the report. Nothing
refuses a landing for want of a record: `jalon/review` at `success` states the
maintainer's word, not a reviewer's verdict.

**The reviewer.** `jalon review` hands the finished change to a new session,
in a fresh clone. That the reviewer is not also the author rests on the
repository's review policy. What is missing is a record that tells the two
apart: this one is posted by the account that ran the command.

- **No review**: a landing with no review establishes no independent review.
- **Closes no issue**: there is no "Done when" to rule on, and `jalon review`
  refuses such a pull request.
- **Test exception**: it changes nothing here. A review's record at the landed
  commit stands as on any pull request; with none, this is a landing with no
  review.
- **Data commit**: there is no pull request to review.

### 3. The approval

**The commit.** `jalon status review --head <commit>` refuses a head that is
not that commit, and posts the status on it.

**Who gave it.** Quoted words do not establish who spoke them, and the comment
that quotes them is posted by the account that ran the command. What is
missing is an approval left by the approver's own account, another than the
author's, for that commit.

- **Data commit**: the approval is recorded by hand, in the form the
  repository's grant sets: a comment on the commit that quotes the words, for
  example. No command checks that it was given for that commit.

### 4. The commit

**The commit that landed.** `jalon land --head <commit>` pushes the commit it
was given and no other. It refuses a head that is not that commit, and one
that is not one commit on the base branch's tip.

**That it was tested and approved** is no stronger than claims 1 and 3, and
what is missing is what they name. `jalon land` does refuse a head whose
newest `jalon/tests`, `jalon/title` and `jalon/review` are not each `success`.

- **Test exception**: `--no-statuses` skips that refusal. A passing run at the
  landed commit is missing too.
- **Data commit**: the evidence is the default branch's history, and the
  commit's own statuses, posted by hand. git refuses a plain push that is not
  a fast-forward; no command of jalon's reads those statuses.

### 5. Nothing private

**The pushes and the texts jalon's commands sent.** On a repository GitHub does not report as
private, they refuse a push, and a title, a body or a comment they send, where
the scan finds a secret or a name on the private list.

**The rest.** A scan does not establish that nothing private left. README,
["Where jalon's part ends"](../README.md#where-jalons-part-ends), lists what
it does not catch: a private fact told in other words, a name that is not on
the list, and a file that is not text among them. What is missing is a reading
of everything that was sent.

- **Closes no issue**: the pull request is opened by hand, so its body passes
  no scan but the one its author runs.
- **Data commit**: the same holds for its statuses and its comments.
- **A private repository**: jalon's commands send to it unchecked, since it
  is no public place. That lasts as long as it stays private.

### What depends on GitHub's own rules

A rule refuses only an account it binds: one that may bypass a rule is refused
nothing by it.

- **A push made without `jalon land`**, a plain `git push` to the default
  branch, is refused where a rule requires something the pushed commit lacks:
  any one of the three statuses, an approving review, or a signature. GitHub
  refuses nothing for want of what no rule requires.
- **Who posted a status** is checked only where a rule binds that status to
  an app, and the README says what that did not keep out when it was
  measured.
- **An approval left by the approver's own account** is required only where a
  rule asks for an approving review. GitHub does not tie it to one commit.
- **A test exception** is refused where a rule requires `jalon/tests`, and a
  **data commit** where a rule requires an approving review, which a commit
  no pull request holds cannot have.
- **The merge button** writes a commit that was not the one tested. A merge
  made there is on none of the routes above.
- **Private or public** is GitHub's answer when a command asks.

## Moving a repository across

Adoption grants nothing. In this order:

1. **Read first**: the repository's operating context, and the authorities it
   already has. What it is for, who may land, its instructions, its rulings,
   and what already runs by itself.
2. **Measure three things apart**: GitHub, the committed default branch, and
   the active clone. `jalon onboard` reads GitHub and the clone, and the
   tracked files it lists are those of the clone's index: after `git fetch
   origin`, read the default branch's own with
   `git show origin/<default branch>:<path>`. Write down what could not be
   read.
3. **Account for** every existing protection, permission and exception: kept,
   replaced and by what, or ended and on whose word.
4. **Get each change outside the tracked files authorized by name** before it
   is made: a label, a setting on GitHub, the folder git runs hooks from, an
   installed hook. An existing grant for that exact act suffices.
5. **Keep the checks in force** until their replacements are verified.
6. **Land the adoption by the rules and the release already in force**, not
   by the ones it brings.
7. **Verify the remote before a landing is repeated**: a command that failed
   may have landed the change. After `git fetch origin`, `git merge-base
   --is-ancestor <commit> refs/remotes/origin/<default branch>` exits 0 where
   the commit has landed and 1 where it has not. The branch's tip alone does
   not show it, once another change has landed after. Where GitHub writes the
   landed commit, the pull request's state shows it: `gh pr view <n> --repo
   <the repository's address> --json state,mergeCommit`.
8. **After a landing, check apart**: the landed commit; the branch on the
   remote; the local branch and its worktree; the checkout of the default
   branch; and any deploy or publication.
9. **Report** the measurements before and after, the exceptions kept, and
   what is left.
