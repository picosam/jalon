"""land: push a pull request's tested head to its base branch, then finish its work in this clone.

GitHub's branch rule refuses a push whose commit lacks a required status, and shows the pull request merged once its
head is on the base branch. What is ours: refusing a pull request that is not open, a head that is not the commit
given with `--head`, a head that is not one commit on the base branch's commit at `origin`, and, after those, a head
on which the newest status of any one of `jalon/tests`, `jalon/title` and `jalon/review`, as GitHub gives them, is
not `success`, one it does not carry included; the push through `jalon push`, and `jalon finish` at once after it,
which takes the pull request as landed where `origin` holds the head: nothing waits for GitHub. Who posted a status
is not read, nor a status that changes between the read and the push. `--no-statuses` makes no read, for a
repository that does not post the three. It posts no status.
"""

from __future__ import annotations

import json
import sys

from . import leak
from .finish import finish
from .leak import Refused
from .park import _gh, _here, _repository
from .status import _api

STATUSES = ("jalon/tests", "jalon/title", "jalon/review")


def land(number: int, expected: str | None = None, statuses: bool = True) -> int:
    """Land pull request `number`: 0 once its head is on the base branch and its work is finished here, 3 where the
    head is on the base branch and `jalon finish` refused. With `expected`, a head that is not that commit refuses.
    Without `statuses`, the head's statuses are not read."""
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
    if not statuses:
        print(f"jalon: the three statuses of {head} were not read: --no-statuses", file=sys.stderr)
    else:
        host, path = _api(repo)
        try:
            pages = json.loads(_gh("api", f"{path}/commits/{head}/statuses", "--hostname", host, "--paginate",
                                   "--slurp", env=_here()))
        except Refused as refusal:
            raise Refused(f"the statuses of pull request {number}'s head {head} were not read: {refusal}; nothing is "
                          "pushed") from None
        newest = {}  # the newest of a context: created last, the greatest id where two share a time
        for each in sorted((one for page in pages for one in page), key=lambda one: (one["created_at"], one["id"])):
            newest[each["context"]] = each["state"]
        if missed := [f"{context} {newest.get(context, 'none')}" for context in STATUSES
                      if newest.get(context) != "success"]:
            raise Refused(f"pull request {number}'s head {head} lands only with the newest of {', '.join(STATUSES)} "
                          f"at success, and has {', '.join(missed)}: nothing is pushed")
    if leak.push(["origin", f"{head}:refs/heads/{base}"]):
        raise Refused(f"the push of {head} to {base} was refused: nothing is landed")
    try:
        done = finish(number, pushed=head)
    except Refused as refusal:
        why = " ".join(line.strip() for line in str(refusal).splitlines())  # git can give its reason on several
        print(f"jalon: landed {head} on {base}; the clone is not tidied: {why}; once the cause is gone, run "
              f"jalon finish {number}", file=sys.stderr)
        return 3  # not a refusal's 1: the head has landed; nor argparse's 2
    print(f"landed {head} on {base}; {done}")
    return 0
