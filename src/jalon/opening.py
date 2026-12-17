"""open: open an issue's pull request from the branch `HEAD` is on.

`gh pr create` opens it. What is ours: the body opens with the line that closes the issue, the title and the whole
body pass the private list on a repository that is not private, and nothing is created unless `origin` holds the
branch at `HEAD`'s commit. It pushes nothing, posts no status and does not judge the title.
"""

from __future__ import annotations

from pathlib import Path

from . import leak
from .finish import _on
from .leak import Refused
from .park import _gh, _here, _repository


def open(number: int, title: str, body_file: Path) -> str:
    """Open one ready pull request that closes issue `number`, against the default branch; returns its address."""
    repo = _repository()
    if (on := _on()) is None:
        raise Refused("HEAD is on no branch: a pull request is opened from a branch")
    branch = on.removeprefix("refs/heads/")
    default = _gh("repo", "view", repo, "--json", "defaultBranchRef", "--jq", ".defaultBranchRef.name",
                  env=_here()).strip()
    if branch == default:
        raise Refused(f"HEAD is on {default}, the default branch: a pull request is opened from another branch")
    head = leak._git(".", "rev-parse", "HEAD").strip()
    if leak._git(".", "ls-remote", "origin", on).split()[:1] != [head]:
        raise Refused(f"origin does not hold {branch} at {head[:7]}: push it first (jalon push origin {branch})")
    try:
        body = f"Closes #{number}\n\n" + Path(body_file).read_text(encoding="utf-8", newline="")
    except (OSError, UnicodeDecodeError) as error:
        raise Refused(f"cannot read the body file: {error}") from None
    if leak.is_public(repo):
        leak.check_text(title + "\n\n" + body)
    return _gh("pr", "create", "--repo", repo, "--base", default, "--head", branch, "--title", title,
               "--body-file", "-", input=body, env=_here(), once=True).strip()
