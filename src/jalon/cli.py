"""jalon's command line."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import commit, finish, land, leak, onboard, opening, park, review, start, status


def _parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="jalon", description=__import__("jalon").__doc__)
    commands = top.add_subparsers(dest="command", required=True)

    parked = commands.add_parser("park", help="file a scoped issue, record a closed decision")
    verbs = parked.add_subparsers(dest="verb", required=True)
    file = verbs.add_parser("file", help="file one issue that passes the nine-section bar")
    file.add_argument("--title", required=True)
    file.add_argument("--body-file", required=True, type=Path)
    file.add_argument("--depth", required=True, choices=park.DEPTHS, help="the review depth, set as a label")
    file.add_argument("--decision", action="store_true", help="label it decision")
    file.add_argument("--parked", action="store_true", help="label it parked")
    file.add_argument("--assignee")
    file.add_argument("--blocked-by", type=int, help="the number of an issue that blocks it")
    file.add_argument("--parent", type=int, help="the number of the issue it is a sub-issue of")
    file.add_argument("--repo")
    close = verbs.add_parser("close", help="record a decision GitHub shows closed as completed, in decisions/")
    close.add_argument("number", type=int)
    close.add_argument("--record-file", required=True, type=Path)
    close.add_argument("--name", required=True, help="the record's short name: decisions/<number>-<name>.md")
    close.add_argument("--replaces", type=int, help="an earlier decision this one replaces")
    close.add_argument("--repo", help="the repository it was closed in: its address, or owner/name on github.com")

    leaked = commands.add_parser("leak", help="check that nothing private goes to a public repository")
    kinds = leaked.add_subparsers(dest="verb", required=True)
    kinds.add_parser("text", help="a text on standard input")
    kinds.add_parser("dir", help="a whole folder").add_argument("path", type=Path)
    kinds.add_parser("commits", help="the commits `git log <revs>` selects").add_argument("revs", nargs=argparse.REMAINDER)
    hook = kinds.add_parser("pre-push", help="git's pre-push hook: its two arguments, its standard input")
    hook.add_argument("remote")
    hook.add_argument("url")

    commands.add_parser("push", help="git push with the leak check forced on").add_argument("args", nargs=argparse.REMAINDER)

    checked = commands.add_parser("commit", help="the commit rules jalon.toml declares, run from git's hooks")
    hooks = checked.add_subparsers(dest="verb", required=True)
    hooks.add_parser("message", help="git's commit-msg hook: the subject against the declared vocabulary"
                     ).add_argument("file", type=Path, help="the commit message file git hands the hook")
    hooks.add_parser("branch", help="git's pre-commit hook: on the default branch, only the declared data folders")

    started = commands.add_parser("start", help="check out an issue's linked branch here, making it if it has none")
    started.add_argument("number", type=int, help="the issue")

    opened = commands.add_parser("open", help="open an issue's pull request from the branch HEAD is on")
    opened.add_argument("number", type=int, help="the issue it closes")
    opened.add_argument("--title", required=True)
    opened.add_argument("--body-file", required=True, type=Path, help="the body, under the line that closes the issue")

    finished = commands.add_parser("finish", help="delete a merged pull request's branch here, onto its base branch")
    finished.add_argument("number", type=int, help="the pull request")

    landed = commands.add_parser("land", help="push a pull request's head to its base branch once its newest "
                                 "jalon/tests, jalon/title and jalon/review are each success, then finish it here")
    landed.add_argument("number", type=int, help="the pull request")
    landed.add_argument("--head", help="the full id of the commit approved: any other head refuses")
    landed.add_argument("--no-statuses", action="store_true", help="land without reading the three statuses")

    posted = commands.add_parser("status", help="post jalon/tests, jalon/title or jalon/review on a pull request's head")
    posts = posted.add_subparsers(dest="verb", required=True)
    posts.add_parser("tests", help="run the tests the default branch declares, here, and post jalon/tests"
                     ).add_argument("number", type=int, help="the pull request")
    posts.add_parser("title", help="check the title against the private list and post jalon/title"
                     ).add_argument("number", type=int, help="the pull request")
    word = posts.add_parser("review", help="post jalon/review on the maintainer's word, quoted in a comment")
    word.add_argument("number", type=int, help="the pull request")
    word.add_argument("--word", required=True, help="the maintainer's words, as given")
    word.add_argument("--head", help="the full id of the commit the words are for: any other head refuses")

    reviewed = commands.add_parser("review", help="run one review of a pull request here, or answer its last with a "
                                   "reply, and post the record")
    reviewed.add_argument("number", type=int, help="the pull request")
    reviewed.add_argument("--model", help="the reviewer's model, as codex exec -m takes it: required without --reply")
    reviewed.add_argument("--effort", help="the reviewer's reasoning effort: required without --reply")
    reviewed.add_argument("--reply", type=Path, help="a file of the author's replies, each opening on a line "
                          "`## <passage>` quoted from the finding it answers: the last review kept here, at the same "
                          "head, answers them in its own thread, with its own model and effort, so --model and "
                          "--effort are refused with it; a finding takes one reply")

    measured = commands.add_parser("onboard", help="measure this checkout's repository read-only, print what it lacks")
    measured.add_argument("--since", help="where the counted period starts: a time with its UTC offset (90 days ago)")
    measured.add_argument("--draft", type=Path, help="a file holding a [commits] table to judge the period's subjects by")
    return top


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["push"]:  # everything after it is git's, options first included
        try:
            return leak.push(argv[1:])
        except leak.Refused as refusal:
            print(f"jalon: refused: {refusal}", file=sys.stderr)
            return 1
    parser = _parser()
    args = parser.parse_args(argv)
    pair = (args.model, args.effort) if args.command == "review" else ()
    if pair and (any(pair) if args.reply else not all(pair)):
        parser.error("review takes --model and --effort, or --reply without them: a reply runs on its review's")
    try:
        match args.command, getattr(args, "verb", None):
            case "park", "file":
                print(park.file(args.title, args.body_file, args.depth, decision=args.decision, parked=args.parked,
                                assignee=args.assignee, blocked_by=args.blocked_by, parent=args.parent,
                                repo=args.repo))
            case "park", "close":
                print(os.path.relpath(park.close(args.number, args.record_file, args.name, replaces=args.replaces,
                                                 repo=args.repo)))
            case "leak", "text":
                leak.check_text(sys.stdin.read())
            case "leak", "dir":
                leak.check_dir(args.path)
            case "leak", "commits":
                leak.check_commits(".", args.revs)
            case "leak", "pre-push":
                lines = sys.stdin.read()
                leak.pre_push(args.remote, args.url, lines.split("\n"))
                return leak.next_hook(args.remote, args.url, lines)
            case "commit", "message":
                commit.message(args.file)
            case "commit", "branch":
                commit.branch()
            case "start", _:
                print(start.start(args.number))
            case "open", _:
                print(opening.open(args.number, args.title, args.body_file))
            case "finish", _:
                print(finish.finish(args.number))
            case "land", _:
                return land.land(args.number, args.head, not args.no_statuses)
            case "status", "tests":
                return status.tests(args.number)
            case "status", "title":
                return status.title(args.number)
            case "status", "review":
                return status.review(args.number, args.word, args.head)
            case "onboard", _:
                onboard.onboard(args.since, args.draft)
            case "review", _ if args.reply:
                return review.reply(args.number, args.reply)
            case "review", _:
                return review.review(args.number, args.model, args.effort)
    except leak.Refused as refusal:
        print(f"jalon: refused: {refusal}", file=sys.stderr)
        return 1
    return 0
