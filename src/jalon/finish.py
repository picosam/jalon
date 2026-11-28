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


def finish(number: int) -> str:
    """Delete pull request `number`'s branch here once it has merged; returns the line that says what was done."""
    repo = _repository()
    pull = json.loads(_gh("pr", "view", str(number), "--repo", repo, "--json", FIELDS, env=_here()))
    if pull["state"] != "MERGED":
        raise Refused(f"pull request {number} is {pull['state'].lower()}, not merged: nothing is changed")
    if pull["isCrossRepository"]:
        raise Refused(f"pull request {number}'s head is in another repository: nothing is changed")
    head, base, merged = pull["headRefName"], pull["baseRefName"], pull["headRefOid"]
    try:
        at = leak._git(".", "rev-parse", "--verify", "--quiet", f"refs/heads/{head}").removesuffix("\n")
    except Refused:
        raise Refused(f"this clone has no branch {head}: nothing is changed") from None
    if at != merged:
        raise Refused(f"branch {head} is at {at}, not at pull request {number}'s head {merged}: nothing is changed")
    if _on() == f"refs/heads/{head}" and leak._git(".", "status", "--porcelain"):
        raise Refused(f"git status shows changes on branch {head}: nothing is changed")
    leak._git(".", "fetch", "--prune", "origin")
    if _on() == f"refs/heads/{head}":
        leak._git(".", "switch", base)
    if _on() == f"refs/heads/{base}":
        leak._git(".", "merge", "--ff-only", f"refs/remotes/origin/{base}")  # a tag named origin/<base> would win
    leak._git(".", "branch", "-D", head)
    now = _on()
    where = f"HEAD is on {now.removeprefix('refs/heads/')}" if now else "HEAD is on no branch"
    return f"pull request {number} merged: deleted branch {head} (was {at[:7]}); {where}"
