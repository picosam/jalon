# Landing in this repository

> **A template.** Copy this file into your repository, name the copy in the
> section "How a change lands here" of your instruction file, fill each
> `<...>`, and delete the lines that start with `>`. As it stands it grants
> nothing. The page `docs/adopting.md`, of the same commit of jalon, says what
> each value is for.

This file holds what the `land` skill leaves to the repository: its grants,
then its values. The skill holds the steps.

## The grants

> One entry for each grant the skill marks, in its order. An entry left as it
> is grants nothing, and the skill stops there and asks. To fill one, replace
> its last words with:
>
> - the sentence that grants it, word for word;
> - the authority it names: who grants it;
> - its scope and its conditions: which changes, whose branch, on whose word;
> - its date, or the date of the dated ruling it carries out.
>
> A permission with no date is carried forward only once whoever grants it
> confirms it by name. The date of that confirmation becomes its date. A
> commit's date alone proves no grant.

- **Grant: hooks.** no grant here
- **Grant: review.** no grant here
- **Grant: no review.** no grant here
- **Grant: force push.** no grant here
- **Grant: landing.** no grant here
- **Grant: test exception.** no grant here
- **Grant: no issue.** no grant here
- **Grant: deploy.** no grant here
- **Grant: data commit.** no grant here

## Who lands

- The maintainer: `<whose word lands a change, and how it is given>`
- The sessions that may land: `<which, and which may not>`

## jalon here

- The pinned commit: `<the full commit id>`
- The run line: `<how jalon is run at that commit>`
- The hooks' source: `<the tracked folder or files>`
- How the hooks are activated: `<copied into the hooks folder, or run in place;
  by whom; in which checkouts>`

## The default branch

- The rule and the rulesets that apply: `<the rule, then each rule that
  applies with the ruleset it comes from, less what may not be public here>`
- What GitHub enforces: `<which statuses, what else, and who may bypass it>`
- What rests on procedure: `<the rest>`

## The review

> Give the reviewer as a role, and say where the model and the effort are
> chosen: a fixed value, or a value put to the maintainer each time.

| Depth | The reviewer's role | How the model is set | How the effort is set | Rounds |
|---|---|---|---|---|
| `none` | `<...>` | `<...>` | `<...>` | `<...>` |
| `quick` | `<...>` | `<...>` | `<...>` | `<...>` |
| `full` | `<...>` | `<...>` | `<...>` | `<...>` |

- The review question, put to the maintainer for each pull request: `<its
  words, and its possible answers>`
- Always reviewed at `full`: the categories the `scope` skill names for that
  depth; both skills, as installed at `<each place>`; this file; `jalon.toml`;
  and `<the other paths this repository protects>`

## The evidence

- Local test evidence: `<what a test run leaves outside the pull request,
  where it is kept, and who can read it>`
- Where the use of a test exception is recorded: `<the place, and what the
  record gives>`

## Conditions stronger than the skill's

> A condition leaves your repository's own text only where the `land` skill
> of the pinned commit states it. Keep here each condition that asks for more
> than the skill does, beside the grant or the step it binds.

- `<the grant or the step>`: `<the condition, who set it, its date>`

## After a landing

- What follows: `<the deploy or publication, its command, the changes that
  call for it and the checkout it runs from; or nothing>`
- What the session reports or tidies: `<...>`
