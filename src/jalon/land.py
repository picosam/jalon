"""land: push a pull request's tested head to its base branch, then finish its work in this clone.

GitHub's branch rule refuses a push whose commit lacks a required status, and shows the pull request merged once its
head is on the base branch. What is ours: refusing a pull request that is not open, a head that is not the commit
given with `--head`, and a head that is not one commit on the base branch's commit at `origin`, the push through
`jalon push`, and `jalon finish` at once after it, which takes the pull request as landed where `origin` holds the
head: nothing waits for GitHub. It reads no status and posts none.
"""

from __future__ import annotations

import json
import sys

from . import leak
from .finish import finish
from .leak import Refused
from .park import _gh, _here, _repository


def land(number: int, expected: str | None = None) -> int:
    """Land pull request `number`: 0 once its head is on the base branch and its work is finished here. With
    `expected`, a head that is not that commit refuses."""
    repo = _repository()
    pull = json.loads(_gh("pr", "view", str(number), "--repo", repo, "--json", "state,headRefOid,baseRefName",
                          env=_here()))
    if pull["state"] != "OPEN":
        raise Refused(f"pull request {number} is {pull['state'].lower()}, not open: nothing is pushed")
    head, base = pull["headRefOid"], pull["baseRefName"]
    if expected is not None and head != expected:
        raise Refused(f"pull request {number}'s head is {head}, not {expected}: nothing is pushed")
    leak._git(".", "fetch", "origin")
    tip = leak._git(".", "show-ref", "--verify", "--hash", f"refs/remotes/origin/{base}").strip()  # never a tag
    if leak._git(".", "rev-list", "--parents", "-n", "1", head).split()[1:] != [tip]:
        raise Refused(f"pull request {number}'s head {head} is not one commit on {tip}, {base} at origin: rebase the "
                      "branch on it as one commit and test again; nothing is pushed")
    if leak.push(["origin", f"{head}:refs/heads/{base}"]):
        raise Refused(f"the push of {head} to {base} was refused: nothing is landed")
    try:
        done = finish(number, pushed=head)
    except Refused as refusal:
        print(f"jalon: landed {head} on {base}; the clone is not tidied: {refusal}", file=sys.stderr)
        return 1
    print(f"landed {head} on {base}; {done}")
    return 0
