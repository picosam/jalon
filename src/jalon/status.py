"""status: post `jalon/tests`, `jalon/title` and `jalon/review` on a pull request's head commit.

The tests are the commands listed under `[tests]` in `jalon.toml`, read as the
repository's default branch holds it on GitHub, so a pull request cannot change
the commands that judge it. They run in this checkout, which must be clean and
at the pull request's head. The title is checked against the private list on a
repository that is not private, and against the vocabulary the default branch
declares under `[commits]`; every description sent to a repository that is not
private passes the private list first. The review status is posted on the
maintainer's word, quoted in a comment.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import tomllib
from urllib.parse import urlsplit

from . import commit, leak
from .leak import Refused
from .park import _gh, _here, _repository

DECLARATION = "jalon.toml"


def _api(repo: str) -> tuple[str, str]:
    """The host of a repository's address and its path in GitHub's API."""
    address = urlsplit(repo)
    return address.hostname or "github.com", "repos/" + address.path.strip("/").removesuffix(".git")


def _pull(repo: str, number: int, fields: str = "state,headRefOid,title") -> dict:
    return json.loads(_gh("pr", "view", str(number), "--repo", repo, "--json", fields, env=_here()))


def _git(*args: str) -> str:
    return leak._git(".", *args).strip()


def declared_tests(text: str) -> list[str]:
    """The commands of a declaration's `[tests]` table, refusing one this
    version cannot run: only `place = "here"` and a list of commands."""
    try:
        tests = tomllib.loads(text).get("tests")
    except tomllib.TOMLDecodeError as error:
        raise Refused(f"{DECLARATION} on the default branch is not TOML: {error}") from None
    if not isinstance(tests, dict):
        raise Refused(f"{DECLARATION} on the default branch has no [tests] table")
    if extra := sorted(set(tests) - {"place", "commands"}):
        raise Refused(f"[tests] holds {extra[0]!r}, which this version does not read")
    if tests.get("place") != "here":
        raise Refused(f'[tests] has place = {tests.get("place")!r}: jalon status tests runs place = "here" only')
    commands = tests.get("commands")
    if not (isinstance(commands, list) and commands and all(isinstance(each, str) and each.strip() for each in commands)):
        raise Refused("[tests] commands must be a list of one or more commands")
    return commands


def _declaration(repo: str) -> str | None:
    """`jalon.toml` as the default branch holds it on GitHub (no ref is asked), or None where it holds none."""
    host, path = _api(repo)
    try:
        return _gh("api", f"{path}/contents/{DECLARATION}", "--hostname", host,
                   "-H", "Accept: application/vnd.github.raw+json", env=_here())
    except Refused as refusal:
        if "(HTTP 404)" in str(refusal):
            return None
        raise


def _post(repo: str, sha: str, context: str, state: str, description: str) -> None:
    """Visibility is read now, not when the command started: a run can take minutes. The status is sent once:
    sent again after a first run that arrived, it could land after a newer status for the same commit and
    context, and GitHub reads the latest."""
    if leak.is_public(repo):
        leak.check_text(description)
    host, path = _api(repo)
    _gh("api", f"{path}/statuses/{sha}", "--hostname", host, "-f", f"state={state}", "-f", f"context={context}",
        "-f", f"description={description}", env=_here(), once=True)
    print(f"{context}: {state} on {sha[:7]}: {description}")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _path(top: str) -> str:
    """`PATH` for a declared command: where jalon runs from a virtual environment, whose folder `uv run` and `uvx`
    put first, that folder goes last, so `python3` and the other tools it holds are the machine's where it has them.
    An entry that is not absolute is read from `top`, where the command runs."""
    entries = os.environ.get("PATH", "").split(os.pathsep)
    if sys.prefix == sys.base_prefix:
        return os.pathsep.join(entries)
    own = os.path.dirname(sys.executable)
    kept = [entry for entry in entries if os.path.realpath(os.path.join(top, entry)) != os.path.realpath(own)]
    return os.pathsep.join(kept + [own] * (len(kept) < len(entries)))


def _run(command: str, top: str) -> tuple[int, str]:
    """One command, with `sh -c` at the top of the checkout: what it prints on either stream goes on to standard
    output as it comes, a line not yet ended included, and its last line that is not blank is kept as printed."""
    kept = b""
    sys.stdout.flush()
    with subprocess.Popen(["sh", "-c", command], cwd=top, env={**os.environ, "PWD": top, "PATH": _path(top)},
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
        while chunk := process.stdout.read1():
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
            kept = (kept + chunk)[-65536:]
    lines = [line for line in kept.decode(errors="replace").splitlines() if line.strip()]
    return process.returncode, lines[-1] if lines else ""


def _counts(base: str, head: str) -> list[list[str]]:
    """The lines added and deleted, and the path, of each file that differs between two commits or trees."""
    entries = leak._git(".", "diff", "--numstat", "-z", "--no-renames", base, head).split("\0")
    return [entry.split("\t", 2) for entry in entries if entry]


def _table(base: str, head: str) -> str:
    """The lines of each file the change touches, at `base` and at `head`, as git counts them in the two commits."""
    rows, before, after = [], 0, 0
    held = {path: added for added, _, path in _counts(_git("hash-object", "-t", "tree", "/dev/null"), head)}
    for added, deleted, path in _counts(base, head):
        if added == "-":  # a file git counts no lines in, as it is not text
            continue
        now = int(held.get(path, 0))
        was = now - int(added) + int(deleted)
        rows.append(f"| `{path}` | {was:,} | {now:,} |")
        before, after = before + was, after + now
    rows.append(f"| All {len(rows)} | {before:,} | {after:,} |")
    return "| File | Before | After |\n|---|---:|---:|\n" + "\n".join(rows) + "\n"


def tests(number: int) -> int:
    """Run the declared tests here, at pull request `number`'s head, post `jalon/tests`, then state on the pull
    request in one comment what each command printed, with the lines of each file the change touches."""
    repo = _repository()
    pull = _pull(repo, number, "state,headRefOid,baseRefName")
    if pull["state"] != "OPEN":
        raise Refused(f"pull request {number} is {pull['state'].lower()}, not open: nothing is posted")
    head = pull["headRefOid"]
    if (here := _git("rev-parse", "HEAD")) != head:
        raise Refused(f"this checkout is at {here[:7]}, not at pull request {number}'s head {head[:7]}")
    if _git("status", "--porcelain"):
        raise Refused("git status shows changes in this checkout: the tests would not run the head commit")
    if (text := _declaration(repo)) is None:
        raise Refused(f"the default branch holds no {DECLARATION}")
    commands = declared_tests(text)
    top = leak._git(".", "rev-parse", "--show-toplevel").removesuffix("\n")  # a name may end in a space
    base = _git("merge-base", head, f"refs/remotes/origin/{pull['baseRefName']}")
    table = _table(base, head)
    began, ran = _now(), []
    for place, command in enumerate(commands, 1):
        print(f"jalon: {place} of {len(commands)}: {command}", file=sys.stderr, flush=True)
        ran.append((command, *_run(command, top)))
        if ran[-1][1] != 0:
            break
    ended, code = _now(), ran[-1][1]
    if (now := _git("rev-parse", "HEAD")) != head:
        raise Refused(f"the checkout moved from {head[:7]} to {now[:7]} while the commands ran: nothing is posted")
    if code != 0:
        _post(repo, head, "jalon/tests", "failure",
              f"Command {len(ran)} of {len(commands)} exited {code} at {head[:7]}; run here by jalon status tests")
    else:
        _post(repo, head, "jalon/tests", "success",
              f"{len(commands)} commands passed at {head[:7]}; run here by jalon status tests")
    shown = "\n".join(f"$ {each}\n" + (f"{last}\n" if last else "") + f"exit {exit}" for each, exit, last in ran)
    comment = (f"`jalon/tests` is posted as `{'failure' if code else 'success'}` on `{head[:7]}`: the commands the "
               f"default branch declares, run here by `jalon status tests` from {began} to {ended}. Each command, the "
               f"last line it printed and its exit code:\n\n````\n{shown}\n````\n"
               + (f"\nThe {len(commands) - len(ran)} after it did not run.\n" if len(ran) < len(commands) else "")
               + f"\nThe lines of each file the change touches, at `{base[:7]}` and at `{head[:7]}`:\n\n{table}")
    if leak.is_public(repo):
        try:
            leak.check_text(comment)
        except Refused as refusal:
            print(f"jalon: the comment of what each command printed is not posted: {refusal}", file=sys.stderr)
            return 1
    print(_gh("pr", "comment", str(number), "--repo", repo, "--body-file", "-", input=comment, env=_here(),
              once=True).strip())
    return 1 if code else 0


def title(number: int) -> int:
    """Check pull request `number`'s title and post `jalon/title`: against the private list on a repository that is
    not private, and against the vocabulary the default branch's `jalon.toml` declares under `[commits]`."""
    repo = _repository()
    text = _declaration(repo)
    vocabulary = None if text is None else commit.declared(text, "on the default branch")
    public = leak.is_public(repo)
    if not public and vocabulary is None:
        raise Refused("on a private repository whose default branch declares no [commits], "
                      "jalon status title checks nothing yet: nothing is posted")
    pull = _pull(repo, number)
    checked = " and ".join(["the private list"] * public + ["the declared vocabulary"] * (vocabulary is not None))
    if public:
        try:
            leak.check_text(pull["title"])
        except Refused as refusal:
            print(f"jalon: the title: {refusal}", file=sys.stderr)
            _post(repo, pull["headRefOid"], "jalon/title", "failure",
                  "The title does not pass the private list; posted by jalon status title")
            return 1
    if vocabulary is not None and (why := commit.judge(pull["title"], vocabulary)):
        print(f"jalon: the title: {why}", file=sys.stderr)
        _post(repo, pull["headRefOid"], "jalon/title", "failure",
              f"The title does not read as {DECLARATION} [commits] allows; posted by jalon status title")
        return 1
    _post(repo, pull["headRefOid"], "jalon/title", "success", f"The title passes {checked}; posted by jalon status title")
    return 0


REVIEWED = "On the maintainer's word, quoted in a comment on the pull request; posted by jalon status review"


def review(number: int, word: str, expected: str | None = None) -> int:
    """Post `jalon/review` on pull request `number`'s head on the maintainer's word: one comment quoting the words,
    then the status. Nothing here checks who said them. With `expected`, a head that is not that commit refuses. On a
    repository that is not private, the words, the comment and the description pass the private list first."""
    if not word.strip():
        raise Refused("--word is empty: jalon/review is posted on the maintainer's word, quoted")
    repo = _repository()
    pull = _pull(repo, number)
    if pull["state"] != "OPEN":
        raise Refused(f"pull request {number} is {pull['state'].lower()}, not open: nothing is posted")
    head = pull["headRefOid"]
    if expected is not None and head != expected:
        raise Refused(f"pull request {number}'s head is {head}, not {expected}: nothing is posted")
    comment = (f"`jalon/review` is posted on `{head[:7]}` on the maintainer's word:\n\n> "
               + word.replace("\n", "\n> ") + "\n\nPosted by `jalon status review`.")
    if leak.is_public(repo):
        leak.check_text(word)  # as given: the quote mark before each line of the comment can break a match
        leak.check_text(comment)
        leak.check_text(REVIEWED)  # before the comment: a refused description would leave a comment with no status
    _gh("pr", "comment", str(number), "--repo", repo, "--body-file", "-", input=comment, env=_here(), once=True)
    _post(repo, head, "jalon/review", "success", REVIEWED)
    return 0
