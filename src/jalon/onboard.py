"""onboard: measure the checkout's repository, read-only, and print its figures and what it lacks.

Every call to `gh` is a read and every git command reads the clone as it is: nothing is fetched, and nothing is
written, here or on GitHub. What it prints names the repository and its folders: it goes to standard output only.
"""

from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import tomllib
from collections import Counter
from pathlib import Path

from . import commit, leak
from .leak import Refused
from .park import _gh, _here, _repository
from .start import HOOKS
from .status import _api

LABELS = ("decision", "parked", "none", "quick", "full")
STATUSES = ("jalon/tests", "jalon/title", "jalon/review")
RULED = "decisions/92-landing-under-a-required-pull-request.md"  # a push where a rule requires a pull request
SECTION = "What jalon needs of a repository"  # the README's section, and its entries as it titles them
NO_RULE = "No rule requires the three statuses"
STATUSES_ALONE = "The three statuses required, and no pull request"
APPROVAL = "A pull request and an approval required"
SIGNED = "Signed commits required"
UNMEASURED = "Not supported, or not measured"
MEASURED = {"required_status_checks", "pull_request", "required_signatures", "deletion", "non_fast_forward",
            "required_linear_history"}  # the rule types the runs that section links were made under
INSTRUCTIONS = re.compile(r"(^|/)(AGENTS|CLAUDE|GEMINI|SKILL)\.md$|^\.(claude|agents|codex)/")
FULL = {"labels": 1000, "merged pull requests": 10000}  # a list that comes back this long is not all read: refused
UTC = datetime.UTC
NOT_CARRIED = ("placing the hooks: each clone places them by hand",
               "a landing with no pull request",
               "a type that takes no scope",
               "a check of a commit's type against its paths",
               "a data place that is the start of a file name: a data place is a folder",
               "a `codex` that is not on `PATH`")


def _git(*args: str, input: str = "") -> str:
    os.environ["GIT_NO_LAZY_FETCH"] = "1"  # a partial clone is read as it is: an object it lacks is not fetched
    return leak._git(".", *args, input=input)


def _plain(value: object) -> object:
    """An answer of GitHub's without its addresses."""
    if isinstance(value, dict):
        return {key: _plain(each) for key, each in value.items() if key != "url" and not key.endswith("_url")}
    return [_plain(each) for each in value] if isinstance(value, list) else value


def _names(names: object) -> str:
    return ", ".join(str(name) for name in names) or "none"


def _landings(*more: str, input: str = "") -> list[tuple[str, bool, int, str, list[str]]]:
    """The commits one `git log` gives: each one's id, whether it is a merge commit, its committer time, its subject
    and, with `--name-only`, the paths it changes against its first parent, as git holds them, unquoted (`-z`)."""
    out = _git("log", "-z", "--format=%x01%H%x02%P%x02%ct%x02%s", *more, input=input)
    found = []
    for entry in out.split("\x01")[1:]:
        head, _, names = entry.partition("\0")
        sha, parents, when, subject = head.split("\x02", 3)
        found.append((sha, " " in parents, int(when), subject,
                      [name.removeprefix("\n") for name in names.split("\0") if name.strip("\n")]))
    return found


def _stamp(when: datetime.datetime) -> str:
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def onboard(since: str | None = None, draft: Path | None = None) -> None:
    began = datetime.datetime.now(UTC).replace(microsecond=0)
    start = began - datetime.timedelta(days=90)
    if since is not None:
        try:
            start = datetime.datetime.fromisoformat(since).replace(microsecond=0)  # counted as it is printed
        except ValueError:
            start = datetime.datetime.min
        if start.tzinfo is None:
            raise Refused(f"--since {since!r} is not a time with its UTC offset, as 2026-01-31T00:00:00+00:00: "
                          "a date alone would move with the hour of the run")
    table = vocabulary = None
    if draft is not None:
        try:
            table = tomllib.loads(Path(draft).read_text(encoding="utf-8")).get("commits")
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
            raise Refused(f"the draft {draft} cannot be read as TOML: {error}") from None
        if table is None:
            raise Refused(f"the draft {draft} holds no [commits] table")
        vocabulary = commit.rules(table)

    if _git("rev-parse", "--is-shallow-repository").strip() == "true":
        raise Refused("this clone is shallow: its history stops short of the repository's, so it is not measured "
                      "(git fetch --unshallow completes it)")
    repo = _repository()
    host, path = _api(repo)

    def whole(kind: str, text: str) -> list:
        """A list `gh` cuts at a length, refused where it comes back that long."""
        if len(found := json.loads(text)) >= FULL[kind]:
            raise Refused(f"the repository holds {FULL[kind]:,} {kind} or more, and this version reads no more of them")
        return found

    def given(setting: str, yes: str = "true", no: str = "false") -> str:
        """A setting of the repository's as GitHub gives it, which it does not to every account."""
        return "not given" if (value := facts.get(setting)) is None else yes if value else no

    def read(tail: str = "", *pages: str) -> tuple[object, str]:
        """GitHub's answer to one read: what it holds, or None and the words of its refusal."""
        try:
            return json.loads(_gh("api", path + tail, "--hostname", host, *pages, env=_here())), ""
        except Refused as refusal:
            return None, str(refusal).split(": ", 1)[-1]

    def listed(tail: str, key: str | None = None) -> tuple[list | None, str]:
        """A list GitHub gives in pages, every page of it."""
        pages, why = read(tail, "--paginate", "--slurp")
        return (None if pages is None else [each for page in pages for each in (page[key] if key else page)]), why

    facts, why = read()
    if facts is None:
        raise Refused(f"GitHub does not give the repository {repo}: {why}")
    default = facts["default_branch"]
    print(f"jalon onboard: {repo}, measured at {_stamp(began)}. Nothing was fetched and nothing written.")

    print("\n## The repository on GitHub\n")
    print(f"visibility: {facts.get('visibility')}")
    print("merge methods: " + ", ".join(f"{method} {given(f'allow_{method}', 'allowed', 'not allowed')}"
                                        for method in ("merge_commit", "squash_merge", "rebase_merge")))
    for setting in ("allow_auto_merge", "delete_branch_on_merge"):
        print(f"{setting}: {given(setting)}")
    rule, why = read(f"/branches/{default}/protection")
    unread = rule is None and "Branch not protected" not in why  # GitHub's words for a branch with no rule
    print(f"rule on {default}: " + (json.dumps(_plain(rule)) if rule is not None else
                                    f"{'not read' if unread else 'none GitHub gives'}: {why}"))
    rulesets, why = listed("/rulesets")
    print("rulesets: " + (why if rulesets is None else _names(
        f"{each.get('name')} ({each.get('target')}, {each.get('enforcement')})" for each in rulesets)))
    applied, why = listed(f"/rules/branches/{default}")  # the rules of every ruleset that applies; no branch rule
    print(f"rules that apply to {default}: " + (why if applied is None else _names(
        each.get("type") for each in applied)))
    held = {label["name"] for label in whole("labels", _gh(
        "label", "list", "--repo", repo, "--limit", str(FULL["labels"]), "--json", "name", env=_here()))}
    labels = [label for label in LABELS if label not in held]
    print(f"labels held: {_names(label for label in LABELS if label in held)}; lacking: {_names(labels)}")
    workflows, why = listed("/actions/workflows", "workflows")
    print("workflows GitHub lists: " + (why if workflows is None else _names(
        f"{each.get('path')} ({each.get('state')})" for each in workflows)))
    people, why = listed("/collaborators")
    print("collaborators: " + (why if people is None else _names(
        f"{each.get('login')} ({each.get('role_name')})" for each in people)))
    keys, why = listed("/keys")
    print(f"deploy keys: {why if keys is None else len(keys)}")

    print("\n## This clone and this machine\n")
    folder = _git("rev-parse", "--git-path", "hooks").removesuffix("\n")
    try:
        configured = "core.hooksPath is " + _git("config", "--get", "core.hooksPath").removesuffix("\n")
    except Refused:
        configured = "core.hooksPath is not set"
    hooks = [hook for hook in HOOKS if not (os.path.isfile(at := os.path.join(folder, hook)) and os.access(at, os.X_OK))]
    print(f"hooks folder: {folder} ({configured}); executable there: "
          f"{_names(hook for hook in HOOKS if hook not in hooks)}; lacking: {_names(hooks)}")
    tracked = [name for name in _git("ls-files", "-z", "--full-name", ":/").split("\0") if name]
    print(f"tracked under .github: {_names(name for name in tracked if name.startswith('.github/'))}")
    print(f"tracked instruction files: {_names(name for name in tracked if INSTRUCTIONS.search(name))}")
    scope = [name for name in tracked if re.search(r"(^|/)scope/SKILL\.md$", name)]
    worktrees = _git("worktree", "list", "--porcelain").split("\n")
    print(f"worktrees: {sum(line.startswith('worktree ') for line in worktrees)}; {default} is "
          + ("checked out in one" if f"branch refs/heads/{default}" in worktrees else "checked out in none"))
    print(f"private list: {'held' if leak.list_path().is_file() else 'not held'} at {leak.list_path()}")
    for tool in ("gitleaks", "codex"):
        print(f"{tool} on PATH: {shutil.which(tool) or 'no'}")

    ref = f"refs/remotes/origin/{default}"
    print(f"\n## How changes land on {default}\n")
    here = _git("rev-parse", "--verify", f"{ref}^{{commit}}").strip()
    there, why = read(f"/commits/{default}")
    print(f"{ref} in this clone: {here}\n{default} on GitHub: " + (f"not read: {why}" if there is None else there["sha"]))
    if there is not None and here != there["sha"]:
        print("The two differ, and nothing was fetched: what follows counts the clone's copy.")
    pulls = whole("merged pull requests", _gh(
        "pr", "list", "--repo", repo, "--state", "merged", "--base", default,
        "--limit", str(FULL["merged pull requests"]), "--json", "number,mergeCommit", env=_here()))
    merged = {pull["mergeCommit"]["oid"] for pull in pulls if pull.get("mergeCommit")}
    months: dict[str, list[int]] = {}
    inside = []  # the period's landings, by their own committer times: git's --since stops at the first older commit
    for sha, merge, when, _, _ in _landings("--first-parent", here):
        row = months.setdefault(datetime.datetime.fromtimestamp(when, UTC).strftime("%Y-%m"), [0, 0, 0])
        row[0], row[1], row[2] = row[0] + 1, row[1] + merge, row[2] + (sha in merged)
        inside += [sha] * (start.timestamp() <= when <= began.timestamp())
    print(f"merged pull requests GitHub lists into {default}: {len(pulls)}")
    print("month (UTC): landings, merge commits, merge commit of a merged pull request")
    for month in sorted(months):
        print(f"{month}: {months[month][0]}, {months[month][1]}, {months[month][2]}")

    period = _landings("--name-only", "--diff-merges=first-parent", "--no-renames", "--no-walk=unsorted", "--stdin",
                        input="\n".join(inside)) if inside else []
    print(f"\n## The period, from {_stamp(start)} to {_stamp(began)}\n")
    print(f"landings: {len(period)}; merge commits: {sum(merge for _, merge, _, _, _ in period)}; "
          f"merge commit of a merged pull request: {sum(sha in merged for sha, *_ in period)}")
    words = Counter((re.match(r"\w+|\S+", subject) or [""])[0] or "(empty)" for _, _, _, subject, _ in period)
    print("first word of each subject: " + _names(f"{word} {count}" for word, count in words.most_common()))
    alone: Counter[str] = Counter()
    several = empty = 0
    for *_, names in period:
        entries = {name.split("/", 1)[0] for name in names}
        if len(entries) == 1:
            alone[entries.pop()] += 1
        several, empty = several + (len(entries) > 1), empty + (not names)
    print("landings that touch one top-level entry alone: "
          + _names(f"{entry} {count}" for entry, count in alone.most_common()))
    print(f"landings that touch two or more: {several}; landings that change no path: {empty}")
    if vocabulary is None:
        print("No --draft was given: the first words stand alone, and no [commits] is proposed.")
    else:
        reasons = Counter(commit.judge(subject, vocabulary) for _, _, _, subject, _ in period)
        print(f"subjects the draft passes: {reasons.pop(None, 0)} of {len(period)}")
        for reason, count in reasons.most_common():
            print(f"  refused {count}: {reason}")
        data = [merge for _, merge, _, _, names in period if names and all(
            any(name.encode().startswith(place + b"/") for place in vocabulary["data"]) for name in names)]
        print(f"landings whose every path lies in a declared data folder: {len(data)}; merge commits: {sum(data)}")

    print("\n## Proposal\n")
    print(f"labels to create: {_names(labels)}")
    print(f"hooks to place in {folder}: {_names(hooks)}")
    print("the scope skill: " + (f"tracked as {_names(scope)}" if scope else
                                 "no tracked SKILL.md sits in a folder named scope"))
    checks = (rule or {}).get("required_status_checks") or {}
    required = set(checks.get("contexts") or []) | {check.get("context") for check in checks.get("checks") or []}
    reviews = (rule or {}).get("required_pull_request_reviews")
    pull, approvals = reviews is not None, (reviews or {}).get("required_approving_review_count") or 0
    signed = bool(((rule or {}).get("required_signatures") or {}).get("enabled"))
    others: list[str] = []  # what applies and the README's section holds no measurement for
    for each in applied or []:
        kind, asked = each.get("type"), each.get("parameters") or {}
        if kind == "required_status_checks":
            required |= {check.get("context") for check in asked.get("required_status_checks") or []}
        elif kind == "pull_request":
            pull, approvals = True, max(approvals, asked.get("required_approving_review_count") or 0)
            others += [name for name in ("required_reviewers", "require_code_owner_review") if asked.get(name)]
        elif kind == "required_signatures":
            signed = True
        elif kind not in MEASURED:
            others.append(str(kind))
    lost = [name for name, gone in (("the branch rule", unread), ("the rules that apply", applied is None)) if gone]
    if lost:
        print(f"the rule on {default}: not read: {' and '.join(lost)}; so nothing is said of the statuses, of signed "
              "commits or of a pull request, and no situation is named")
    else:
        print(f"the rule on {default}: " + ("GitHub gives no branch rule; " if rule is None else "")
              + f"required of the three statuses: {_names(name for name in STATUSES if name in required)}; "
              f"not required: {_names(name for name in STATUSES if name not in required)}; signed commits are "
              f"{'required' if signed else 'not required'}; a pull request is " + (
                  "not required" if not pull else
                  "required, and the count of approving reviews it asks for is zero" if not approvals else
                  f"required, with {approvals} approving review{'s' * (approvals > 1)}: GitHub takes the push of an "
                  f"approved head, as jalon's {RULED} says"))
        print(f"rules that apply and that jalon has not measured: {_names(dict.fromkeys(others))}")
        named = [APPROVAL if approvals else UNMEASURED if pull else
                 STATUSES_ALONE if required.issuperset(STATUSES) else NO_RULE] + [SIGNED] * signed
        print(f'the situation, as the README\'s "{SECTION}" titles it: '
              + "; ".join(dict.fromkeys(named + [UNMEASURED] * bool(others))))
    print("branches deleted on merge: " + given("delete_branch_on_merge", "yes",
                                                "no: a landed head branch stays until it is deleted by hand"))
    if table is None:
        print("[commits]: none proposed, as no --draft was given")
    else:
        print("the draft's table, for jalon.toml:\n\n[commits]")
        for key, value in table.items():
            text = {name: json.dumps(use, ensure_ascii=False) for name, use in (
                value.items() if isinstance(value, dict) else [("", value)])}  # a JSON string or list is TOML's too
            print(f"{key} = " + ("{ " + ", ".join(f"{json.dumps(name, ensure_ascii=False)} = {use}"
                                                  for name, use in text.items()) + " }"
                                 if isinstance(value, dict) else text[""]))
        print()
    print("[tests]: none proposed; a session reads the repository's own files for its test commands")
    print("\nWhat this version of jalon does not carry:")
    for item in NOT_CARRIED:
        print(f"- {item}")
