"""finish: end a merged pull request's work in this clone.

GitHub holds the merge and deletes the branch there. What is ours: the
refusals that keep a branch whose work is not the merged head, and the git
commands, in order, that bring this clone onto the base branch and delete the
local branch, which `git branch -d` refuses after a squash merge.
"""

from __future__ import annotations

import json

from . import leak
from .leak import Refused
from .park import _gh, _here, _repository

FIELDS = "state,headRefName,headRefOid,baseRefName,isCrossRepository"


def _on() -> str | None:
    """The branch `HEAD` is on, in full; None where it is detached."""
    try:
        return leak._git(".", "symbolic-ref", "--quiet", "HEAD").removesuffix("\n")
    except Refused:
        return None


def _at(head: str) -> str | None:
    """The commit branch `head` points at; None where this clone has no such branch. `git show-ref --verify`
    reads that ref and no other: `git rev-parse` would read a tag named `refs/heads/<head>` in its place."""
    try:
        return leak._git(".", "show-ref", "--verify", "--hash", f"refs/heads/{head}").removesuffix("\n")
    except Refused:
        return None


def finish(number: int, pushed: str | None = None) -> str:
    """Delete pull request `number`'s branch here once it has merged, or, run by `jalon land`, once `origin`'s base
    branch is at `pushed`, the head it pushed, whatever GitHub shows; returns the line that says what was done."""
    repo = _repository()
    pull = json.loads(_gh("pr", "view", str(number), "--repo", repo, "--json", FIELDS, env=_here()))
    if pushed is None and pull["state"] != "MERGED":
        raise Refused(f"pull request {number} is {pull['state'].lower()}, not merged: nothing is changed")
    if pull["isCrossRepository"]:
        raise Refused(f"pull request {number}'s head is in another repository: nothing is changed")
    head, base, merged = pull["headRefName"], pull["baseRefName"], pushed or pull["headRefOid"]
    if (at := _at(head)) is None:
        raise Refused(f"this clone has no branch {head}: nothing is changed")
    if at != merged:
        raise Refused(f"branch {head} is at {at}, not at pull request {number}'s head {merged}: nothing is changed")
    # --no-optional-locks: a plain git status rewrites the index, and a refusal changes nothing.
    if _on() == f"refs/heads/{head}" and leak._git(".", "--no-optional-locks", "status", "--porcelain"):
        raise Refused(f"git status shows changes on branch {head}: nothing is changed")
    leak._git(".", "fetch", "--prune", "origin")
    if pushed and (tip := leak._git(".", "show-ref", "--verify", "--hash",
                                    f"refs/remotes/origin/{base}").strip()) != pushed:
        raise Refused(f"origin's {base} is at {tip}, not at {pushed}, the head pushed: branch {head} is kept")
    if _on() == f"refs/heads/{head}":
        leak._git(".", "switch", base)
    if _on() == f"refs/heads/{base}":
        leak._git(".", "merge", "--ff-only", f"refs/remotes/origin/{base}")  # a tag named origin/<base> would win
    if (now := _at(head)) != merged:  # a fetch can be configured to write into a local branch
        raise Refused(f"branch {head} moved from {merged} to {now} while git fetched: it is kept")
    leak._git(".", "branch", "-D", head)
    on = _on()
    where = f"HEAD is on {on.removeprefix('refs/heads/')}" if on else "HEAD is on no branch"
    return f"pull request {number} {'landed' if pushed else 'merged'}: deleted branch {head} (was {at[:7]}); {where}"
