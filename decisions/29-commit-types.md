# Which commit types and scopes does jalon declare for itself, and which does it give by default?

Decision 29, closed 2026-11-30. Issue: https://github.com/picosam/jalon/issues/29

## Rulings

The maintainer's words, each with the clock read after it, as the ruling comment on #29 quotes them with the options put and the stress test: https://github.com/picosam/jalon/issues/29#issuecomment-7275036777

- 2026-11-30 09:53:16 UTC, which types this repository's `jalon.toml` declares: "Four kinds (Recommended)"
- 2026-11-30 09:53:16 UTC, this repository's scopes: "No scopes (Recommended)"
- 2026-11-30 09:57:30 UTC, `change`, `fix`, `document`, `revert` kept with a written meaning, or renamed to `feat`, `fix`, `docs`, `revert`: "As recommended, but also stress-test this logic against the fact that all this prose should be agent-friendly (LLM-efficient) and easily searchable/retrievable by agents later. I mean, that is the main reason we're using this with jalon-operated repositories after all, right?"
- 2026-11-30 09:57:30 UTC, `refactor` merged into `maintain`, kept as is, or merged into `change`: "Again, as recommended, but with the caveat of my previous reply."
- 2026-11-30 09:57:30 UTC, `guard`, `test`, `design`, `record`, `deliver`, `maintain` kept with a written meaning, dropped from the defaults, or kept with no meaning written: "Same as my previous reply!"
- 2026-11-30 09:57:30 UTC, a repository that declares no scope, any scope refused or any accepted unchecked: "Refused, as today (Recommended)"
- 2026-11-30 10:01:33 UTC, the defaults as one ordered list, the first type that fits being the type, their meanings beside the list in the code and printed when a subject is refused: "Ordered, shown at refusal (Recommended)"
- 2026-11-30 10:01:33 UTC, a record of this decision in `decisions/`, landed in the task issue's pull request: "Yes, in the task's PR (Recommended)"

## Would overturn

- **Four kinds.** Not taken: three, without `revert`, which refuses git's own revert subject; two, a words-only change written `change`, which put two more subjects on `main` to rewrite and loses the search for a change that alters nothing the work does; all eleven, which keeps seven types no commit of this repository has carried (the measurement on #29). Overturned once this repository's history holds work an agent needs to find apart and the four give one word, such as changes to tests alone.
- **No scopes.** Not taken: one scope per part of the tool, one more word a writer can get wrong where a search by path is exact. Overturned by a search an agent needs that no path answers.
- **The four kept under their names, with a meaning.** Not taken: `feat` and `docs` for `change` and `document`, which puts the 11 subjects on `main` typed `change` or `document` (the measurement on #29) among those to rewrite, for names that already pass the stress test: one short word each, and no collision for a search anchored at the start of a subject. Overturned by agents or tools that read these subjects and cannot be told the names.
- **`refactor` written `maintain`.** Not taken: kept as is, a second word for work meant to change nothing the work does, so the same work could take either; merged into `change`, which loses the search for such work. Overturned if a search needs restructured code apart from other upkeep.
- **The other six kept, with a meaning.** Not taken: dropped from the defaults, which leaves a repository whose work is data, decisions or deliverables without its word; kept with no meaning, which is how the same work came to read two ways. Overturned if, across the repositories that adopt jalon, one of the six stays unused, or two are found given to the same work.
- **No scope declared, any scope refused.** Not taken: any scope accepted unchecked, a word no list holds, which a search cannot rely on. Overturned by repositories that want scopes they never list.
- **Ordered, shown at refusal.** Not taken: the ordered list in the README only, which never reaches the agent choosing a type; the meanings unordered, which left two overlaps: a words-only change in a repository whose work is prose as `change` or `document`, and a new check in jalon as `guard` or `change`. Overturned by work that the order types otherwise than an agent searching later looks for it.
- **A record in `decisions/`, in the task's pull request.** Not taken: no record file, which leaves the rulings only in the issue's comments, outside `decisions/index.jsonl`. Overturned if no later scoping reads the records.
