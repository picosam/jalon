"""park: file a scoped issue, record a closed decision.

`gh` does the filing; GitHub holds the closing. What is ours is the bar an issue passes
before it is filed, and the record a closed decision leaves in `decisions/`.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from . import leak
from .leak import Refused, _api

SECTIONS = ("Why", "Done when", "Out of scope", "Rulings it touches", "Waits on",
            "Evidence", "Assumptions", "Related items")
DEPTHS = ("none", "quick", "full")
HEADING = re.compile(r" {0,3}## (.*)")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})")
LIST_ITEM = re.compile(r" {0,3}([-*+]|\d{1,9}[.)])\s+\S")
RULING = re.compile(r'(?P<date>\d{4}-\d{2}-\d{2})\b.*?(?:\b(?P<hour>\d{1,2}):(?P<minute>\d{2})\b|time unknown).*?"[^"]+"')
# The new-code line: "none", or its parts in this order, with the author's
# own words between them (the scope skill gives a template, and issues word
# their parts freely).
NEW_CODE = re.compile(r"New code: (none\b.*|\S.*?\babout (\d{1,3}(,\d{3})+|\d+) lines\b.*?\blooked at\s+\S.*?"
                      r"\bdo less\b\W*\w.*)")


# gh's words for a connection lost before GitHub answered, as gh and Go word them: a reset, a timeout
# (Go's "i/o timeout" and "TLS handshake timeout", the system's "connection timed out" and "operation timed
# out") and a failed name lookup. "timed out" alone is not one: GitHub words an error of its own so, and
# `gh api graphql` prints it with no prefix.
DROPPED = re.compile(r"connection reset by peer|i/o timeout|TLS handshake timeout|(connection|operation) timed out|"
                     r"error connecting to ")
# GitHub's answer, which a new run would only repeat: an HTTP status or a GraphQL error.
ANSWERED = re.compile(r"\bHTTP \d{3}\b|\bGraphQL: ")
RUNS = 3


def _gh(*args: str, input: str | None = None, env: dict[str, str] | None = None, once: bool = False) -> str:
    """gh's output. A run that fails on a dropped connection, naming no answer from GitHub, is run again after
    a short wait, up to RUNS runs in all. `once` marks a write that is not safe to send again where the first
    run may have reached GitHub: it is run once, whatever its failure."""
    for attempt in range(1, RUNS + 1):
        try:
            run = subprocess.run(["gh", *args], input=input, capture_output=True, text=True, env=env)
        except FileNotFoundError:
            raise Refused("gh is not installed") from None
        if run.returncode == 0:
            return run.stdout
        words = run.stderr.strip() or run.stdout.strip()
        if once or attempt == RUNS or ANSWERED.search(words) or not DROPPED.search(words):
            break
        print(f"jalon: gh {' '.join(args[:2])}: run {attempt} of {RUNS} lost its connection, run {attempt + 1} in "
              f"{2 ** attempt} s: {' '.join(words.split())}", file=sys.stderr)
        time.sleep(2 ** attempt)
    raise Refused(f"gh {' '.join(args[:2])}: {words}")


def _sections(text: str) -> list[tuple[str, list[tuple[str, bool]]]]:
    """The `## ` sections of a markdown text, in order. Each line comes with
    whether it is code: a fenced line is content, but never a heading or a
    list item. A fence closes on a run of its own character at least as long
    as the one that opened it."""
    found: list[tuple[str, list[tuple[str, bool]]]] = []
    fence = ""
    for line in text.splitlines():
        if fence:
            run = FENCE.match(line)
            if run and line.strip() == run.group(1) and run.group(1).startswith(fence):
                fence = ""
            if found:
                found[-1][1].append((line, True))
            continue
        if run := FENCE.match(line):
            fence = run.group(1)
            if found:
                found[-1][1].append((line, True))
        elif heading := HEADING.match(line):
            found.append((heading.group(1).strip(), []))
        elif found:
            found[-1][1].append((line, False))
    return found


def _paragraph(lines: list[tuple[str, bool]]) -> str:
    """The first paragraph of a section, as one line, when it is prose: a
    section that opens with code has none."""
    out: list[str] = []
    for line, fenced in lines:
        if not out and not fenced and not line.strip():
            continue
        if fenced or not line.strip() or (not out and re.match(r"( {4}|\t)", line)):
            break
        out.append(line.strip())
    return " ".join(out)


def gaps(body: str) -> list[str]:
    """What keeps an issue body under the bar; empty when it passes."""
    found = _sections(body)
    names = [name for name, _ in found]
    out = []
    if names != list(SECTIONS):
        out.append("the sections must be, in order: " + ", ".join(SECTIONS) + "; found: " + (", ".join(names) or "none"))
    for name, lines in found:
        if not any(line.strip() for line, _ in lines):
            out.append(f'"{name}" is empty; write "none"')
    parts = dict(found)
    if "Done when" in parts and not any(LIST_ITEM.match(line) for line, fenced in parts["Done when"] if not fenced):
        out.append('"Done when" holds no list line')
    if "Evidence" in parts and not NEW_CODE.fullmatch(_paragraph(parts["Evidence"])):
        out.append('"Evidence" must open, outside code, with "New code: none." or "New code: <what>, about <n> '
                   'lines; looked at <x>: <why it does not serve>; do less: <the option>."')
    return out


def file(title: str, body_file: Path, depth: str, *, decision: bool = False, parked: bool = False,
         assignee: str | None = None, blocked_by: int | None = None, parent: int | None = None,
         repo: str | None = None) -> str:
    """File one issue that passes the bar; returns its URL. The body is read
    once: the text checked is the text gh receives, on its standard input.
    Without `repo`, the repository is this checkout's, host included, and every
    call but the one that finds it names it. Those calls go over REST, which a
    Claude Code cloud session allows. The issues `parent` and `blocked_by` name
    are read before anything is filed; the filing, then each relation, is sent
    once. GitHub can drop a label or an assignee without a word, so its answer
    is read for them. What is missing once the issue is filed refuses, with its
    URL."""
    body = Path(body_file).read_text(encoding="utf-8")
    missing = gaps(body)
    if not title.strip():
        missing.insert(0, "the title is empty")
    if missing:
        raise Refused("the issue is under the bar:\n- " + "\n- ".join(missing))
    repo = repo or _repository()
    host, path = _api(repo)
    if leak.is_public(repo):
        leak.check_text(title + "\n\n" + body)
    ids = {number: json.loads(_gh("api", f"{path}/issues/{number}", "--hostname", host))["id"]
           for number in (parent, blocked_by) if number is not None}
    labels = [name for name, wanted in (("decision", decision), ("parked", parked)) if wanted] + [depth]
    people = [assignee] if assignee else []
    fields = [word for name, values in (("labels", labels), ("assignees", people)) for value in values
              for word in ("-f", f"{name}[]={value}")]
    filed = json.loads(_gh("api", f"{path}/issues", "--hostname", host, "-f", f"title={title}", "-F", "body=@-",
                           *fields, input=body, once=True))
    lacks = []
    for number, at, field in ((parent, f"{parent}/sub_issues", f"sub_issue_id={filed['id']}"),
                              (blocked_by, f"{filed['number']}/dependencies/blocked_by",
                               f"issue_id={ids.get(blocked_by)}")):
        if number is None:
            continue
        try:
            _gh("api", f"{path}/issues/{at}", "--hostname", host, "-F", field, once=True)
        except Refused as refusal:
            lacks.append(str(refusal))
    for kind, wanted, held in (("label", labels, [label["name"] for label in filed["labels"]]),
                               ("assignee", people, [one["login"] for one in filed["assignees"]])):
        lacks += [f"the {kind} {each} is not on it" for each in wanted if each.lower() not in map(str.lower, held)]
    if lacks:
        raise Refused(f"the issue is filed at {filed['html_url']}, and is not to be filed again, but:\n- "
                      + "\n- ".join(lacks))
    return filed["html_url"]


def _items(lines: list[tuple[str, bool]]) -> list[str]:
    """The list items of a section, outside fences, each with the lines that
    continue it, as one line."""
    items: list[str] = []
    open_ = False
    for line, fenced in lines:
        if fenced or not line.strip():
            open_ = False
        elif LIST_ITEM.match(line):
            items.append(line.strip())
            open_ = True
        elif open_:
            items[-1] += " " + line.strip()
    return items


def _root() -> Path:
    """The decisions folder at the top of the checkout the command runs in:
    the repository gh reads the issue from."""
    top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if top.returncode != 0:
        raise Refused("park close runs inside the repository whose decision it records")
    return Path(top.stdout.strip()) / "decisions"


def _here() -> dict[str, str]:
    """gh's environment for a decision: GH_REPO, which would point gh at
    another repository than this checkout's, is left out."""
    return {name: value for name, value in os.environ.items() if name != "GH_REPO"}


def _repository() -> str:
    """This checkout's repository as gh resolves it here: its address, which
    keeps the host, and which gh takes wherever it takes a repository."""
    return _gh("repo", "view", "--json", "url", "--jq", ".url", env=_here()).strip()


def _view(number: int, repository: str) -> dict:
    return json.loads(_gh("issue", "view", str(number), "--repo", repository, "--json",
                          "number,title,state,stateReason,labels,url,closedAt", env=_here()))


def _ruled(item: str) -> bool:
    """A list line of "## Rulings": a real date, a real time or "time
    unknown", then the words in double quotes."""
    match = RULING.search(item)
    if not match:
        return False
    try:
        datetime.date.fromisoformat(match["date"])
        if match["hour"] is not None:
            datetime.time(int(match["hour"]), int(match["minute"]))
    except ValueError:
        return False
    return True


def _index(root: Path) -> list[dict]:
    index = root / "index.jsonl"
    text = index.read_text(encoding="utf-8") if index.exists() else ""
    return [json.loads(line) for line in text.split("\n") if line.strip()]  # a title may hold U+2028


def _write(path: Path, text: str) -> None:
    """Whole or not at all: a reader never sees half a file."""
    part = path.with_name(f".{path.name}.part")
    part.write_text(text, encoding="utf-8")
    os.replace(part, path)


@contextlib.contextmanager
def _locked(root: Path):
    """One writer of the decisions folder at a time."""
    folder = os.open(root, os.O_RDONLY)
    try:
        fcntl.flock(folder, fcntl.LOCK_EX)
        yield
    finally:
        os.close(folder)


def close(number: int, record_file: Path, name: str, *, replaces: int | None = None,
          repo: str | None = None) -> Path:
    """Record a decision GitHub shows closed as completed:
    `decisions/<number>-<name>.md` at the top of the checkout, and one line
    in `decisions/index.jsonl`, dated with GitHub's closing date. The issue
    is closed on GitHub first, on the user's word; this command refuses an
    open one and changes nothing on GitHub. The issue is read from this
    checkout's repository, and the folder must hold that repository's
    decisions only; `repo`, the one the issue was closed in, must be it: its
    address, or `owner/name` where it is on github.com. An index link that
    names a former name of the repository passes where GitHub resolves it to
    this repository (`gh api repos/<owner>/<name>`, once per name); a link
    that resolves elsewhere, or not at all, refuses.

    A decision it replaces loses its record, and git removes it: `git rm`
    on `decisions/<replaces>-*.md`, before anything is written, and git's own
    lines say what went. The path comes from the decision's number, never from
    the index: every file of that name is taken for the record. What git
    refuses is the only check: on its refusal jalon stops and writes nothing.
    A removal is left staged. A record or an index line already there for this
    decision refuses, named, and nothing changes: a run that stopped part-way
    is reconciled by a person, with git."""
    root = _root()
    repository = _repository()
    if repo is not None and repo not in (repository, repository.removeprefix("https://github.com/")):
        raise Refused(f"#{number} was closed in {repo}, but this checkout's repository is {repository}: "
                      "record it in that repository's checkout")
    issue = _view(number, repository)
    if issue["number"] != number or issue["url"] != f"{repository}/issues/{number}":
        raise Refused(f"#{number} came back as {issue['url']}, not an issue of {repository}")
    if "decision" not in [label["name"] for label in issue["labels"]]:
        raise Refused(f"#{number} does not carry the label decision")
    if issue["state"] != "CLOSED" or issue.get("stateReason") != "COMPLETED" or not issue["closedAt"]:
        raise Refused(f"#{number} is not closed as completed on GitHub: close it there first, on the user's word "
                      f"(gh issue close {number} --repo {repository} --reason completed), then record it")
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", name):
        raise Refused(f"the short name {name!r} must be lower-case words joined by hyphens")
    target = root / f"{number}-{name}.md"

    root.mkdir(parents=True, exist_ok=True)
    with _locked(root):
        lines = _index(root)
        resolved: dict[str, str] = {}
        for link in dict.fromkeys(line["link"] for line in lines if not line["link"].startswith(f"{repository}/issues/")):
            stranger = f"{root} records decisions of another repository than {repository}: {link}"
            if not (former := re.fullmatch(r"https://github\.com/([A-Za-z0-9-]+/[A-Za-z0-9._-]+)/issues/\d+", link)):
                raise Refused(stranger)
            if former[1] not in resolved:
                try:
                    resolved[former[1]] = _gh("api", f"repos/{former[1]}", "--jq", ".html_url", env=_here()).strip()
                except Refused as failed:
                    raise Refused(f"{stranger}, whose repository could not be resolved: {failed}") from None
            if resolved[former[1]] != repository:
                raise Refused(f"{stranger}, which GitHub resolves to {resolved[former[1]] or 'nothing'}")
        found = sorted(path.name for glob in (f"{number}-*.md", f".{number}-*.md.part") for path in root.glob(glob))
        found += ["its line in index.jsonl"] if any(line["number"] == number for line in lines) else []
        if found:
            raise Refused(f"#{number} already has {', '.join(found)} in {root}: nothing changes; if a run stopped "
                          "part-way, reconcile it with git")
        record = Path(record_file).read_text(encoding="utf-8").strip()
        parts = dict(_sections(record))
        rulings = _items(parts.get("Rulings", []))
        if not rulings or not all(_ruled(item) for item in rulings):
            raise Refused('the record needs "## Rulings" where every list line is a dated ruling: a real date, a '
                          'real time (or "time unknown") and the words in double quotes')
        if not any(line.strip() for line, _ in parts.get("Would overturn", [])):
            raise Refused('the record needs a filled "## Would overturn"')
        closed = issue["closedAt"][:10]
        head = f"# {issue['title']}\n\nDecision {number}, closed {closed}. Issue: {issue['url']}\n"
        if replaces is not None:
            head += f"Replaces decision {replaces}.\n"
        text = head + "\n" + record + "\n"
        older = None
        if replaces is not None:
            older = next((line for line in lines if line["number"] == replaces), None)
            if older is None:
                raise Refused(f"#{replaces} is not in {root / 'index.jsonl'}, so nothing can replace it")
            if older["replaced_by"] is not None:
                raise Refused(f"#{replaces} was already replaced by #{older['replaced_by']}")
            gone = subprocess.run(["git", "-C", str(root.parent), "rm", "--", f":(glob)decisions/{replaces}-*.md"],
                                  stdout=2, stderr=subprocess.PIPE, text=True)  # its own lines are shown
            if gone.returncode != 0:
                raise Refused(f"git did not remove the record of #{replaces}: {gone.stderr.strip()}")
        _write(target, text)
        if older:
            older["replaced_by"] = number
        lines.append({"number": number, "title": issue["title"], "closed": closed, "link": issue["url"],
                      "file": target.name, "replaced_by": None})
        _write(root / "index.jsonl", "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines))
    return target
