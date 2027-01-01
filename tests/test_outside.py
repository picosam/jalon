"""From outside: the real command, run in a scratch repository with a
stand-in gh. One test for each command's main path, and one for each refusal
that guards the boundary no private thing may cross.

Nothing here imports the tool. gitleaks and git are the real ones.
"""

import base64
import datetime
import io
import json
import os
import re
import select
import shutil
import subprocess
import sys
import time
import tomllib
import zipfile

import pytest

from conftest import LIST, SRC, run

pytestmark = pytest.mark.skipif(shutil.which("gitleaks") is None, reason="these tests run the real gitleaks")

NAME = "Zorblatt"  # the one name on the test list


def answer(standin, key, out="", code=0):
    (standin / f"{key}.out").write_text(out)
    (standin / f"{key}.exit").write_text(str(code))


def calls(standin, key):
    return [line for line in (standin / "calls").read_text().splitlines() if line.startswith(key)]


@pytest.fixture
def repo(alone, outside, tmp_path, monkeypatch):
    """A clone with one pushed commit and a bare remote GitHub calls public,
    named as an address on GitHub, which alone is asked of it: a stand-in for
    ssh runs git on the bare remote's folder, whatever address it is given."""
    remote = tmp_path / "remote.git"
    (tmp_path / "ssh").write_text(f'#!/bin/sh\nfor last; do :; done\nexec ${{last%% *}} "{remote}"\n')
    (tmp_path / "ssh").chmod(0o755)
    monkeypatch.setenv("GIT_SSH", str(tmp_path / "ssh"))
    monkeypatch.setenv("GIT_SSH_VARIANT", "simple")
    run("git", "init", "-q", "--bare", "-b", "main", remote)
    run("git", "init", "-q", "-b", "main", alone)
    run("git", "remote", "add", "origin", "git@github.com:owner/name.git", cwd=alone)
    commit(alone, "first.txt", "a clean line\n", "the first commit")
    assert run("git", "push", "-q", "origin", "main", cwd=alone).returncode == 0
    run("git", "fetch", "-q", "origin", cwd=alone)
    answer(outside, "repo-visibility", "public\n")
    return alone


def commit(repo, name, text, message, env=None):
    (repo / name).write_text(text)
    run("git", "add", name, cwd=repo)
    assert run("git", "commit", "-q", "-m", message, cwd=repo, env=env).returncode == 0
    return run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()


def remote_tip(repo, ref="refs/heads/main"):
    return run("git", "ls-remote", "origin", ref, cwd=repo).stdout.split()[:1]


# park: the three main paths.

FILING = "api repos/owner/name/issues"


def filed(url, *labels, login=""):
    """What GitHub answers a filing with, cut to what is read: shapes as its REST documentation gives them."""
    return {"id": 800, "number": 8, "html_url": url, "labels": [{"name": name} for name in labels],
            "assignees": [{"login": login}] if login else []}


def test_park_file_files_one_issue(outside, body):
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "repo-visibility", "private\n")
    answered(outside, "/issues", filed("https://example.org/8", "decision", "quick"))
    done = run("jalon", "park", "file", "--title", "A title", "--body-file", body, "--depth", "quick", "--decision")
    assert (done.returncode, done.stdout) == (0, "https://example.org/8\n")
    assert calls(outside, FILING) == [f"{FILING} --hostname github.com -f title=A title -F body=@- "
                                      "-f labels[]=decision -f labels[]=quick"]
    assert (outside / "stdin").read_text() == body.read_text()
    # The checkout's repository, the visibility read and the filing, and no lookup of open issues.
    assert [line.split(" --")[0] for line in calls(outside, "")] == [
        "repo view", "api repos/owner/name", FILING]


@pytest.mark.parametrize("dropped", ["the label decision", "the assignee someone"])
def test_park_file_names_a_label_or_an_assignee_github_left_out(outside, body, dropped):
    # GitHub drops them without a word for an account that cannot push.
    answer(outside, "repo-visibility", "private\n")
    held = [name for name in ("decision", "quick") if name not in dropped]
    answered(outside, "/issues", filed("https://example.org/8", *held, login="" if "someone" in dropped else "Someone"))
    done = run("jalon", "park", "file", "--repo", "owner/name", "--title", "A title", "--body-file", body, "--depth",
               "quick", "--decision", "--assignee", "someone")
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == ("jalon: refused: the issue is filed at https://example.org/8, and is not to be filed again, "
                           f"but:\n- {dropped} is not on it\n")
    assert len(calls(outside, FILING)) == 1


def test_park_file_files_into_the_checkouts_repository_on_its_own_host(outside, body):
    # The checkout's remote is on another host than github.com, and GH_REPO
    # names another repository: the checkout's is read with GH_REPO left out,
    # and the visibility read and the filing both name it, host included.
    answer(outside, "repo-url", "https://git.example.org/owner/name\n")
    answer(outside, "repo-visibility", "private\n")
    answered(outside, "/issues", filed("https://git.example.org/owner/name/issues/8", "quick"))
    done = run("jalon", "park", "file", "--title", "A title", "--body-file", body, "--depth", "quick",
               env={"GH_REPO": "owner/other"})
    assert (done.returncode, done.stdout) == (0, "https://git.example.org/owner/name/issues/8\n"), done.stderr
    assert [line.removesuffix(" GH_REPO=owner/other") for line in calls(outside, "")] == [
        "repo view --json url --jq .url",
        "api repos/owner/name --hostname git.example.org --jq .visibility",
        f"{FILING} --hostname git.example.org -f title=A title -F body=@- -f labels[]=quick"]
    assert "GH_REPO" not in calls(outside, "")[0]


def test_park_takes_no_deposit(outside, body, alone):
    # A deposit is filed as any issue is, then deleted with rm: park has no
    # option and no command for it.
    (alone / "deposit.md").write_text("a proposal")
    done = run("jalon", "park", "file", "--title", "A title", "--body-file", body, "--depth", "quick",
               "--deposit", "deposit.md")
    assert done.returncode == 2 and (alone / "deposit.md").exists() and calls(outside, "") == []
    done = run("jalon", "park", "reject", "deposit.md", "--reason", "covered by #3")
    assert done.returncode == 2 and (alone / "deposit.md").exists()
    listed = run("jalon", "park", "--help").stdout
    assert "file" in listed and "close" in listed and "reject" not in listed


def decision(outside, alone, state="CLOSED"):
    """Issue 7, a decision GitHub shows closed as completed (or open), in a
    checkout of a private repository."""
    run("git", "init", "-q", "-b", "main", alone)
    answer(outside, "repo-visibility", "private\n")
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    closed = {"stateReason": "COMPLETED", "closedAt": "2026-01-03T09:00:00Z"} if state == "CLOSED" else \
        {"stateReason": None, "closedAt": None}
    answer(outside, "issue-view", json.dumps({"number": 7, "title": "Which option?", "state": state,
                                              "labels": [{"name": "decision"}], "url": "https://github.com/owner/name/issues/7",
                                              **closed}))
    (alone / "record.md").write_text('## Rulings\n\n- 2026-01-02 10:15 UTC: "Yes."\n\n## Would overturn\n\nA measured cost.\n')


def test_park_close_records_the_decision_github_closed(outside, alone):
    decision(outside, alone)
    done = run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option")
    assert (done.returncode, done.stdout) == (0, "decisions/7-which-option.md\n"), done.stderr
    assert '"Yes."' in (alone / "decisions/7-which-option.md").read_text()
    assert json.loads((alone / "decisions/index.jsonl").read_text())["closed"] == "2026-01-03"
    assert [line.split()[:2] for line in calls(outside, "")] == [["repo", "view"], ["issue", "view"]]


def test_park_close_refuses_an_open_decision(outside, alone):
    # The issue is closed on GitHub first: nothing of ours changes GitHub.
    decision(outside, alone, state="OPEN")
    done = run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option")
    assert done.returncode == 1 and "close it there first" in done.stderr
    assert [line.split()[:2] for line in calls(outside, "")] == [["repo", "view"], ["issue", "view"]]
    assert not (alone / "decisions").exists()


def test_park_close_from_a_subfolder_records_at_the_top(outside, alone):
    # The record belongs to the repository gh reads the issue from.
    decision(outside, alone)
    (alone / "sub").mkdir()
    done = run("jalon", "park", "close", "7", "--record-file", "../record.md", "--name", "which-option",
               cwd=alone / "sub")
    assert (done.returncode, done.stdout) == (0, "../decisions/7-which-option.md\n"), done.stderr
    assert (alone / "decisions/7-which-option.md").exists() and not (alone / "sub/decisions").exists()


def test_park_close_names_no_other_repository(outside, alone):
    # --repo names the checkout's own or refuses, and GH_REPO is left out.
    decision(outside, alone)
    done = run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option",
               "--repo", "owner/other")
    assert done.returncode == 1 and "this checkout's repository is https://github.com/owner/name" in done.stderr
    assert calls(outside, "issue view") == [] and not (alone / "decisions").exists()
    done = run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option",
               env={"GH_REPO": "owner/other"})
    assert done.returncode == 0, done.stderr
    assert calls(outside, "") and not [line for line in calls(outside, "") if "GH_REPO=" in line]
    assert calls(outside, "issue view")[0].startswith("issue view 7 --repo https://github.com/owner/name ")


@pytest.mark.parametrize("address, named, recorded", [("https://github.com/owner/name", "owner/name", True),
                                                      ("https://github.com/owner/name", "owner/other", False),
                                                      ("https://ghe.example.org/owner/name", "owner/name", False)])
def test_park_close_takes_owner_and_name_for_a_repository_on_github_com_alone(outside, alone, address, named, recorded):
    decision(outside, alone)
    answer(outside, "repo-url", address + "\n")
    done = run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option", "--repo", named)
    assert (done.returncode == 0) is recorded, done.stderr
    assert (alone / "decisions/7-which-option.md").exists() is recorded
    if not recorded:
        assert f"closed in {named}, but this checkout's repository is {address}" in done.stderr
        assert calls(outside, "issue view") == []


OLDER = [{"number": number, "title": f"Question {number}?", "closed": "2026-01-01",
          "link": f"https://github.com/owner/old/issues/{number}", "file": f"{number}-older.md", "replaced_by": None}
         for number in (1, 2)]


@pytest.mark.parametrize("resolved, code", [("https://github.com/owner/new", 0), ("https://github.com/owner/other", 0),
                                            ('{"message":"Not Found"}', 1)], ids=["renamed", "elsewhere", "unresolved"])
def test_park_close_takes_an_index_link_naming_a_former_name_of_the_repository(outside, alone, resolved, code):
    # #67: the repository was renamed from owner/old to owner/new, and its older index lines kept the former name.
    # GitHub resolves that name, once for both lines: where to this repository, the record is written; where to
    # another, or nowhere, the close refuses, names the link and writes nothing.
    decision(outside, alone)
    answer(outside, "repo-url", "https://github.com/owner/new\n")
    view = json.loads((outside / "issue-view.out").read_text())
    answer(outside, "issue-view", json.dumps({**view, "url": "https://github.com/owner/new/issues/7"}))
    (alone / "decisions").mkdir()
    index = alone / "decisions/index.jsonl"
    index.write_text("".join(json.dumps(line) + "\n" for line in OLDER))
    (outside / "api-repos/owner").mkdir(parents=True)
    answer(outside, "api-repos/owner/old", resolved + "\n", code)
    before = index.read_text()
    done = run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option")
    if resolved == "https://github.com/owner/new":
        assert (done.returncode, done.stdout) == (0, "decisions/7-which-option.md\n"), done.stderr
        assert [json.loads(line) for line in index.read_text().splitlines()] == OLDER + [
            {"number": 7, "title": "Which option?", "closed": "2026-01-03", "link": "https://github.com/owner/new/issues/7",
             "file": "7-which-option.md", "replaced_by": None}]
        assert index.read_text().startswith(before)
    else:
        assert done.returncode == 1 and "records decisions of another repository" in done.stderr
        assert "https://github.com/owner/old/issues/1" in done.stderr
        assert ("could not be resolved" in done.stderr) is (code == 1)
        assert ("resolves to https://github.com/owner/other" in done.stderr) is (code == 0)
        assert index.read_text() == before and not (alone / "decisions/7-which-option.md").exists()
    assert calls(outside, "api") == ["api repos/owner/old --jq .html_url"]


def files_under(folder):
    """Every file of the checkout, and git's index among them."""
    return {path: path.read_bytes() for path in folder.rglob("*")
            if path.is_file() and (".git" not in path.parts or path.name == "index")}


@pytest.mark.parametrize("case", ["committed", "modified", "staged", "untracked", "row names ../keep.md",
                                  "row names 8-other.md"])
def test_park_close_leaves_the_replaced_records_deletion_to_git(outside, alone, case):
    # git removes the record of decision 7, found by its number, or refuses
    # and nothing changes. What the index row names is never a path to delete.
    decision(outside, alone)
    assert run("jalon", "park", "close", "7", "--record-file", "record.md", "--name", "which-option").returncode == 0
    (alone / "keep.md").write_text("kept\n")
    (alone / "decisions/8-other.md").write_text("kept\n")
    old, index = alone / "decisions/7-which-option.md", alone / "decisions/index.jsonl"
    if case.startswith("row names"):
        index.write_text(index.read_text().replace('"7-which-option.md"', json.dumps(case.split()[-1])))
    run("git", "add", "keep.md", "decisions/8-other.md", "decisions/index.jsonl", cwd=alone)
    if case != "untracked":
        run("git", "add", "decisions/7-which-option.md", cwd=alone)
    assert run("git", "commit", "-q", "-m", "records", cwd=alone).returncode == 0
    if case in ("modified", "staged"):
        old.write_text(old.read_text() + "An amendment.\n")
    if case == "staged":
        run("git", "add", "decisions/7-which-option.md", cwd=alone)
    answer(outside, "issue-view", json.dumps({"number": 9, "title": "Which option, again?", "state": "CLOSED",
                                              "stateReason": "COMPLETED", "closedAt": "2026-01-04T09:00:00Z",
                                              "labels": [{"name": "decision"}],
                                              "url": "https://github.com/owner/name/issues/9"}))
    before = files_under(alone)
    done = run("jalon", "park", "close", "9", "--record-file", "record.md", "--name", "which-option-again",
               "--replaces", "7")
    assert calls(outside, "api") == []  # every link of the index names the checkout's repository: nothing to resolve
    if case in ("modified", "staged", "untracked"):
        assert done.returncode == 1 and "git did not remove the record of #7" in done.stderr
        assert files_under(alone) == before
    else:
        assert done.returncode == 0, done.stderr
        assert not old.exists() and (alone / "decisions/9-which-option-again.md").exists()
        assert "rm 'decisions/7-which-option.md'" in done.stderr  # git's own line says what went
        assert run("git", "status", "--short", "decisions/7-which-option.md", cwd=alone).stdout[:2] == "D "
        for kept in ("keep.md", "decisions/8-other.md"):
            assert (alone / kept).read_bytes() == b"kept\n"


# The push path: its main path, then the boundary.

def test_a_clean_push_to_a_public_repository_goes_through(repo, private_list):
    tip = commit(repo, "second.txt", "another clean line\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo) == [tip]


def test_a_listed_name_in_a_file_stops_the_push(repo, private_list):
    before = remote_tip(repo)
    commit(repo, "second.txt", f"written by {NAME}\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode != 0 and "private-name" in done.stderr
    assert remote_tip(repo) == before


def test_a_secret_in_a_file_stops_the_push(repo, private_list):
    before = remote_tip(repo)
    token = "gh" + "p_" + "x7Kq2Lm9Zt4Rv8Wb3Ny6Hc1Jd5Fg0Sa2Pe7U"  # a made-up token of GitHub's shape
    commit(repo, "second.txt", f"token = {token}\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode != 0
    assert remote_tip(repo) == before


def test_a_listed_name_in_a_commit_message_stops_the_push(repo, private_list):
    before = remote_tip(repo)
    commit(repo, "second.txt", "a clean line\n", f"as {NAME} asked")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode != 0 and "private-name" in done.stderr
    assert remote_tip(repo) == before


@pytest.mark.parametrize("who", ["AUTHOR", "COMMITTER"])
def test_a_listed_name_as_author_or_committer_stops_the_push(repo, private_list, who):
    before = remote_tip(repo)
    commit(repo, "second.txt", "a clean line\n", "the second commit", env={f"GIT_{who}_NAME": f"{NAME} Q"})
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode != 0 and "private-name" in done.stderr
    assert remote_tip(repo) == before


def test_without_a_list_nothing_is_pushed_to_a_public_repository(repo):
    before = remote_tip(repo)
    commit(repo, "second.txt", "a clean line\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode != 0 and "no private list at" in done.stderr and "private.toml" in done.stderr
    assert remote_tip(repo) == before


def test_a_destination_that_cannot_be_read_counts_as_public(repo, outside):
    answer(outside, "repo-visibility", "", code=1)
    before = remote_tip(repo)
    commit(repo, "second.txt", "a clean line\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode != 0 and "no private list at" in done.stderr
    assert remote_tip(repo) == before


def test_a_private_destination_is_not_scanned(repo, outside):
    # No list on this machine, and a listed name in the commit: a scan would
    # refuse twice over. The push goes through because none runs.
    answer(outside, "repo-visibility", "private\n")
    tip = commit(repo, "second.txt", f"written by {NAME}\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo) == [tip]


def test_the_hook_passes_a_private_destination_where_graphql_is_refused(outside):
    # A Claude Code cloud session: no list on the machine, and `gh repo view` refused as it was there on 2026-12-31.
    answer(outside, "repo-view", "HTTP 403: GitHub GraphQL is not available from Claude Code sessions", code=1)
    answer(outside, "repo-visibility", "private\n")
    done = run("jalon", "leak", "pre-push", "origin", "https://github.com/owner/name",
               input=f"refs/heads/x {'a' * 40} refs/heads/x {'0' * 40}\n")
    assert (done.returncode, done.stderr) == (0, "")


@pytest.mark.parametrize("listed", [False, True])
def test_a_destination_not_written_as_an_address_is_scanned_without_asking(repo, outside, private_list, listed):
    # GitHub would be asked about a repository team/records, and call it private; git reads a folder of the clone.
    answer(outside, "repo-visibility", "private\n")
    run("git", "init", "-q", "--bare", "-b", "main", repo / "team/records")
    run("git", "remote", "set-url", "origin", "team/records", cwd=repo)
    assert run("git", "push", "-q", "origin", "main", cwd=repo).returncode == 0
    before = remote_tip(repo)
    tip = commit(repo, "second.txt", f"written by {NAME if listed else 'someone'}\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    if listed:
        assert done.returncode == 1 and "private-name" in done.stderr
        assert remote_tip(repo) == before
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo) == [tip]
    assert calls(outside, "") == []


@pytest.mark.parametrize("other", ["other.git", "team/records "])
@pytest.mark.parametrize("listed", [False, True])
def test_an_address_git_would_read_as_another_holds_nothing(repo, private_list, listed, other):
    # The destination is the folder team/records. A remote of that very name leads elsewhere, to a
    # repository that holds the commit being pushed: asked by its address, git would list that one.
    # Elsewhere may differ from the address by one trailing space.
    for bare in ("team/records", other):
        run("git", "init", "-q", "--bare", "-b", "main", repo / bare)
    run("git", "remote", "set-url", "origin", "team/records", cwd=repo)
    assert run("git", "push", "-q", "origin", "main", cwd=repo).returncode == 0
    before = remote_tip(repo)
    tip = commit(repo, "second.txt", f"written by {NAME if listed else 'someone'}\n", "the second commit")
    run("git", "remote", "add", "team/records", other, cwd=repo)
    assert run("git", "push", "-q", "team/records", "main", cwd=repo).returncode == 0
    done = run("jalon", "push", "origin", "main", cwd=repo)
    if listed:
        assert done.returncode == 1 and "private-name" in done.stderr
        assert remote_tip(repo) == before
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo) == [tip]


def test_only_the_commits_being_pushed_are_scanned(repo, outside, private_list):
    # A listed name already on the remote, pushed while it was private.
    answer(outside, "repo-visibility", "private\n")
    commit(repo, "old.txt", f"written by {NAME}\n", "an old commit")
    assert run("jalon", "push", "origin", "main", cwd=repo).returncode == 0
    answer(outside, "repo-visibility", "public\n")
    # An update, a new branch and a tag that add only clean commits pass.
    tip = commit(repo, "new.txt", "a clean line\n", "a new commit")
    assert run("jalon", "push", "origin", "main", cwd=repo).returncode == 0
    assert remote_tip(repo) == [tip]
    assert run("jalon", "push", "origin", "main:refs/heads/other", cwd=repo).returncode == 0
    run("git", "tag", "v1", cwd=repo)
    assert run("jalon", "push", "origin", "v1", cwd=repo).returncode == 0


@pytest.mark.parametrize("listed", [False, True])
def test_the_hook_runs_the_jalon_that_wrote_it(repo, private_list, listed):
    # git runs the hook at the top of the repository being pushed. A jalon.py
    # there would stand in for the check in a Python that looks for modules in
    # the folder it runs in, or in the folders PYTHONPATH names.
    commit(repo, "jalon.py", 'open("../stood-in", "w").close()\n', "a module of the same name")
    tip = commit(repo, "second.txt", f"written by {NAME if listed else 'someone'}\n", "the second commit")
    before = remote_tip(repo)
    done = run("jalon", "push", "origin", "main", cwd=repo, env={"PYTHONPATH": "."})
    if listed:
        assert done.returncode == 1 and "private-name" in done.stderr
        assert remote_tip(repo) == before
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo) == [tip]
    assert not (repo.parent / "stood-in").exists()


def test_a_clean_forced_update_with_its_option_first_goes_through(repo, private_list):
    # Git's options come before the remote as often as after it.
    run("git", "commit", "-q", "--amend", "-m", "the first commit, reworded", cwd=repo)
    tip = run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
    done = run("jalon", "push", "--force", "origin", "main", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo) == [tip]


@pytest.mark.parametrize("command", [["--no-verify", "origin", "main"], ["origin", "main", "--no-verify"],
                                     ["--no-verif", "origin", "main"], ["--no-veri", "origin", "main"]])
def test_an_option_that_skips_hooks_is_refused(repo, private_list, command):
    # Git's own opt-out of hooks, in any spelling and place git accepts.
    before = remote_tip(repo)
    commit(repo, "second.txt", f"written by {NAME}\n", "the second commit")
    done = run("jalon", "push", *command, cwd=repo)
    assert done.returncode == 1 and "would skip the check" in done.stderr
    assert remote_tip(repo) == before


def own_hook(repo, code):
    """The repository's own pre-push hook: it keeps its arguments and input
    beside the clone and exits with `code`."""
    hook = repo / ".git/hooks/pre-push"
    hook.write_text(f'#!/bin/sh\necho "$@" > ../hook-args\ncat > ../hook-input\nexit {code}\n')
    hook.chmod(0o755)
    return repo.parent


def test_the_repositorys_own_hook_runs_after_the_check_with_the_same_input(repo, private_list):
    # A clone's own pre-push work, such as Git LFS's, is not dropped.
    beside = own_hook(repo, 0)
    [old] = remote_tip(repo)
    url = run("git", "remote", "get-url", "origin", cwd=repo).stdout.strip()
    tip = commit(repo, "second.txt", "a clean line\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo) == [tip]
    assert (beside / "hook-args").read_text() == f"origin {url}\n"
    assert (beside / "hook-input").read_text() == f"refs/heads/main {tip} refs/heads/main {old}\n"


def test_the_repositorys_own_hook_can_still_stop_a_clean_push(repo, private_list):
    own_hook(repo, 1)
    before = remote_tip(repo)
    commit(repo, "second.txt", "a clean line\n", "the second commit")
    assert run("jalon", "push", "origin", "main", cwd=repo).returncode != 0
    assert remote_tip(repo) == before


def test_a_forced_update_and_a_tag_scan_their_new_commits(repo, private_list):
    before = remote_tip(repo)
    run("git", "commit", "-q", "--amend", "-m", f"rewritten for {NAME}", cwd=repo)
    done = run("jalon", "push", "--force", "origin", "main", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr and remote_tip(repo) == before
    run("git", "tag", "v1", cwd=repo)
    done = run("jalon", "push", "origin", "v1", cwd=repo)
    assert done.returncode != 0 and remote_tip(repo, "refs/tags/v1") == []


def test_a_deletion_passes(repo, private_list):
    assert run("jalon", "push", "origin", "main:refs/heads/other", cwd=repo).returncode == 0
    done = run("jalon", "push", "origin", ":refs/heads/other", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo, "refs/heads/other") == []


def test_a_remote_pointed_elsewhere_scans_what_the_new_destination_lacks(repo, outside, private_list, tmp_path):
    # Origin's remote-tracking ref still names a commit of its old,
    # private destination; the new one never received it.
    answer(outside, "repo-visibility", "private\n")
    commit(repo, "old.txt", f"written by {NAME}\n", "an old commit")
    assert run("jalon", "push", "origin", "main", cwd=repo).returncode == 0
    fresh = tmp_path / "fresh.git"
    run("git", "init", "-q", "--bare", "-b", "main", fresh)
    run("git", "remote", "set-url", "origin", fresh, cwd=repo)
    answer(outside, "repo-visibility", "public\n")
    commit(repo, "new.txt", "a clean line\n", "a new commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert remote_tip(repo) == []


@pytest.mark.parametrize("name, refused", [("for\u00a0someone", False), (f"for\u00a0{NAME}", True),
                                           ("for\u2028someone", False), (f"for\u2028{NAME}", True)])
def test_a_branch_name_with_another_space_or_line_break_is_read_whole(repo, private_list, name, refused):
    # git allows a no-break space and U+2028 in a branch name; the hook's input is split at spaces and line
    # feeds only.
    tip = commit(repo, "second.txt", "a clean line\n", "the second commit")
    run("git", "branch", name, cwd=repo)
    done = run("jalon", "push", "origin", name, cwd=repo)
    if refused:
        assert done.returncode == 1 and "private-name" in done.stderr
        assert remote_tip(repo, f"refs/heads/{name}") == []
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo, f"refs/heads/{name}") == [tip]


def test_a_source_written_with_spaces_is_read_from_the_right(repo, private_list):
    # git hands the hook the source as it was written, and a revision may hold spaces.
    tip = commit(repo, "second.txt", "a clean line\n", "the second commit")
    done = run("jalon", "push", "origin", "HEAD^{/the second commit}:refs/heads/other", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo, "refs/heads/other") == [tip]


def test_a_ref_at_the_destination_passes_no_commit_off_as_held(repo, private_list, tmp_path):
    # What the destination lists is read at line feeds only: a ref there whose name holds U+2028 and then
    # a commit's id is one line, not a second one that names that commit as held.
    tip = commit(repo, "second.txt", f"written by {NAME}\n", "the second commit")
    before = remote_tip(repo)
    assert run("git", "--git-dir", tmp_path / "remote.git", "branch", f"a {tip}", "main").returncode == 0
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert remote_tip(repo) == before


def test_a_name_on_a_ref_stops_its_push_even_on_a_commit_already_there(repo, private_list):
    # A new branch's name is published, whatever it points at.
    done = run("jalon", "push", "origin", f"main:refs/heads/for-{NAME}", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert remote_tip(repo, f"refs/heads/for-{NAME}") == []


@pytest.mark.parametrize("how", ["message", "tagger"])
def test_an_annotated_tag_is_read_whole(repo, private_list, how):
    # On a commit the destination already holds, the tag object alone is new.
    message, env = ("release", {"GIT_COMMITTER_NAME": f"{NAME} Q"}) if how == "tagger" else (f"for {NAME}", None)
    run("git", "tag", "-a", "v1", "-m", message, cwd=repo, env=env)
    done = run("jalon", "push", "origin", "v1", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert remote_tip(repo, "refs/tags/v1") == []


def test_a_clean_annotated_tag_goes_through(repo, private_list):
    run("git", "tag", "-a", "v1", "-m", "release one", cwd=repo)
    done = run("jalon", "push", "origin", "v1", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert remote_tip(repo, "refs/tags/v1") != []


def test_a_tag_of_a_tree_is_refused(repo, private_list):
    run("git", "tag", "-a", "tree", "-m", "a tree", "HEAD^{tree}", cwd=repo)
    done = run("jalon", "push", "origin", "tree", cwd=repo)
    assert done.returncode == 1 and "is a tree" in done.stderr


@pytest.mark.parametrize("resolution, refused", [("a resolved line\n", False), (f"resolved by {NAME}\n", True)])
def test_a_merge_is_read_for_what_its_resolution_adds(repo, private_list, resolution, refused):
    # Both parents are clean; only the resolution can hold the name.
    run("git", "checkout", "-q", "-b", "side", cwd=repo)
    commit(repo, "first.txt", "the side's line\n", "the side")
    run("git", "checkout", "-q", "main", cwd=repo)
    commit(repo, "first.txt", "main's line\n", "main")
    run("git", "merge", "-q", "side", cwd=repo)
    tip = commit(repo, "first.txt", resolution, "merged")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    if refused:
        assert done.returncode == 1 and "private-name" in done.stderr
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo) == [tip]


@pytest.mark.parametrize("how", ["new", "renamed", "empty"])
def test_a_name_in_a_path_stops_the_push(repo, private_list, how):
    # A clean file can carry the name in its path alone.
    before = remote_tip(repo)
    if how == "renamed":
        run("git", "mv", "first.txt", f"{NAME}.txt", cwd=repo)
        run("git", "commit", "-q", "-m", "renamed", cwd=repo)
    else:
        (repo / "notes").mkdir()
        commit(repo, f"notes/{NAME}.txt", "" if how == "empty" else "a clean line\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert remote_tip(repo) == before


def test_a_skip_after_an_option_whose_value_is_a_double_dash_is_refused(repo, private_list, tmp_path):
    # `-o --` gives -o the value `--`; git still reads what follows as options.
    run("git", "config", "receive.advertisePushOptions", "true", cwd=tmp_path / "remote.git")
    before = remote_tip(repo)
    commit(repo, "second.txt", f"written by {NAME}\n", "the second commit")
    done = run("jalon", "push", "-o", "--", "origin", "main", "--no-verify", cwd=repo)
    assert done.returncode == 1 and "would skip the check" in done.stderr
    assert remote_tip(repo) == before


@pytest.mark.parametrize("listed", [False, True])
def test_a_file_whose_diff_is_turned_off_is_still_read(repo, private_list, listed):
    # `-diff` in .gitattributes hides a text file's patch.
    (repo / ".gitattributes").write_text("*.ps -diff\n")
    tip = commit(repo, "notes.ps", f"written by {NAME if listed else 'someone'}\n", "the second commit")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    if listed:
        assert done.returncode == 1 and "private-name" in done.stderr
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo) == [tip]


@pytest.mark.parametrize("resolution, refused", [("a resolved line\n", False), (f"resolved by {NAME}\n", True)])
def test_a_merge_of_three_parents_is_read_for_what_it_adds(repo, private_list, resolution, refused):
    # The three parents are clean; the merge commit itself adds a file.
    for side in ("one", "two"):
        run("git", "checkout", "-q", "-b", side, "main", cwd=repo)
        commit(repo, f"{side}.txt", "a clean line\n", side)
    run("git", "checkout", "-q", "main", cwd=repo)
    commit(repo, "main.txt", "a clean line\n", "main's own")
    assert run("git", "merge", "-q", "--no-commit", "one", "two", cwd=repo).returncode == 0
    tip = commit(repo, "merged.txt", resolution, "merged")
    assert len(run("git", "rev-parse", "HEAD^@", cwd=repo).stdout.split()) == 3
    done = run("jalon", "push", "origin", "main", cwd=repo)
    if refused:
        assert done.returncode == 1 and "private-name" in done.stderr
    else:
        assert done.returncode == 0, done.stderr
        assert remote_tip(repo) == [tip]


ACCENTED = '\n[[rules]]\nid = "accented-name"\nregex = """Zörblatt"""\n'


@pytest.mark.parametrize("name, refused", [("notes-Zörblatt.txt", True), ("notes-café.txt", False)])
def test_a_name_with_accents_is_read_as_it_is_spelled(repo, alone, private_list, tmp_path, name, refused):
    # Git quotes such a path unless told not to; both checks see the real name.
    private_list.write_text(private_list.read_text() + ACCENTED)
    tip = commit(repo, name, "a clean line\n", "the second commit")
    pushed = run("jalon", "push", "origin", "main", cwd=repo)
    export = tmp_path / "export"
    export.mkdir()
    (export / name).write_text("a clean line\n")
    folder = run("jalon", "leak", "dir", export)
    if refused:
        assert pushed.returncode == 1 and "accented-name" in pushed.stderr
        assert folder.returncode == 1 and "accented-name" in folder.stderr
    else:
        assert pushed.returncode == 0, pushed.stderr
        assert remote_tip(repo) == [tip] and folder.returncode == 0, folder.stderr


def test_a_refusal_says_when_the_destination_is_ahead_of_this_clone(repo, outside, private_list, tmp_path):
    # A tip this clone lacks hides what the destination already holds.
    answer(outside, "repo-visibility", "private\n")
    commit(repo, "old.txt", f"written by {NAME}\n", "an old commit")
    assert run("jalon", "push", "origin", "main", cwd=repo).returncode == 0
    other = tmp_path / "other"
    run("git", "clone", "-q", tmp_path / "remote.git", other)
    commit(other, "theirs.txt", "a clean line\n", "their commit")
    assert run("git", "push", "-q", "origin", "main", cwd=other).returncode == 0
    answer(outside, "repo-visibility", "public\n")
    run("git", "checkout", "-q", "-b", "mine", cwd=repo)
    commit(repo, "mine.txt", "a clean line\n", "my commit")
    done = run("jalon", "push", "origin", "mine", cwd=repo)
    assert done.returncode == 1 and "fetch, then push again" in done.stderr


def test_a_refusal_comes_before_the_repositorys_own_hook_runs(repo, private_list):
    # The repository's hook may send content elsewhere, as Git LFS's does: it does not run on a refused push.
    beside = own_hook(repo, 0)
    before = remote_tip(repo)
    commit(repo, "data.csv", f"written by {NAME}\n", "a dataset")
    done = run("jalon", "push", "origin", "main", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert remote_tip(repo) == before and not (beside / "hook-input").exists()


QUOTED = '\n[[rules]]\nid = "quoted-name"\nregex = """Zorb"latt"""\n'


@pytest.mark.parametrize("name, refused", [('Zorb"latt.txt', True), ("plain.txt", False)])
def test_a_name_git_would_quote_is_read_as_it_is_spelled(repo, private_list, tmp_path, name, refused):
    # Git still escapes a quote or a backslash in a name, whatever core.quotePath says.
    private_list.write_text(private_list.read_text() + QUOTED)
    tip = commit(repo, name, "", "an empty file")
    pushed = run("jalon", "push", "origin", "main", cwd=repo)
    export = tmp_path / "export"
    export.mkdir()
    (export / name).write_text("")
    folder = run("jalon", "leak", "dir", export)
    if refused:
        assert pushed.returncode == 1 and "quoted-name" in pushed.stderr
        assert folder.returncode == 1 and "quoted-name" in folder.stderr
    else:
        assert pushed.returncode == 0, pushed.stderr
        assert remote_tip(repo) == [tip] and folder.returncode == 0, folder.stderr


# Texts and folders.

def test_an_issue_body_with_a_listed_name_is_not_filed_on_a_public_repository(outside, body, private_list):
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "repo-visibility", "public\n")
    body.write_text(body.read_text().replace("Because the source says so.", f"Because {NAME} said so."))
    done = run("jalon", "park", "file", "--title", "A title", "--body-file", body, "--depth", "quick")
    assert done.returncode != 0 and "private-name" in done.stderr
    assert calls(outside, FILING) == []


def test_an_issue_title_with_a_listed_name_is_not_filed_either(outside, body, private_list):
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "repo-visibility", "public\n")
    done = run("jalon", "park", "file", "--title", f"Ask {NAME}", "--body-file", body, "--depth", "quick")
    assert done.returncode != 0
    assert calls(outside, FILING) == []


def test_without_a_list_no_issue_is_filed_on_a_public_repository(outside, body):
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "repo-visibility", "public\n")
    done = run("jalon", "park", "file", "--title", "A title", "--body-file", body, "--depth", "quick")
    assert done.returncode != 0 and "no private list at" in done.stderr
    assert calls(outside, FILING) == []


def test_leak_text_passes_a_clean_text_and_refuses_a_listed_name(outside, private_list):
    assert run("jalon", "leak", "text", input="a clean line\n").returncode == 0
    done = run("jalon", "leak", "text", input=f"a line about {NAME}\n")
    assert done.returncode == 1 and "private-name" in done.stderr


def test_leak_dir_passes_a_clean_folder_and_refuses_a_listed_name(outside, alone, private_list):
    (alone / "folder").mkdir()
    (alone / "folder/a.txt").write_text("a clean line\n")
    assert run("jalon", "leak", "dir", "folder").returncode == 0
    (alone / "folder/b.txt").write_text(f"a line about {NAME}\n")
    done = run("jalon", "leak", "dir", "folder")
    assert done.returncode == 1 and "private-name" in done.stderr


# A ZIP made by `zip -P`, whose one member holds the listed name.
LOCKED = base64.b64decode(
    "UEsDBAoACQAAAKRde12KFpe4IgAAABYAAAAJABwAbm90ZXMudHh0VVQJAANDbQlrQ20Ja3V4CwABBPUBAAAEAAAAAFUWBvfGROZbKJGlxAzJTREFtpD9"
    "U3J3udP9z7IGqvFBXT5QSwcIihaXuCIAAAAWAAAAUEsBAh4DCgAJAAAApF17XYoWl7giAAAAFgAAAAkAGAAAAAAAAQAAAKSBAAAAAG5vdGVzLnR4dFVU"
    "BQADQ20Ja3V4CwABBPUBAAAEAAAAAFBLBQYAAAAAAQABAE8AAAB1AAAAAAA=")


def not_text(folder):
    """A ZIP whose text holds the listed name, an image and an encrypted ZIP:
    none is text, and none is opened. Returns their names."""
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("notes.txt", f"a line about {NAME}\n" * 50)
    (folder / "export.zip").write_bytes(packed.getvalue())
    (folder / "photo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(256)))
    (folder / "locked.zip").write_bytes(LOCKED)
    return ["export.zip", "locked.zip", "photo.png"]


@pytest.mark.parametrize("listed", [False, True])
def test_what_is_not_text_is_named_and_does_not_decide(repo, private_list, tmp_path, listed):
    # In a folder and in a pushed range: the three are named as not read, and
    # the exit code is the one the text beside them earns.
    folder = tmp_path / "export"
    folder.mkdir()
    for where in (folder, repo):
        names = not_text(where)
        (where / "  spaced.png").write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(range(255, -1, -1)))
        names.append("  spaced.png")  # named with its two spaces, in a push as in a folder
        (where / "notes.txt").write_text(f"written by {NAME if listed else 'someone'}\n")
    run("git", "add", "notes.txt", *names, cwd=repo)
    assert run("git", "commit", "-q", "-m", "an export", cwd=repo).returncode == 0
    for done in (run("jalon", "leak", "dir", folder), run("jalon", "push", "origin", "main", cwd=repo)):
        assert done.returncode == (1 if listed else 0), done.stderr
        assert ("private-name" in done.stderr) is listed
        for name in names:
            assert f"jalon: not read, as it is not text: {name!r}" in done.stderr


def test_no_folder_above_the_copy_sets_a_text_aside(outside, alone, private_list, tmp_path):
    # gitleaks' own rules skip what lies under such a folder; the copy it reads may be made in one.
    (alone / "folder").mkdir()
    (alone / "folder/a.txt").write_text(f"a line about {NAME}\n")
    (tmp_path / "node_modules").mkdir()
    done = run("jalon", "leak", "dir", "folder", env={"TMPDIR": str(tmp_path / "node_modules")})
    assert done.returncode == 1 and "private-name" in done.stderr and "file 0 is 'a.txt'" in done.stderr


@pytest.mark.parametrize("make", ["file in a named folder", "empty named file", "link to a named path"])
def test_leak_dir_reads_names_and_link_targets(outside, alone, private_list, make):
    # The export can name what its contents do not.
    folder = alone / "folder"
    folder.mkdir()
    (folder / "a.txt").write_text("a clean line\n")
    (folder / "clean-link").symlink_to("a.txt")
    assert run("jalon", "leak", "dir", "folder").returncode == 0
    if make == "file in a named folder":
        (folder / NAME).mkdir()
        (folder / NAME / "b.txt").write_text("a clean line\n")
    elif make == "empty named file":
        (folder / f"{NAME}.txt").write_text("")
    else:
        (folder / "link").symlink_to(f"/elsewhere/{NAME}/notes")
    done = run("jalon", "leak", "dir", "folder")
    assert done.returncode == 1 and "private-name" in done.stderr


@pytest.mark.skipif(__import__("os").geteuid() == 0, reason="root reads every file")
def test_leak_dir_refuses_a_file_it_cannot_read(outside, alone, private_list):
    (alone / "folder").mkdir()
    (alone / "folder/a.txt").write_text("a clean line\n")
    (alone / "folder/locked.txt").write_text(f"a line about {NAME}\n")
    (alone / "folder/locked.txt").chmod(0)
    try:
        done = run("jalon", "leak", "dir", "folder")
    finally:
        (alone / "folder/locked.txt").chmod(0o644)
    assert done.returncode == 1 and "cannot read" in done.stderr


def test_leak_dir_refuses_what_is_not_a_file_a_folder_or_a_link(outside, alone, private_list):
    (alone / "folder").mkdir()
    __import__("os").mkfifo(alone / "folder/pipe")
    done = run("jalon", "leak", "dir", "folder")
    assert done.returncode == 1 and "neither a file" in done.stderr


def test_leak_commits_reads_a_range(repo, private_list):
    commit(repo, "second.txt", "a clean line\n", f"as {NAME} asked")
    assert run("jalon", "leak", "commits", "origin/main..HEAD", cwd=repo).returncode == 1
    assert run("jalon", "leak", "commits", "origin/main..origin/main", cwd=repo).returncode == 0


# status: the two posts, and the refusals that keep a pull request from choosing what judges it.

DECLARED = '[tests]\nplace = "here"\ncommands = ["touch ran-1", "true"]\n'
STATUSES = "api repos/owner/name/statuses/"


def pull(outside, repo, title="A clean title", state="OPEN", head=None, declared=DECLARED):
    """Pull request 5 of owner/name, at `head` (the checkout's HEAD unless
    given), with `declared` as the default branch's jalon.toml (None: it has
    none)."""
    head = head or run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "pr-view", json.dumps({"state": state, "headRefOid": head, "title": title}))
    answer(outside, "pr-view--json-state,headRefOid,baseRefName",
           json.dumps({"baseRefName": "main", "headRefOid": head, "state": state}, separators=(",", ":")))
    answer(outside, "api-contents", *(("gh: Not Found (HTTP 404)", 1) if declared is None else (declared,)))
    return head


def test_status_tests_runs_the_declared_commands_here_and_posts_success(repo, outside, private_list):
    head = pull(outside, repo)
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert (repo / "ran-1").exists()
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/tests "
        f"-f description=2 commands passed at {head[:7]}; run here by jalon status tests"]
    # Read with no ref: GitHub answers with the default branch's file.
    assert calls(outside, "api repos/owner/name/contents/") == [
        "api repos/owner/name/contents/jalon.toml --hostname github.com -H Accept: application/vnd.github.raw+json"]


def test_status_tests_posts_failure_at_the_first_command_that_fails(repo, outside, private_list):
    head = pull(outside, repo, declared='[tests]\nplace = "here"\ncommands = ["true", "exit 3", "touch never"]\n')
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 1 and not (repo / "never").exists()
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=failure -f context=jalon/tests "
        f"-f description=Command 2 of 3 exited 3 at {head[:7]}; run here by jalon status tests"]


@pytest.mark.parametrize("case, said", [
    ("merged", "is merged, not open"),
    ("elsewhere", "not at pull request 5's head"),
    ("changed", "git status shows changes"),
    ("untracked", "git status shows changes"),
    ("no base", "refs/remotes/origin/main"),
])
def test_status_tests_refuses_a_checkout_that_is_not_the_head_and_posts_nothing(repo, outside, private_list,
                                                                               case, said):
    first = run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
    if case == "elsewhere":
        commit(repo, "second.txt", "a clean line\n", "the second commit")
    pull(outside, repo, state="MERGED" if case == "merged" else "OPEN", head=first)
    if case == "changed":
        (repo / "first.txt").write_text("a changed line\n")
    if case == "untracked":
        (repo / "new.txt").write_text("a clean line\n")
    if case == "no base":
        run("git", "update-ref", "-d", "refs/remotes/origin/main", cwd=repo)
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 1 and said in done.stderr
    assert calls(outside, STATUSES) == [] and not (repo / "ran-1").exists()


@pytest.mark.parametrize("declared", [None, '[tests]\nplace = "github"\ncommands = ["touch ran-1"]\n'])
def test_status_tests_runs_nothing_without_a_declaration_it_can_run_on_the_default_branch(repo, outside, private_list,
                                                                                         declared):
    pull(outside, repo, declared=declared)
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 1 and calls(outside, STATUSES) == [] and not (repo / "ran-1").exists()


def test_status_tests_runs_the_default_branchs_commands_not_the_pull_requests(repo, outside, private_list):
    commit(repo, "jalon.toml", '[tests]\nplace = "here"\ncommands = ["touch ran-by-the-pull-request"]\n', "declare")
    pull(outside, repo, declared='[tests]\nplace = "here"\ncommands = ["touch ran-by-the-default-branch"]\n')
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert (repo / "ran-by-the-default-branch").exists() and not (repo / "ran-by-the-pull-request").exists()


def test_status_tests_runs_each_command_with_the_machines_python3_before_jalons_own(repo, outside, private_list,
                                                                                  tmp_path):
    # jalon runs from a virtual environment whose folder is first on PATH, as uv run and uvx put it: a declared
    # command finds the machine's python3, and that folder last, the other entries in their order.
    assert sys.prefix != sys.base_prefix  # the stand-in jalon runs this interpreter, a virtual environment's
    own, bin, machine = os.path.dirname(sys.executable), str(tmp_path / "bin"), tmp_path / "machine"
    machine.mkdir()
    (machine / "python3").write_text("#!/bin/sh\n")
    (machine / "python3").chmod(0o755)
    rest = [entry for entry in os.environ["PATH"].split(os.pathsep)  # own, under any name: a linked .venv has two
            if entry != bin and os.path.realpath(entry) != os.path.realpath(own)]
    given = os.pathsep.join([bin, own, str(machine), *rest])
    assert shutil.which("python3", path=given) == os.path.join(own, "python3")  # what the command met before
    pull(outside, repo, declared="[tests]\nplace = \"here\"\ncommands = ['command -v python3 > found; "
                                 "printf %s \"$PATH\" > path']\n")
    done = run("jalon", "status", "tests", "5", cwd=repo, env={"PATH": given})
    assert done.returncode == 0, done.stderr
    assert (repo / "found").read_text() == f"{machine / 'python3'}\n"
    assert (repo / "path").read_text() == os.pathsep.join([bin, str(machine), *rest, own])


def test_status_tests_reads_a_relative_path_entry_from_the_top_of_the_checkout(repo, outside, private_list, tmp_path):
    # An entry of PATH that is not absolute names a folder from where the declared command runs, the top of the
    # checkout, not from where jalon was started: one that names jalon's own folder from there goes last too.
    assert sys.prefix != sys.base_prefix  # the stand-in jalon runs this interpreter, a virtual environment's
    own, bin, machine = os.path.dirname(sys.executable), str(tmp_path / "bin"), tmp_path / "machine"
    machine.mkdir()
    (machine / "python3").write_text("#!/bin/sh\n")
    (machine / "python3").chmod(0o755)
    (repo / "below").mkdir()
    rest = [entry for entry in os.environ["PATH"].split(os.pathsep)  # own, under any name: a linked .venv has two
            if entry != bin and os.path.realpath(entry) != os.path.realpath(own)]
    given = os.pathsep.join([bin, os.path.relpath(own, repo), str(machine), *rest])
    pull(outside, repo, declared="[tests]\nplace = \"here\"\ncommands = ['command -v python3 > found; "
                                 "printf %s \"$PATH\" > path']\n")
    done = run("jalon", "status", "tests", "5", cwd=repo / "below", env={"PATH": given})
    assert done.returncode == 0, done.stderr
    assert (repo / "found").read_text() == f"{machine / 'python3'}\n"
    assert (repo / "path").read_text() == os.pathsep.join([bin, str(machine), *rest, own])


def test_status_title_posts_success_for_a_title_the_list_passes(repo, outside, private_list):
    head = pull(outside, repo)
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/title "
        "-f description=The title passes the private list; posted by jalon status title"]


def test_status_title_posts_its_status_once_where_the_connection_drops(repo, outside, private_list):
    """A status sent again could land after a newer one for the same commit and context, and replace it."""
    pull(outside, repo)
    (outside / "api-statuses.fails").write_text("read tcp 10.0.0.2:50000->140.82.112.6:443: read: connection reset by peer\n")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode != 0 and "connection reset by peer" in done.stderr and "run 2" not in done.stderr
    assert len(calls(outside, STATUSES)) == 1


def test_status_title_posts_failure_for_a_title_with_a_listed_name(repo, outside, private_list):
    head = pull(outside, repo, title=f"Ask {NAME} first")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=failure -f context=jalon/title "
        "-f description=The title does not pass the private list; posted by jalon status title"]


def test_status_title_posts_nothing_on_a_private_repository(repo, outside, private_list):
    pull(outside, repo, title=f"Ask {NAME} first")
    answer(outside, "repo-visibility", "private\n")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 1 and "checks nothing yet" in done.stderr and calls(outside, STATUSES) == []


def test_a_description_the_list_refuses_is_not_posted(repo, outside, private_list):
    private_list.write_text(LIST + "\n[[rules]]\nid = \"a-phrase\"\ndescription = \"a listed phrase\"\n"
                                   "regex = '''posted by jalon'''\n")
    pull(outside, repo)
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 1 and "a-phrase" in done.stderr and calls(outside, STATUSES) == []


# status: the answers to the first read of its pull request.

@pytest.mark.parametrize("after", ["", "; exit 3"])
def test_status_tests_posts_nothing_when_the_checkout_moved_while_the_commands_ran(repo, outside, private_list, after):
    commit(repo, "second.txt", "a clean line\n", "the second commit")
    pull(outside, repo, declared=f'[tests]\nplace = "here"\ncommands = ["git checkout -q HEAD~1{after}"]\n')
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 1 and "moved" in done.stderr
    assert calls(outside, STATUSES) == [] and calls(outside, "pr comment") == []


def test_status_tests_runs_at_the_top_of_a_checkout_whose_name_ends_in_a_space(alone, outside, private_list):
    checkout, sibling = alone / "checkout ", alone / "checkout"
    sibling.mkdir()
    run("git", "init", "-q", "-b", "main", checkout)
    commit(checkout, "first.txt", "a clean line\n", "the first commit")
    run("git", "update-ref", "refs/remotes/origin/main", "HEAD", cwd=checkout)  # a clone's copy of origin's main
    answer(outside, "repo-visibility", "public\n")
    pull(outside, checkout, declared='[tests]\nplace = "here"\ncommands = ["touch ran-1"]\n')
    done = run("jalon", "status", "tests", "5", cwd=checkout)
    assert done.returncode == 0, done.stderr
    assert (checkout / "ran-1").exists() and not (sibling / "ran-1").exists()


def test_a_repository_made_public_while_the_tests_ran_gets_a_checked_description(repo, outside, private_list):
    private_list.write_text(LIST + "\n[[rules]]\nid = \"a-phrase\"\ndescription = \"a listed phrase\"\n"
                                   "regex = '''run here by jalon'''\n")
    answer(outside, "repo-visibility", "private\n")
    pull(outside, repo, declared="[tests]\nplace = \"here\"\ncommands = ['printf public > \"$GH_STANDIN/repo-visibility.out\"']\n")
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 1 and "a-phrase" in done.stderr and calls(outside, STATUSES) == []


def test_status_title_posts_on_a_closed_pull_request(repo, outside, private_list):
    head = pull(outside, repo, state="CLOSED")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/title "
        "-f description=The title passes the private list; posted by jalon status title"]


# status tests: the comment of what each command printed.

STATED = ("`jalon/tests` is posted as `{state}` on `{head}`: the commands the default branch declares, run here by "
          "`jalon status tests` from (?P<began>{time}) to (?P<ended>{time}). Each command, the last line it printed and "
          "its exit code:\n\n````\n")
STAMP = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ"


@pytest.mark.parametrize("passes", [True, False])
def test_status_tests_states_what_each_command_printed_in_one_comment(repo, outside, private_list, passes):
    commit(repo, "gone.txt", "one\ntwo\n", "a file to delete")
    assert run("git", "push", "-q", "origin", "main", cwd=repo).returncode == 0
    run("git", "fetch", "-q", "origin", cwd=repo)
    base = run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
    run("git", "switch", "-q", "-c", "5-work", cwd=repo)
    (repo / "added.txt").write_text("one\ntwo\n")
    (repo / "first.txt").write_text("a clean line\nanother\nand a last one with no line break")
    run("git", "rm", "-q", "gone.txt", cwd=repo)
    run("git", "add", "first.txt", cwd=repo)
    head = commit(repo, "added.txt", "one\ntwo\n", "the work")
    commands = (["printf 'one\\n\\ntwo\\n\\n'", "echo out; echo 'err  ' >&2", "true"] if passes
                else ["true", "echo failing; exit 3", "touch never"])
    pull(outside, repo, head=head, declared="[tests]\nplace = \"here\"\ncommands = " + json.dumps(commands) + "\n")
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == (0 if passes else 1), done.stderr
    shown = ("$ printf 'one\\n\\ntwo\\n\\n'\ntwo\nexit 0\n$ echo out; echo 'err  ' >&2\nerr  \nexit 0\n$ true\nexit 0\n````\n"
             if passes else "$ true\nexit 0\n$ echo failing; exit 3\nfailing\nexit 3\n````\n\nThe 1 after it did not run.\n")
    stated = (outside / "stdin").read_text()
    assert re.fullmatch(STATED.format(state="success" if passes else "failure", head=head[:7], time=STAMP)
                        + re.escape(shown + f"\nThe lines of each file the change touches, at `{base[:7]}` and at "
                                    f"`{head[:7]}`:\n\n| File | Before | After |\n|---|---:|---:|\n"
                                    "| `added.txt` | 0 | 2 |\n| `first.txt` | 1 | 3 |\n| `gone.txt` | 2 | 0 |\n"
                                    "| All 3 | 3 | 5 |\n"), stated), stated
    if passes:  # what each command printed, on either stream, reaches standard output as it was printed
        assert done.stdout.startswith("one\n\ntwo\n\nout\nerr  \n"), done.stdout
    description = f"3 commands passed at {head[:7]}" if passes else f"Command 2 of 3 exited 3 at {head[:7]}"
    assert calls(outside, "") == [
        "repo view --json url --jq .url",
        "pr view 5 --repo https://github.com/owner/name --json state,headRefOid,baseRefName",
        "api repos/owner/name/contents/jalon.toml --hostname github.com -H Accept: application/vnd.github.raw+json",
        "api repos/owner/name --hostname github.com --jq .visibility",
        f"{STATUSES}{head} --hostname github.com -f state={'success' if passes else 'failure'} -f context=jalon/tests "
        f"-f description={description}; run here by jalon status tests",
        "api repos/owner/name --hostname github.com --jq .visibility",
        "pr comment 5 --repo https://github.com/owner/name --body-file -"]


def test_status_tests_counts_a_files_lines_in_the_head_commit_not_on_disk(repo, outside, private_list):
    commit(repo, "built.txt", "one\ntwo\n", "a file a build writes")
    run("git", "update-ref", "refs/remotes/origin/main", "HEAD", cwd=repo)
    run("git", "rm", "-q", "built.txt", cwd=repo)
    pull(outside, repo, head=commit(repo, ".gitignore", "built.txt\n", "ignore it"))
    (repo / "built.txt").write_text("built again\n")  # ignored, so git status still prints nothing
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert "| `built.txt` | 2 | 0 |\n| All 2 | 2 | 1 |\n" in (outside / "stdin").read_text()


def test_status_tests_posts_its_status_but_not_a_comment_the_list_refuses(repo, outside, private_list):
    head = pull(outside, repo, declared=f'[tests]\nplace = "here"\ncommands = ["echo as {NAME} said"]\n')
    done = run("jalon", "status", "tests", "5", cwd=repo)
    assert done.returncode == 1 and calls(outside, "pr comment") == []
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/tests "
        f"-f description=1 commands passed at {head[:7]}; run here by jalon status tests"]
    assert "jalon: the comment of what each command printed is not posted:" in done.stderr
    assert "private-name" in done.stderr


def test_status_tests_passes_on_what_a_command_prints_before_its_line_ends(repo, outside, private_list, tmp_path):
    signal = tmp_path / "signal"
    signal.mkdir()
    waits = f'printf started; touch "{signal}/printed"; while [ ! -f "{signal}/go" ]; do sleep 0.05; done; echo " done"'
    pull(outside, repo, declared=f'[tests]\nplace = "here"\ncommands = [{json.dumps(waits)}]\n')
    jalon = subprocess.Popen(["jalon", "status", "tests", "5"], cwd=repo, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for _ in range(400):
            if (signal / "printed").exists():
                break
            time.sleep(0.05)
        ready = select.select([jalon.stdout], [], [], 5)[0]  # the command is still running: no line has ended
        seen = os.read(jalon.stdout.fileno(), 100) if ready else b""
    finally:
        (signal / "go").touch()
        out, err = jalon.communicate(timeout=60)
    assert seen == b"started", err
    assert jalon.returncode == 0 and seen + out.split(b"\n", 1)[0] == b"started done"


# status review: the status on the maintainer's word, and its comment.

WORD = "  Skip review and merge.\nThe change is two lines.  "  # quoted as given, the spaces at its ends too


def posted(outside):
    """The comments and statuses the stand-in was asked to post, in order."""
    return [line for line in (outside / "calls").read_text().splitlines() if line.startswith(("pr comment", STATUSES))]


def test_status_review_posts_the_words_in_a_comment_and_then_the_status(repo, outside, private_list):
    head = pull(outside, repo)
    done = run("jalon", "status", "review", "5", "--word", WORD, cwd=repo)
    assert done.returncode == 0, done.stderr
    assert posted(outside) == [
        "pr comment 5 --repo https://github.com/owner/name --body-file -",
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/review -f description="
        "On the maintainer's word, quoted in a comment on the pull request; posted by jalon status review"]
    assert (outside / "stdin").read_text() == (
        f"`jalon/review` is posted on `{head[:7]}` on the maintainer's word:\n\n"
        ">   Skip review and merge.\n> The change is two lines.  \n\nPosted by `jalon status review`.")
    assert calls(outside, "api user") == []  # the signed-in account is not read


@pytest.mark.parametrize("word, rule", [(f"As {NAME} said: skip it.", "private-name"),
                                        ("As Ada\nQuill said: skip it.", "two-words")])
def test_status_review_posts_nothing_when_the_list_refuses_the_words(repo, outside, private_list, word, rule):
    """The second name lies across a line break: the quote mark put before each line of the comment would hide it."""
    private_list.write_text(LIST + "\n[[rules]]\nid = \"two-words\"\ndescription = \"a listed name of two words\"\n"
                                   "regex = '''Ada\\s+Quill'''\n")
    pull(outside, repo)
    done = run("jalon", "status", "review", "5", "--word", word, cwd=repo)
    assert done.returncode == 1 and rule in done.stderr and posted(outside) == []


@pytest.mark.parametrize("state, word, said", [("CLOSED", WORD, "is closed, not open"),
                                               ("MERGED", WORD, "is merged, not open"), ("OPEN", " \n", "--word is empty")])
def test_status_review_refuses_a_pull_request_that_is_not_open_and_empty_words(repo, outside, private_list, state, word,
                                                                               said):
    pull(outside, repo, state=state)
    done = run("jalon", "status", "review", "5", "--word", word, cwd=repo)
    assert done.returncode == 1 and said in done.stderr and posted(outside) == []


def test_status_review_on_a_private_repository_posts_both_with_no_list_on_the_machine(repo, outside):
    pull(outside, repo)
    answer(outside, "repo-visibility", "private\n")
    done = run("jalon", "status", "review", "5", "--word", WORD, cwd=repo)  # no list on this machine: none is read
    assert done.returncode == 0, done.stderr
    assert len(posted(outside)) == 2


@pytest.mark.parametrize("given", ["the head", "another commit"])
def test_status_review_with_head_posts_only_on_that_commit(repo, outside, private_list, given):
    # A push between the maintainer's word and the command moves the head: the word stays with the commit he saw.
    seen = run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
    head = seen if given == "the head" else commit(repo, "second.txt", "a clean line\n", "pushed after the word")
    pull(outside, repo, head=head)
    done = run("jalon", "status", "review", "5", "--word", WORD, "--head", seen, cwd=repo)
    if given == "the head":
        assert done.returncode == 0, done.stderr
        assert posted(outside) == [
            "pr comment 5 --repo https://github.com/owner/name --body-file -",
            f"{STATUSES}{seen} --hostname github.com -f state=success -f context=jalon/review -f description="
            "On the maintainer's word, quoted in a comment on the pull request; posted by jalon status review"]
    else:
        said = f"pull request 5's head is {head}, not {seen}: nothing is posted"
        assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
        assert posted(outside) == []


# commit: the two hooks, run by git itself, and the title against the default branch's vocabulary.

def hooks(repo):
    """git's own pre-commit and commit-msg hooks in `repo`, each two lines running jalon."""
    for name, line in (("pre-commit", "exec jalon commit branch"), ("commit-msg", 'exec jalon commit message "$1"')):
        hook = repo / ".git" / "hooks" / name
        hook.write_text(f"#!/bin/sh\n{line}\n")
        hook.chmod(0o755)


@pytest.fixture
def declared(repo):
    """The repository with `[commits]` committed, `records/` its data folder, origin/HEAD naming main, and the
    two hooks in place."""
    commit(repo, "jalon.toml", '[commits]\ndata = ["records/"]\n', "change: declare the commit rules")
    run("git", "remote", "set-head", "origin", "main", cwd=repo)
    hooks(repo)
    return repo


def attempt(repo, name, message, text="a clean line\n"):
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text(text)
    run("git", "add", name, cwd=repo)
    return run("git", "commit", "-q", "-m", message, cwd=repo)


def test_a_commit_on_the_default_branch_outside_the_data_folders_is_refused(declared):
    before = run("git", "rev-parse", "HEAD", cwd=declared).stdout
    done = attempt(declared, "src.txt", "change: a change made on main")
    assert done.returncode == 1 and "'src.txt' lies outside every data folder" in done.stderr
    assert run("git", "rev-parse", "HEAD", cwd=declared).stdout == before


def test_a_data_only_commit_lands_on_the_default_branch(declared):
    assert attempt(declared, "records/one.txt", "record: one record").returncode == 0


def test_a_commit_on_another_branch_lands(declared):
    run("git", "switch", "-q", "-c", "13-work", cwd=declared)
    done = attempt(declared, "src.txt", "change: a change made on a branch")
    assert done.returncode == 0 and done.stderr == ""


def test_a_detached_head_lands(declared):
    run("git", "switch", "-q", "--detach", cwd=declared)
    assert attempt(declared, "src.txt", "change: a change made detached").returncode == 0


@pytest.mark.parametrize("subject", ["Check commit subjects", "feat: a type it does not declare"])
def test_a_subject_outside_the_vocabulary_is_refused_by_the_hook(declared, subject):
    run("git", "switch", "-q", "-c", "13-work", cwd=declared)
    done = attempt(declared, "src.txt", subject)
    assert done.returncode == 1 and "the commit subject" in done.stderr


REFUSED_UNDER_THE_DEFAULTS = """\
jalon: refused: the commit subject 'refactor: x': the type 'refactor' is not declared in jalon.toml [commits]
the declared types, in order; the first that fits is the commit's type:
  revert: undoes an earlier commit whole; git's own `Revert "…"` and `Reapply "…"` pass.
  record: touches only files in a data folder `jalon.toml` declares.
  test: touches only tests.
  design: only words that record a decision or a plan.
  deliver: only a finished piece for someone outside the work.
  document: only words that describe or instruct the work, and nothing it does.
  guard: the repository's own checks on its work: its hooks, its gates, its required statuses.
  maintain: upkeep meant to change nothing the work does: dependencies, tooling, restructured code.
  fix: makes the work do what it already says it does.
  change: anything else: adds to or changes what the work does.
"""

REFUSED_UNDER_ITS_OWN_LIST = """\
jalon: refused: the commit subject 'change: x': the type 'change' is not declared in jalon.toml [commits]
the declared types, in order; the first that fits is the commit's type:
  release
  fix: makes the work do what it already says it does.
"""


@pytest.mark.parametrize("declaration, subject, refused", [
    ("[commits]\n", "refactor: x", REFUSED_UNDER_THE_DEFAULTS),
    ('[commits]\ntypes = ["release", "fix"]\n', "change: x", REFUSED_UNDER_ITS_OWN_LIST),
])
def test_a_refused_subject_is_followed_by_the_declared_types_in_their_order(repo, declaration, subject, refused):
    commit(repo, "jalon.toml", declaration, "change: declare the commit rules")
    (repo / "message.txt").write_text(f"{subject}\n")
    done = run("jalon", "commit", "message", "message.txt", cwd=repo)
    assert done.returncode == 1 and done.stderr == refused


def test_the_hooks_read_the_declaration_head_records_not_the_working_tree(declared):
    (declared / "jalon.toml").write_text('[commits]\ntypes = ["feat"]\ndata = ["src/"]\n')
    run("git", "add", "jalon.toml", cwd=declared)
    done = attempt(declared, "src/a.txt", "feat: the edit declares it")
    assert done.returncode == 1 and "outside every data folder" in done.stderr
    run("git", "switch", "-q", "-c", "13-work", cwd=declared)
    done = attempt(declared, "src/a.txt", "feat: the edit declares it")
    assert done.returncode == 1 and "the type 'feat' is not declared" in done.stderr


@pytest.mark.parametrize("case", ["no jalon.toml", "no [commits]", "unborn"])
def test_without_a_declaration_at_head_nothing_is_checked_or_said(alone, outside, case):
    run("git", "init", "-q", "-b", "main", alone)
    if case != "unborn":
        commit(alone, "jalon.toml" if case == "no [commits]" else "first.txt", '[tests]\nplace = "here"\n', "first")
        run("git", "update-ref", "refs/remotes/origin/main", "HEAD", cwd=alone)
        run("git", "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main", cwd=alone)
    hooks(alone)
    done = attempt(alone, "src.txt", "Any subject at all")
    assert done.returncode == 0 and done.stderr == ""


@pytest.mark.parametrize("declaration, said", [
    ('[commits]\nselect = ["x"]\n', "'select'"),
    ("[commits\n", "is not TOML"),
    (None, "no refs/remotes/origin/HEAD"),
])
def test_a_declaration_or_a_default_branch_it_cannot_read_warns_and_lands(declared, declaration, said):
    if declaration is None:
        run("git", "remote", "set-head", "origin", "--delete", cwd=declared)
    else:
        (declared / "jalon.toml").write_text(declaration)
        run("git", "add", "jalon.toml", cwd=declared)
        assert run("git", "commit", "-q", "--no-verify", "-m", "x", cwd=declared).returncode == 0
    done = attempt(declared, "src.txt", "change: a subject the vocabulary passes")
    assert done.returncode == 0 and said in done.stderr and done.stderr.count("jalon: warning:") == 2 - (
        declaration is None)


def test_status_title_checks_the_vocabulary_the_default_branch_declares(repo, outside, private_list):
    head = pull(outside, repo, title="Check commit subjects", declared="[commits]\n")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 1 and "does not read" in done.stderr
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=failure -f context=jalon/title "
        "-f description=The title does not read as jalon.toml [commits] allows; posted by jalon status title"]


def test_status_title_posts_success_for_a_title_the_list_and_the_vocabulary_pass(repo, outside, private_list):
    head = pull(outside, repo, title="change: check commit subjects", declared="[commits]\n")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/title -f description=The title "
        "passes the private list and the declared vocabulary; posted by jalon status title"]


@pytest.mark.parametrize("title, state", [("change: check commit subjects", "success"), ("Check them", "failure")])
def test_status_title_checks_the_grammar_alone_on_a_private_repository(repo, outside, title, state):
    pull(outside, repo, title=title, declared="[commits]\n")
    answer(outside, "repo-visibility", "private\n")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == (state == "failure")
    posted = calls(outside, STATUSES)
    assert len(posted) == 1 and f"-f state={state} " in posted[0] and "private list" not in posted[0]


def test_status_title_refuses_a_commits_table_it_cannot_read_and_posts_nothing(repo, outside, private_list):
    pull(outside, repo, title="change: x", declared='[commits]\ntypes = "change"\n')
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 1 and "types must be a list" in done.stderr and calls(outside, STATUSES) == []


def test_status_title_reads_the_default_branchs_vocabulary_not_the_pull_requests(repo, outside, private_list):
    commit(repo, "jalon.toml", '[commits]\ntypes = ["feat"]\n', "feat: declare feat")
    pull(outside, repo, title="feat: a type only the pull request declares", declared="[commits]\n")
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 1 and "the type 'feat' is not declared" in done.stderr


def test_status_title_without_a_declaration_checks_the_list_alone(repo, outside, private_list):
    head = pull(outside, repo, title="Any title at all", declared=None)
    done = run("jalon", "status", "title", "5", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, STATUSES) == [
        f"{STATUSES}{head} --hostname github.com -f state=success -f context=jalon/title "
        "-f description=The title passes the private list; posted by jalon status title"]


# commit: the answers to the read of its pull request.

def test_a_replacement_object_does_not_choose_the_rules_the_hooks_read(declared):
    blob = run("git", "hash-object", "-w", "--stdin", cwd=declared,
               input='[commits]\ntypes = ["feat"]\ndata = ["src/"]\n').stdout.strip()
    recorded = run("git", "rev-parse", "HEAD:jalon.toml", cwd=declared).stdout.strip()
    assert run("git", "replace", recorded, blob, cwd=declared).returncode == 0
    done = attempt(declared, "src/a.txt", "feat: chosen by a replacement")
    assert done.returncode == 1 and "outside every data folder" in done.stderr


def test_a_submodule_its_settings_hide_from_a_diff_is_still_refused_on_the_default_branch(declared, tmp_path):
    sub = tmp_path / "sub"
    run("git", "init", "-q", "-b", "main", sub)
    run("git", "commit", "-q", "--allow-empty", "-m", "s", cwd=sub)
    run("git", "-c", "protocol.file.allow=always", "submodule", "add", "-q", sub, "external", cwd=declared)
    run("git", "config", "-f", ".gitmodules", "submodule.external.ignore", "all", cwd=declared)
    run("git", "add", ".gitmodules", cwd=declared)
    assert run("git", "commit", "-q", "--no-verify", "-m", "change: add a submodule", cwd=declared).returncode == 0
    run("git", "commit", "-q", "--allow-empty", "-m", "s2", cwd=declared / "external")
    run("git", "add", "-f", "external", cwd=declared)
    assert run("git", "diff", "--cached", "--name-only", cwd=declared).stdout == ""  # hidden from a plain diff
    done = run("git", "commit", "-q", "-m", "change: move the submodule", cwd=declared)
    assert done.returncode == 1 and "'external' lies outside every data folder" in done.stderr


def test_a_data_path_that_is_not_ascii_lands_on_the_default_branch(declared):
    assert attempt(declared, "records/caf\u00e9 notes.txt", "record: a name git quotes").returncode == 0


def test_a_detached_head_still_warns_about_a_declaration_it_cannot_read(declared):
    (declared / "jalon.toml").write_text('[commits]\nselect = ["x"]\n')
    run("git", "add", "jalon.toml", cwd=declared)
    assert run("git", "commit", "-q", "--no-verify", "-m", "x", cwd=declared).returncode == 0
    run("git", "switch", "-q", "--detach", cwd=declared)
    done = attempt(declared, "src.txt", "Any subject at all")
    assert done.returncode == 0 and done.stderr.count("jalon: warning:") == 2


# start: the issue's branch, checked out here.

GRAPHQL = "api graphql --hostname github.com -f query="


def issue(outside, state="OPEN", body=None, title="Start the work here now", edited="2026-11-28T14:08:01Z",
          linked=(), closing=(), base="owner/name"):
    """Issue 15 of owner/name, whose default branch is main; `closing` names the head branches of the open pull
    requests that close it."""
    from conftest import BODY
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    nodes = [{"ref": {"name": branch}} for branch in linked]
    answer(outside, "api-graphql", json.dumps({"data": {"repository": {
        "defaultBranchRef": {"name": "main"},
        "issue": {"title": title, "body": BODY if body is None else body, "state": state, "lastEditedAt": edited,
                  "createdAt": "2026-11-28T14:00:00Z", "linkedBranches": {"nodes": nodes},
                  "closedByPullRequestsReferences": {"nodes": [
                      {"state": "OPEN", "headRefName": branch, "isCrossRepository": False,
                       "baseRepository": {"nameWithOwner": base}} for branch in closing]}}}}}))


@pytest.mark.parametrize("state, body, said", [
    ("CLOSED", None, "is closed, not open"),
    ("OPEN", "## Why\n\nBecause.\n", "has no ## Done when section"),
    ("OPEN", "## Done when\n\nWhen it works.\n\n```\n- not a list line\n```\n", '"Done when" holds no list line'),
    ("OPEN", "## Done when\n\nWhen it works.\n\n# Next\n\n- under another heading\n", '"Done when" holds no list line'),
])
def test_start_refuses_an_issue_with_no_criteria_to_start_from(repo, outside, state, body, said):
    issue(outside, state=state, body=body)
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 1 and said in done.stderr
    assert calls(outside, "issue develop") == [] and calls(outside, "issue comment") == []


def test_start_reads_the_issue_once_from_this_checkouts_repository(repo, outside, private_list):
    issue(outside)
    done = run("jalon", "start", "15", cwd=repo, env={"GH_REPO": "someone/else"})
    assert done.returncode == 0, done.stderr
    read = calls(outside, GRAPHQL)
    assert len(read) == 1 and read[0].endswith("-f owner=owner -f name=name -F number=15")
    assert "lastEditedAt createdAt linkedBranches" in read[0] and "defaultBranchRef" in read[0]
    ours = calls(outside, "repo view --json url") + read + calls(outside, "issue ")
    assert len(ours) == 4 and not [line for line in ours if "GH_REPO=" in line]


@pytest.mark.parametrize("linked, branch", [((), "15-start-the-work"), (("15-made-by-hand",), "15-made-by-hand")])
def test_start_makes_or_reuses_the_linked_branch_and_checks_it_out(repo, outside, private_list, linked, branch):
    issue(outside, title="Start the work: here, now", linked=linked)
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"{branch}\n"
    assert calls(outside, "issue develop") == [
        f"issue develop 15 --repo https://github.com/owner/name --base main --name {branch} --checkout"]


@pytest.mark.parametrize("extra, title, code", [(["--name", "x"], "Start the work", 2), ([], "Привет, мир", 1)])
def test_start_takes_no_name_and_refuses_a_title_that_gives_none(repo, outside, private_list, extra, title, code):
    issue(outside, title=title)
    done = run("jalon", "start", "15", *extra, cwd=repo)
    assert done.returncode == code and done.stdout == ""
    assert calls(outside, "issue develop") == [] and calls(outside, "issue comment") == []
    assert code == 2 or "link one by hand with gh issue develop" in done.stderr


def test_start_reuses_a_branch_github_lists_and_an_open_pull_request_names_once(repo, outside, private_list):
    issue(outside, linked=("15-start",), closing=("15-start",))
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, "issue develop") == [
        "issue develop 15 --repo https://github.com/owner/name --base main --name 15-start --checkout"]


def test_start_checks_out_with_git_the_branch_only_an_open_pull_request_names(repo, outside, private_list):
    # GitHub stops listing a linked branch once a pull request from it is connected to the issue, and
    # gh issue develop then tries to create the branch rather than reuse it.
    assert run("git", "push", "-q", "origin", "main:refs/heads/15-start", cwd=repo).returncode == 0
    issue(outside, closing=("15-start",))
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, "issue develop") == []
    assert run("git", "branch", "--show-current", cwd=repo).stdout == "15-start\n"
    assert calls(outside, "issue comment") == ["issue comment 15 --repo https://github.com/owner/name --body-file -"]


def test_start_counts_no_pull_request_based_in_another_repository(repo, outside, private_list):
    issue(outside, linked=("15-start",), closing=("15-elsewhere",), base="someone/else")
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, "issue develop") == [
        "issue develop 15 --repo https://github.com/owner/name --base main --name 15-start --checkout"]


def test_start_posts_nothing_where_a_tag_has_the_branchs_name(repo, outside, private_list):
    tip = commit(repo, "second.txt", "a clean line\n", "the second commit")
    assert run("git", "push", "-q", "origin", "HEAD:refs/heads/15-start", cwd=repo).returncode == 0
    run("git", "reset", "-q", "--hard", "HEAD~1", cwd=repo)
    run("git", "tag", "15-start", cwd=repo)
    issue(outside, closing=("15-start",))
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 1 and calls(outside, "issue comment") == []
    assert run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip() != tip


def test_start_refuses_an_issue_with_more_than_one_linked_branch(repo, outside):
    issue(outside, linked=("15-one", "15-two"))
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 1 and "2 linked branches: 15-one, 15-two" in done.stderr
    assert calls(outside, "issue develop") == [] and calls(outside, "issue comment") == []


@pytest.mark.parametrize("edited, read_as", [
    ("2026-11-28T14:08:01Z", "as this issue's body was last edited at 2026-11-28T14:08:01Z"),
    (None, "as this issue was filed at 2026-11-28T14:00:00Z; its body was never edited"),
])
def test_start_records_on_the_issue_when_the_criteria_were_read(repo, outside, private_list, edited, read_as):
    issue(outside, edited=edited, linked=("15-start",))
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert calls(outside, "issue comment") == ["issue comment 15 --repo https://github.com/owner/name --body-file -"]
    assert (outside / "stdin").read_text() == (
        f"Started by `jalon start` on branch `15-start`. The criteria were read {read_as}.")


def test_start_posts_no_comment_the_list_refuses(repo, outside, private_list):
    issue(outside, linked=(f"15-{NAME}",))
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 1 and "private-name" in done.stderr
    assert calls(outside, "issue develop") == [] and calls(outside, "issue comment") == []


def test_start_makes_no_branch_whose_name_the_list_refuses(repo, outside, private_list):
    # The name is the title lowercased and joined by `-`: it can spell what the title does not.
    private_list.write_text(LIST + "\n[[rules]]\nid = \"private-joined\"\ndescription = \"a joined name\"\n"
                                   "regex = '''amber-otter'''\n")
    issue(outside, title="Amber otter release")
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 1 and "private-joined" in done.stderr
    assert calls(outside, "issue develop") == [] and calls(outside, "issue comment") == []


def test_start_names_each_hook_this_clone_lacks(repo, outside, private_list):
    hook = repo / ".git" / "hooks" / "pre-push"
    hook.write_text("#!/bin/sh\n")
    hook.chmod(0o755)
    (repo / ".git" / "hooks" / "commit-msg").write_text("#!/bin/sh\n")  # present, not executable
    issue(outside)
    done = run("jalon", "start", "15", cwd=repo)
    assert done.returncode == 0, done.stderr
    named = [line for line in done.stderr.splitlines() if line.startswith("jalon: the ")]
    assert named == ["jalon: the pre-commit hook is missing or not executable at .git/hooks/pre-commit",
                     "jalon: the commit-msg hook is missing or not executable at .git/hooks/commit-msg"]


# finish: a merged pull request's branch, deleted here.

FIELDS = "state,headRefName,headRefOid,baseRefName,isCrossRepository"


def merged(outside, repo, state="MERGED", cross=False):
    """Pull request 7 of owner/name, from 7-work into main, squash-merged on the remote: the remote's main gains a
    commit with the branch's tree and loses the branch, pushed by address so that this clone's origin/* refs keep
    the old state until a fetch. The answer has the shape `gh pr view 16 --json ...` printed on 2026-11-28.
    Returns the branch's commit, the remote's main and this clone's main; HEAD is left on 7-work."""
    main = run("git", "rev-parse", "main", cwd=repo).stdout.strip()
    run("git", "switch", "-q", "-c", "7-work", cwd=repo)
    tip = commit(repo, "work.txt", "a clean line\n", "the work")
    assert run("git", "push", "-q", "origin", "7-work", cwd=repo).returncode == 0
    squash = run("git", "commit-tree", "7-work^{tree}", "-p", "main", "-m", "the work (#7)", cwd=repo).stdout.strip()
    url = run("git", "remote", "get-url", "origin", cwd=repo).stdout.strip()
    assert run("git", "push", "-q", url, f"{squash}:refs/heads/main", ":refs/heads/7-work", cwd=repo).returncode == 0
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "pr-view", json.dumps({"baseRefName": "main", "headRefName": "7-work", "headRefOid": tip,
                                           "isCrossRepository": cross, "state": state}, separators=(",", ":")))
    return tip, squash, main


def snapshot(repo):
    """Where HEAD is, and every ref of this clone."""
    return [run("git", *args, cwd=repo).stdout for args in (("symbolic-ref", "-q", "HEAD"), ("rev-parse", "HEAD"),
                                                            ("for-each-ref",))]


def branch(repo, name):
    return run("git", "for-each-ref", "--format=%(objectname)", f"refs/heads/{name}", cwd=repo).stdout.strip()


def read_once(outside):
    assert calls(outside, "") == ["repo view --json url --jq .url",
                                  f"pr view 7 --repo https://github.com/owner/name --json {FIELDS}"]


@pytest.mark.parametrize("start", ["7-work", "main", "other"])
def test_finish_deletes_the_branch_and_brings_the_base_branch_to_the_remotes(repo, outside, start):
    tip, squash, main = merged(outside, repo)
    if start != "7-work":
        run("git", "switch", "-q", *(["-c", start] if start == "other" else [start]), cwd=repo)
    done = run("jalon", "finish", "7", cwd=repo, env={"GH_REPO": "someone/else"})
    assert done.returncode == 0, done.stderr
    on = "other" if start == "other" else "main"
    assert done.stdout == f"pull request 7 merged: deleted branch 7-work (was {tip[:7]}); HEAD is on {on}\n"
    assert branch(repo, "7-work") == "" and run("git", "symbolic-ref", "HEAD", cwd=repo).stdout == f"refs/heads/{on}\n"
    assert branch(repo, "main") == (main if start == "other" else squash)
    assert run("git", "for-each-ref", "refs/remotes/origin/7-work", cwd=repo).stdout == ""  # pruned
    read_once(outside)


def test_finish_from_a_detached_head_says_it_is_on_no_branch(repo, outside):
    tip, _, main = merged(outside, repo)
    run("git", "switch", "-q", "--detach", "main", cwd=repo)
    done = run("jalon", "finish", "7", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert done.stdout == f"pull request 7 merged: deleted branch 7-work (was {tip[:7]}); HEAD is on no branch\n"
    assert branch(repo, "7-work") == "" and run("git", "rev-parse", "HEAD", cwd=repo).stdout.strip() == main


@pytest.mark.parametrize("pr_state, cross, said", [
    ("MERGED", False, None),
    ("OPEN", False, "pull request 7 is open, not merged: nothing is changed"),
    ("CLOSED", False, "pull request 7 is closed, not merged: nothing is changed"),
    ("MERGED", True, "pull request 7's head is in another repository: nothing is changed"),
])
def test_finish_refuses_a_pull_request_that_is_not_merged_or_whose_head_is_elsewhere(repo, outside, pr_state, cross,
                                                                                      said):
    merged(outside, repo, state=pr_state, cross=cross)
    before = snapshot(repo)
    done = run("jalon", "finish", "7", cwd=repo)
    read_once(outside)
    if said is None:
        assert done.returncode == 0 and branch(repo, "7-work") == "", done.stderr
        return
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
    assert snapshot(repo) == before


@pytest.mark.parametrize("case", ["same", "missing", "tag only", "tag of the full name", "ahead", "behind", "changed",
                                  "untracked", "untracked on main"])
def test_finish_refuses_a_branch_that_is_not_the_merged_head_or_holds_changes(repo, outside, case):
    tip, _, _ = merged(outside, repo)
    if case in ("missing", "tag only", "tag of the full name"):
        run("git", "switch", "-q", "main", cwd=repo)
        run("git", "branch", "-q", "-D", "7-work", cwd=repo)
        if case != "missing":  # git rev-parse would read either tag as refs/heads/7-work
            run("git", "tag", "7-work" if case == "tag only" else "refs/heads/7-work", tip, cwd=repo)
    if case == "ahead":
        commit(repo, "more.txt", "a clean line\n", "more work")
    if case == "behind":
        run("git", "reset", "-q", "--hard", "HEAD~1", cwd=repo)
    if case == "changed":
        (repo / "work.txt").write_text("a changed line\n")
    if case == "untracked on main":
        run("git", "switch", "-q", "main", cwd=repo)
    if case.startswith("untracked"):
        (repo / "new.txt").write_text("a clean line\n")
    here = branch(repo, "7-work")
    before = snapshot(repo)
    done = run("jalon", "finish", "7", cwd=repo)
    read_once(outside)
    if case in ("same", "untracked on main"):
        assert done.returncode == 0 and branch(repo, "7-work") == "", done.stderr
        return
    said = {"missing": "this clone has no branch 7-work", "tag only": "this clone has no branch 7-work",
            "tag of the full name": "this clone has no branch 7-work",
            "ahead": f"branch 7-work is at {here}, not at pull request 7's head {tip}",
            "behind": f"branch 7-work is at {here}, not at pull request 7's head {tip}",
            "changed": "git status shows changes on branch 7-work",
            "untracked": "git status shows changes on branch 7-work"}[case]
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}: nothing is changed\n")
    assert snapshot(repo) == before


def test_finish_stops_where_the_base_branch_cannot_fast_forward(repo, outside):
    tip, _, _ = merged(outside, repo)
    run("git", "switch", "-q", "main", cwd=repo)
    local = commit(repo, "local.txt", "a clean line\n", "a commit the remote lacks")
    done = run("jalon", "finish", "7", cwd=repo)
    assert done.returncode == 1 and done.stderr.startswith("jalon: refused: git merge --ff-only refs/remotes/origin/main:")
    assert branch(repo, "7-work") == tip and branch(repo, "main") == local
    read_once(outside)


def test_finish_stops_where_another_worktree_has_the_branch_checked_out(repo, outside, tmp_path):
    tip, squash, _ = merged(outside, repo)
    run("git", "switch", "-q", "main", cwd=repo)
    assert run("git", "worktree", "add", "-q", tmp_path / "other", "7-work", cwd=repo).returncode == 0
    done = run("jalon", "finish", "7", cwd=repo)
    assert done.returncode == 1 and done.stderr.startswith("jalon: refused: git branch -D 7-work:")
    assert "used by worktree" in done.stderr
    assert branch(repo, "7-work") == tip and branch(repo, "main") == squash
    read_once(outside)


# finish: the answers to the first read of its pull request.

def test_finish_keeps_a_branch_the_fetch_itself_moved(repo, outside):
    tip, _, _ = merged(outside, repo)
    run("git", "switch", "-q", "-c", "other", cwd=repo)
    moved = commit(repo, "more.txt", "a clean line\n", "work no pull request merged")
    url = run("git", "remote", "get-url", "origin", cwd=repo).stdout.strip()
    assert run("git", "push", "-q", url, f"{moved}:refs/heads/continued", cwd=repo).returncode == 0
    run("git", "config", "--add", "remote.origin.fetch", "+refs/heads/continued:refs/heads/7-work", cwd=repo)
    done = run("jalon", "finish", "7", cwd=repo)
    assert done.returncode == 1 and done.stdout == "", done.stdout
    assert done.stderr == (f"jalon: refused: branch 7-work moved from {tip} to {moved} while git fetched: "
                           "it is kept\n")
    assert branch(repo, "7-work") == moved
    read_once(outside)


def test_finish_refusing_uncommitted_changes_leaves_the_index_as_it_was(repo, outside):
    merged(outside, repo)
    (repo / "work.txt").write_text("a changed line\n")
    os.utime(repo / "first.txt", (1, 1))  # same content, another time: a plain git status would refresh the index
    index = (repo / ".git" / "index").read_bytes()
    done = run("jalon", "finish", "7", cwd=repo)
    assert done.returncode == 1 and "git status shows changes on branch 7-work" in done.stderr
    assert (repo / ".git" / "index").read_bytes() == index


# land: a pull request's head pushed to its base branch, then finished here.

LANDING = "state,headRefOid,baseRefName"
CONTEXTS = ("jalon/tests", "jalon/title", "jalon/review")


def status_of(context, state, minute, number):
    """One status of a commit, in the shape `gh api repos/picosam/jalon/commits/<sha>/statuses` printed on
    2026-12-20, cut to what is read and a little more: its time is minutes after 10:00 that day."""
    return {"id": number, "context": context, "state": state, "description": f"{context}: {state}",
            "target_url": None, "created_at": f"2026-12-20T10:{minute:02d}:00Z",
            "updated_at": f"2026-12-20T10:{minute:02d}:00Z"}


def given_statuses(outside, head, *pages, code=0):
    """GitHub's answer to the read of `head`'s statuses through `--paginate --slurp`: a list of its pages."""
    answered(outside, f"/commits/{head}/statuses", list(pages), code)


def reading(head):
    """The read of `head`'s statuses, cut as `asked` cuts it."""
    return f"api repos/owner/name/commits/{head}/statuses"


def landing(outside, repo, state="OPEN"):
    """Pull request 7 of owner/name, from 7-work into main, at 7-work's commit, which is pushed: one commit on main,
    made here unless the test made the branch. The answers, one for each list of fields read, as GitHub gives them,
    have the shape `gh pr view 41 --json` printed on 2026-11-30; those GitHub gives once the head is on main are
    kept for `github`. Returns the head."""
    if branch(repo, "7-work") == "":
        run("git", "switch", "-q", "-c", "7-work", cwd=repo)
        commit(repo, "work.txt", "a clean line\n", "the work")
    head = branch(repo, "7-work")
    assert run("git", "push", "-q", "origin", "7-work", cwd=repo).returncode == 0
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    full = {"baseRefName": "main", "headRefName": "7-work", "headRefOid": head, "isCrossRepository": False}
    for fields in (LANDING, FIELDS):
        for now, key in ((state, "out"), ("MERGED", "merged")):
            shape = {name: value for name, value in {**full, "state": now}.items() if name in fields.split(",")}
            (outside / f"pr-view--json-{fields}.{key}").write_text(json.dumps(shape, separators=(",", ":")))
    given_statuses(outside, head, [status_of(context, "success", 1, number) for number, context in enumerate(CONTEXTS, 1)])
    return head


def github(outside, repo):
    """What GitHub does once the head is on main, at once here: the remote's post-receive hook runs a script that
    makes the pull request show merged and deletes its branch. GitHub took up to five seconds when measured."""
    remote = repo.parent / "remote.git"
    script = outside / "merge"
    script.write_text(f'#!/bin/sh\nfor f in "{outside}"/pr-view--json-*.merged; do cp "$f" "${{f%.merged}}.out"; done\n'
                      f'git --git-dir="{remote}" update-ref -d refs/heads/7-work\n')
    script.chmod(0o755)
    hook = remote / "hooks" / "post-receive"
    hook.write_text(f'#!/bin/sh\nexec "{script}"\n')
    hook.chmod(0o755)


def asked(outside):
    """The stand-in gh's calls, each cut to its subcommand."""
    return [" ".join(line.split()[:2]) for line in calls(outside, "")]


def landed(head):
    return f"landed {head} on main; pull request 7 landed: deleted branch 7-work (was {head[:7]}); HEAD is on main\n"


@pytest.mark.parametrize("state", ["MERGED", "CLOSED"])
def test_land_refuses_a_pull_request_that_is_not_open(repo, outside, private_list, state):
    landing(outside, repo, state=state)
    before = snapshot(repo), remote_tip(repo)
    done = run("jalon", "land", "7", cwd=repo, env={"GH_REPO": "someone/else"})
    said = f"pull request 7 is {state.lower()}, not open: nothing is pushed"
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
    assert (snapshot(repo), remote_tip(repo)) == before
    assert calls(outside, "") == ["repo view --json url --jq .url",
                                  f"pr view 7 --repo https://github.com/owner/name --json {LANDING}"]


@pytest.mark.parametrize("case", ["one commit", "two commits", "main moved", "main merged in"])
def test_land_pushes_a_head_only_where_it_is_one_commit_on_the_base_branch_at_origin(repo, outside, private_list,
                                                                                     case):
    landing(outside, repo)
    if case == "two commits":  # a branch not squashed, or one built on another pull request's branch
        commit(repo, "more.txt", "a clean line\n", "more work")
    if case.startswith("main"):  # another landing, pushed by address: origin/main here is older until a fetch
        moved = run("git", "commit-tree", "main^{tree}", "-p", "main", "-m", "another change", cwd=repo).stdout.strip()
        url = run("git", "remote", "get-url", "origin", cwd=repo).stdout.strip()
        assert run("git", "push", "-q", url, f"{moved}:refs/heads/main", cwd=repo).returncode == 0
    if case == "main merged in":  # a head of two parents
        run("git", "fetch", "-q", "origin", cwd=repo)
        assert run("git", "merge", "-q", "--no-edit", "refs/remotes/origin/main", cwd=repo).returncode == 0
    head = landing(outside, repo)
    github(outside, repo)
    tip = remote_tip(repo)[0]
    done = run("jalon", "land", "7", cwd=repo)
    if case == "one commit":
        assert (done.returncode, done.stdout) == (0, landed(head)), done.stderr
        assert remote_tip(repo) == [head] and branch(repo, "main") == head and branch(repo, "7-work") == ""
        assert asked(outside) == ["repo view", "pr view", reading(head), "api repos/owner/name", "repo view", "pr view"]
        return
    said = (f"pull request 7's head {head} is not one commit on {tip}, main at origin: rebase the branch on it as one "
            "commit and test again; nothing is pushed")
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
    assert remote_tip(repo) == [tip] and branch(repo, "7-work") == head
    assert asked(outside) == ["repo view", "pr view"]
    if case == "main moved":  # the words followed: the branch's one commit put on main's new commit, then landed
        assert run("git", "rebase", "-q", tip, cwd=repo).returncode == 0
        assert run("git", "push", "-q", "--force", "origin", "7-work", cwd=repo).returncode == 0
        rebased = landing(outside, repo)
        assert run("jalon", "land", "7", cwd=repo).returncode == 0 and remote_tip(repo) == [rebased] != [head]


def test_land_tidies_the_clone_at_once_while_github_still_shows_the_pull_request_open(repo, outside, private_list):
    head = landing(outside, repo)  # no `github`: the pull request stays open on the stand-in
    done = run("jalon", "land", "7", cwd=repo)
    assert (done.returncode, done.stdout) == (0, landed(head)), done.stderr
    assert remote_tip(repo) == [head] and branch(repo, "main") == head and branch(repo, "7-work") == ""
    assert remote_tip(repo, "refs/heads/7-work") == [head]  # GitHub has not deleted it, so origin's copy is kept
    assert run("git", "rev-parse", "refs/remotes/origin/7-work", cwd=repo).stdout.strip() == head
    assert asked(outside) == ["repo view", "pr view", reading(head), "api repos/owner/name", "repo view", "pr view"]


def test_land_runs_no_finish_where_the_push_is_refused(repo, outside, private_list):
    head = landing(outside, repo)
    github(outside, repo)
    hook = repo.parent / "remote.git" / "hooks" / "pre-receive"
    hook.write_text("#!/bin/sh\necho 'a rule of the remote refuses this push' >&2\nexit 1\n")
    hook.chmod(0o755)
    tip = remote_tip(repo)
    done = run("jalon", "land", "7", cwd=repo)
    said = done.stderr.splitlines()
    assert (done.returncode, done.stdout) == (1, "")
    assert said[-1] == f"jalon: refused: the push of {head} to main was refused: nothing is landed"
    assert any("a rule of the remote refuses this push" in line for line in said[:-1])  # git's own words first
    assert remote_tip(repo) == tip and branch(repo, "7-work") == head
    assert asked(outside) == ["repo view", "pr view", reading(head), "api repos/owner/name"]  # the push's read; no finish


def test_land_says_the_head_landed_where_jalon_finish_refuses(repo, outside, private_list):
    head = landing(outside, repo)
    github(outside, repo)
    run("git", "reset", "-q", "--hard", "HEAD~1", cwd=repo)  # the branch was squashed and pushed from elsewhere
    old = branch(repo, "7-work")
    done = run("jalon", "land", "7", cwd=repo)
    assert (done.returncode, done.stdout) == (3, "")
    assert done.stderr.splitlines()[-1] == (f"jalon: landed {head} on main; the clone is not tidied: branch 7-work is "
                                            f"at {old}, not at pull request 7's head {head}: nothing is changed; once "
                                            "the cause is gone, run jalon finish 7")
    assert remote_tip(repo) == [head] and branch(repo, "7-work") == old
    assert asked(outside) == ["repo view", "pr view", reading(head), "api repos/owner/name", "repo view", "pr view"]


def checkout(at):
    """What a checkout holds: where its HEAD is, the commit, and what differs from it."""
    return [run("git", *args, cwd=at).stdout for args in (("symbolic-ref", "-q", "HEAD"), ("rev-parse", "HEAD"),
                                                          ("status", "--porcelain"))]


@pytest.mark.parametrize("held", ["the base branch", "the pull request's branch"])
def test_land_exits_3_where_another_checkout_holds_a_branch_and_finish_then_tidies(repo, outside, private_list,
                                                                                  tmp_path, held):
    head = landing(outside, repo)
    github(outside, repo)
    other = tmp_path / "other"
    assert run("git", "switch", "-q", "main", cwd=repo).returncode == 0
    assert run("git", "worktree", "add", "-q", other, "7-work", cwd=repo).returncode == 0
    here, there = (other, repo) if held == "the base branch" else (repo, other)
    unfinished = there / "unfinished.txt"
    unfinished.write_text("not committed\n")
    before = checkout(there)
    done = run("jalon", "land", "7", cwd=here)
    assert (done.returncode, done.stdout) == (3, "")
    refused = "git switch main:" if held == "the base branch" else "git branch -D 7-work:"
    said = done.stderr[done.stderr.index("jalon: landed "):]
    assert said.startswith(f"jalon: landed {head} on main; the clone is not tidied: {refused}")
    assert "used by worktree" in said and said.endswith("; once the cause is gone, run jalon finish 7\n")
    assert remote_tip(repo) == [head] and branch(repo, "7-work") == head
    assert checkout(there) == before and unfinished.read_text() == "not committed\n"
    # The README's two steps: free the branch where it is checked out, then finish where the landing was run.
    assert run("git", "switch", "-q", "--detach", cwd=other).returncode == 0
    finished = run("jalon", "finish", "7", cwd=here)
    assert finished.returncode == 0, finished.stderr
    assert branch(repo, "7-work") == "" and unfinished.read_text() == "not committed\n"


def test_land_says_on_one_line_why_the_clone_is_not_tidied_where_git_says_it_on_several(repo, outside, private_list):
    head = landing(outside, repo)
    assert run("git", "switch", "-q", "main", cwd=repo).returncode == 0
    (repo / "work.txt").write_text("not committed\n")  # the head brings a file of that name
    done = run("jalon", "land", "7", cwd=repo)
    assert (done.returncode, done.stdout) == (3, "")
    said = done.stderr.splitlines()[-1]
    assert said.startswith(f"jalon: landed {head} on main; the clone is not tidied: git merge --ff-only ")
    assert "untracked working tree files would be overwritten" in said
    assert said.endswith("; once the cause is gone, run jalon finish 7")
    assert remote_tip(repo) == [head] and (repo / "work.txt").read_text() == "not committed\n"



def test_land_keeps_a_branch_at_a_newer_commit_than_the_one_it_pushed(repo, outside, private_list):
    head = landing(outside, repo)
    newer = commit(repo, "more.txt", "a clean line\n", "more work, pushed while the head landed")
    assert run("git", "push", "-q", "origin", "7-work", cwd=repo).returncode == 0
    finishing = outside / f"pr-view--json-{FIELDS}.out"  # GitHub's second answer gives the newer head
    finishing.write_text(finishing.read_text().replace(head, newer))
    done = run("jalon", "land", "7", cwd=repo)
    assert (done.returncode, done.stdout) == (3, "")
    assert done.stderr.splitlines()[-1] == (f"jalon: landed {head} on main; the clone is not tidied: branch 7-work is "
                                            f"at {newer}, not at pull request 7's head {head}: nothing is changed; once "
                                            "the cause is gone, run jalon finish 7")
    assert remote_tip(repo) == [head] and branch(repo, "7-work") == newer


@pytest.mark.parametrize("given", ["the head", "another commit"])
def test_land_with_head_pushes_only_that_commit(repo, outside, private_list, given):
    # A push to the branch after the maintainer's word moves the head: what lands is the commit he saw, or nothing.
    seen = landing(outside, repo)
    if given == "another commit":  # the branch's one commit replaced, still one commit on main
        run("git", "commit", "-q", "--amend", "-m", "the work, changed after the word", cwd=repo)
        assert run("git", "push", "-q", "--force", "origin", "7-work", cwd=repo).returncode == 0
    head = landing(outside, repo)
    github(outside, repo)
    tip = remote_tip(repo)
    done = run("jalon", "land", "7", "--head", seen, cwd=repo)
    if given == "the head":
        assert (done.returncode, done.stdout) == (0, landed(seen)), done.stderr
        assert remote_tip(repo) == [seen]
    else:
        said = f"pull request 7's head is {head}, not {seen}: nothing is pushed"
        assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
        assert remote_tip(repo) == tip and branch(repo, "7-work") == head != seen
        assert asked(outside) == ["repo view", "pr view"]


def judged(tests="success", title="success", review="success", minute=1):
    return [status_of(context, state, minute, number) for number, (context, state)
            in enumerate(zip(CONTEXTS, (tests, title, review)), 1) if state is not None]


# Pages as GitHub gives them, the newest first; the order within a page is never what decides.
JUDGED = {
    "three at success": ([judged()], None),
    "one missing": ([judged(review=None)], "jalon/review none"),
    "one at failure": ([judged(tests="failure")], "jalon/tests failure"),
    "one at pending": ([judged(title="pending")], "jalon/title pending"),
    "one at error, two missing": ([judged(title=None, review="error", tests=None)],
                                  "jalon/tests none, jalon/title none, jalon/review error"),
    "none at all": ([], "jalon/tests none, jalon/title none, jalon/review none"),
    "another context at failure": ([[status_of("ci/build", "failure", 2, 9)] + judged()], None),
    "an older failure under a newer success": ([judged(minute=5) + judged(tests="failure")], None),
    "an older success under a newer failure": ([judged(tests="failure", minute=5) + judged()], "jalon/tests failure"),
    "a newer success listed after an older failure": ([judged(tests="failure") + judged(minute=5)], None),
    "one time, the greater id at success": ([[status_of("jalon/tests", "success", 1, 8)] + judged(tests="failure")], None),
    "one time, the greater id at failure": ([[status_of("jalon/tests", "failure", 1, 8)] + judged()],
                                            "jalon/tests failure"),
    "two pages": ([judged(tests=None)[:1], judged(tests=None)[1:] + judged(title=None, review=None)], None),
    "two pages, the failure on the second": ([judged(tests=None), [status_of("jalon/tests", "failure", 1, 9)]],
                                             "jalon/tests failure"),
    "two pages, an older failure on the second": ([judged(minute=5), judged(tests="failure")], None),
}


@pytest.mark.parametrize("case", list(JUDGED))
def test_land_lands_only_where_the_newest_of_each_of_the_three_statuses_is_success(repo, outside, private_list, case):
    pages, missed = JUDGED[case]
    head = landing(outside, repo)
    github(outside, repo)
    given_statuses(outside, head, *pages)
    tip = remote_tip(repo)
    done = run("jalon", "land", "7", cwd=repo)
    assert calls(outside, "api repos/owner/name/") == [f"{reading(head)} --hostname github.com --paginate --slurp"]
    if missed is None:
        assert (done.returncode, done.stdout) == (0, landed(head)), done.stderr
        assert remote_tip(repo) == [head] != tip
        assert asked(outside) == ["repo view", "pr view", reading(head), "api repos/owner/name", "repo view", "pr view"]
        return
    said = (f"pull request 7's head {head} lands only with the newest of jalon/tests, jalon/title, jalon/review at "
            f"success, and has {missed}: nothing is pushed")
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
    assert remote_tip(repo) == tip and branch(repo, "7-work") == head and branch(repo, "main") != head
    assert asked(outside) == ["repo view", "pr view", reading(head)]  # no push: its visibility read never came


def test_land_refuses_where_github_refuses_the_read_of_the_statuses(repo, outside, private_list):
    head = landing(outside, repo)
    github(outside, repo)
    refused = "HTTP 404: Not Found (https://api.github.com/repos/owner/name/commits/x/statuses)"
    answered(outside, f"/commits/{head}/statuses", refused, 1)
    tip = remote_tip(repo)
    done = run("jalon", "land", "7", cwd=repo)
    said = (f"the statuses of pull request 7's head {head} were not read: gh {reading(head)}: {refused}; nothing is "
            "pushed")
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
    assert remote_tip(repo) == tip and branch(repo, "7-work") == head
    assert asked(outside) == ["repo view", "pr view", reading(head)]  # one read: GitHub's answer is not asked again
    given_statuses(outside, head, judged())  # the same landing, the read answered
    done = run("jalon", "land", "7", cwd=repo)
    assert (done.returncode, done.stdout) == (0, landed(head)), done.stderr
    assert remote_tip(repo) == [head]


def test_land_with_no_statuses_reads_none_and_lands_as_before(repo, outside, private_list):
    head = landing(outside, repo)
    github(outside, repo)
    given_statuses(outside, head, judged(tests="failure"))
    tip = remote_tip(repo)
    done = run("jalon", "land", "7", cwd=repo)  # the control: read, the same head refuses
    assert done.returncode == 1 and "has jalon/tests failure: nothing is pushed" in done.stderr
    assert remote_tip(repo) == tip
    (outside / "calls").write_text("")
    done = run("jalon", "land", "7", "--no-statuses", cwd=repo)
    assert (done.returncode, done.stdout) == (0, landed(head)), done.stderr
    said = [line for line in done.stderr.splitlines() if line.startswith("jalon: ")]  # git's push lines besides
    assert said == [f"jalon: the three statuses of {head} were not read: --no-statuses"]
    assert remote_tip(repo) == [head] and branch(repo, "7-work") == ""
    assert calls(outside, "api repos/owner/name/") == []
    assert asked(outside) == ["repo view", "pr view", "api repos/owner/name", "repo view", "pr view"]


@pytest.mark.parametrize("case", ["--head another commit", "two commits"])
def test_land_with_no_statuses_still_refuses_what_it_refused_before(repo, outside, private_list, case):
    head = landing(outside, repo)
    if case == "two commits":
        head = commit(repo, "more.txt", "a clean line\n", "more work")
        landing(outside, repo)
    tip = remote_tip(repo)
    given = ["--head", tip[0]] if case.startswith("--head") else []
    done = run("jalon", "land", "7", "--no-statuses", *given, cwd=repo)
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr.startswith("jalon: refused: pull request 7's head ") and "nothing is pushed" in done.stderr
    assert "were not read" not in done.stderr  # the line comes where the read would, after these refusals
    assert remote_tip(repo) == tip and branch(repo, "7-work") == head
    assert asked(outside) == ["repo view", "pr view"]

# review: one review of a pull request, run here with a stand-in codex; on a verdict its record is posted.

WARNING = {"type": "item.completed", "item": {"id": "item_0", "type": "error", "message": "a configuration warning"}}
FINISHED = [{"type": "thread.started", "thread_id": "t"}, WARNING, {"type": "turn.started"},
            {"type": "item.completed", "item": {"id": "item_1", "type": "agent_message", "text": "the report"}},
            {"type": "turn.completed", "usage": {"input_tokens": 649983, "cached_input_tokens": 579712,
                                                 "cache_write_input_tokens": 0, "output_tokens": 9459,
                                                 "reasoning_output_tokens": 3586}}]
FLAGGED = "This content was flagged for possible cybersecurity risk."
CUT = [{"type": "thread.started", "thread_id": "t"}, WARNING, {"type": "turn.started"},
       {"type": "error", "message": FLAGGED}, {"type": "turn.failed", "error": {"message": FLAGGED}}]
READ = "title,body,comments,parent"


def events(each):
    return "".join(json.dumps(event) + "\n" for event in each)


@pytest.fixture
def opened(repo, outside, reviewer):
    """Pull request 23 of the remote, from 23-work into main, closing issue 7, whose parent is issue 1, in the
    shapes `gh pr view` and `gh issue view` printed on 2026-11-29. Returns the head commit, main and the address."""
    main = run("git", "rev-parse", "main", cwd=repo).stdout.strip()
    run("git", "switch", "-q", "-c", "23-work", cwd=repo)
    tip = commit(repo, "work.txt", "a clean line\n", "the work")
    assert run("git", "push", "-q", "origin", "23-work", cwd=repo).returncode == 0
    address = run("git", "remote", "get-url", "origin", cwd=repo).stdout.strip()
    answer(outside, "repo-url", address + "\n")
    answer(outside, "pr-view", json.dumps({"title": "change: the work", "body": "Closes #7.\n\nWhat changed, and why.",
                                           "headRefOid": tip, "closingIssuesReferences": [
                                               {"number": 7, "url": f"{address}/issues/7"}],
                                           "comments": [{"author": {"login": "someone"}, "authorAssociation": "OWNER",
                                                         "body": "Tested.", "createdAt": "2026-11-29T11:00:00Z",
                                                         "isMinimized": False, "url": f"{address}/pull/23"}]}))
    answer(outside, "issue-view-7", json.dumps({
        "title": "Do the work", "body": "## Done when\n\n- `true` exits 0.",
        "comments": [{"author": {"login": "someone"}, "createdAt": "2026-11-29T10:00:00Z", "body": "Started."}],
        "parent": {"number": 1, "url": f"{address}/issues/1"}}))
    answer(outside, "issue-view-1", json.dumps({"title": "The whole", "body": "All of it.", "comments": [],
                                                "parent": None}))
    return tip, main, address


def folder_of(tmp_path):
    [folder] = (tmp_path / "tmp").iterdir()
    return folder


def test_review_runs_one_read_in_a_clone_at_the_head_prints_its_verdict_and_posts_its_record(
        repo, outside, reviewer, opened, tmp_path, private_list):
    tip, main, address = opened
    report = "## Done when\r\n\n- met.\n\nVERDICT: clean to advance\n"
    (reviewer / "report").write_bytes(report.encode())  # one line break as CRLF: the record keeps it
    (reviewer / "events").write_text(events(FINISHED))
    done = run("jalon", "review", "23", "--model", "a-model", "--effort", "high", cwd=repo,
               env={"GH_REPO": "someone/else"})
    assert done.returncode == 0, done.stderr
    folder = folder_of(tmp_path)
    assert done.stdout == report.replace("\r\n", "\n")  # this test reads the output as text
    assert re.fullmatch(rf"jalon: VERDICT: clean to advance from a-model at high in \d+ s; tokens: 649983 input, "
                        rf"579712 cached, 9459 output; kept in {re.escape(str(folder))}\n", done.stderr), done.stderr
    assert (reviewer / "args").read_text().splitlines() == [
        "exec", "-m", "a-model", "-c", "model_reasoning_effort=high", "-s", "workspace-write", "-C",
        str(folder / "clone"), "--json", "-o", str(folder / "report.md"), "-"]
    words = (folder / "words.md").read_text()
    assert (reviewer / "stdin").read_text() == words
    assert f"the change is `git diff {main} {tip}`" in words and "`git show origin/main:AGENTS.md`" in words
    assert "issue 7" in words and "`ISSUE-7.md`, `ISSUE-1.md`, `PR-23.md`" in words
    assert run("git", "rev-parse", "HEAD", cwd=folder / "clone").stdout.strip() == tip
    assert sorted(path.name for path in (folder / "beside").iterdir()) == ["ISSUE-1.md", "ISSUE-7.md", "PR-23.md"]
    assert (folder / "beside" / "ISSUE-7.md").read_text() == (
        "# Do the work\n\n## Done when\n\n- `true` exits 0.\n\n## Comment by someone, 2026-11-29T10:00:00Z\n\n"
        "Started.\n")
    assert (folder / "beside" / "ISSUE-1.md").read_text() == "# The whole\n\nAll of it.\n"
    assert (folder / "beside" / "PR-23.md").read_text() == (
        "# change: the work\n\nCloses #7.\n\nWhat changed, and why.\n\n## Comment by someone, 2026-11-29T11:00:00Z\n\n"
        "Tested.\n")
    assert (folder / "events.jsonl").read_text() == events(FINISHED)
    # The round's record, whole: the wall time, a whole number, is the one part a run does not fix.
    assert re.sub(r'"wall_seconds": \d+,', '"wall_seconds": N,', (folder / "record.md").read_bytes().decode()) == (
        f"One review of this pull request at `{tip}`, by `a-model` at `high`, run by `jalon review`. The reviewer's "
        f"report, as written:\n\n{report}\n\n```json\n"
        f'{{"jalon": "review", "pull_request": 23, "head": "{tip}", "reviewer": "codex", "model": "a-model", '
        '"effort": "high", "verdict": "clean to advance", "wall_seconds": N, '
        '"tokens": {"input": 649983, "cached_input": 579712, "output": 9459}}\n```\n')
    assert calls(outside, "") == [  # reads of this checkout's repository, GH_REPO left out, then the one post
        "repo view --json url --jq .url",
        f"pr view 23 --repo {address} --json title,body,headRefOid,closingIssuesReferences,comments",
        f"issue view 7 --repo {address} --json {READ}", f"issue view 1 --repo {address} --json {READ}",
        "api repos/owner/name --hostname github.com --jq .visibility GH_REPO=someone/else",  # named: GH_REPO is not read
        f"pr comment 23 --repo {address} --body-file {folder / 'record.md'}"]  # the file the folder keeps, itself


VERDICT = "## Done when\n\n- met.\n\nVERDICT: clean to advance\n"


def test_review_does_not_post_a_record_the_list_refuses(repo, outside, reviewer, opened, tmp_path, private_list):
    report = VERDICT.replace("met.", f"met, as {NAME} said.")
    (reviewer / "report").write_text(report)
    (reviewer / "events").write_text(events(FINISHED))
    done = run("jalon", "review", "23", "--model", "a-model", "--effort", "high", cwd=repo)
    folder = folder_of(tmp_path)
    assert done.returncode == 1 and done.stdout == report and calls(outside, "pr comment") == []
    verdict, refusal = done.stderr.split("\n", 1)  # the verdict line first, then the refusal
    assert verdict.startswith("jalon: VERDICT: clean to advance from a-model at high in ")
    assert refusal.startswith(f"jalon: refused: the record is not posted, and stays in {folder}:\n")
    assert "private-name" in refusal
    record = (folder / "record.md").read_text()
    assert record.startswith("One review of this pull request at ") and f"as written:\n\n{report}\n\n```json\n" in record


def test_review_on_a_private_repository_posts_the_record_with_no_list_on_the_machine(repo, outside, reviewer, opened,
                                                                                     tmp_path):
    answer(outside, "repo-visibility", "private\n")
    (reviewer / "report").write_text(VERDICT)
    (reviewer / "events").write_text(events(FINISHED))
    done = run("jalon", "review", "23", "--model", "a-model", "--effort", "high", cwd=repo)  # no list: none is read
    assert done.returncode == 0, done.stderr
    assert calls(outside, "pr comment") == [
        f"pr comment 23 --repo {opened[2]} --body-file {folder_of(tmp_path) / 'record.md'}"]


@pytest.mark.parametrize("case", ["cut", "no verdict line", "a blank line after the verdict"])
def test_review_without_a_verdict_exits_1_and_says_why(repo, outside, reviewer, opened, tmp_path, case):
    if case == "cut":  # the shape of the two runs the reviewer's service cut: exit 1, an empty report
        (reviewer / "events").write_text(events(CUT))
        (reviewer / "exit").write_text("1")
        said, printed = FLAGGED, ""
    else:  # every real report ends on its verdict line itself
        printed = "## Done when\n\n- met.\n" + ("\nVERDICT: clean to advance\n\n" if case.startswith("a blank") else "")
        (reviewer / "report").write_text(printed)
        (reviewer / "events").write_text(events(FINISHED))
        said = "codex exited 0, and the report ends with no verdict line"
    done = run("jalon", "review", "23", "--model", "a-model", "--effort", "high", cwd=repo)
    assert done.returncode == 1 and done.stdout == printed
    assert done.stderr == f"jalon: no verdict: {said}; kept in {folder_of(tmp_path)}\n"
    assert not (folder_of(tmp_path) / "record.md").exists()
    assert all(call.startswith(("repo view", "pr view", "issue view")) for call in calls(outside, ""))  # no post


@pytest.mark.parametrize("case", ["closes none", "closes two", "no codex"])
def test_review_refuses_before_any_folder_or_reviewer(repo, outside, reviewer, opened, tmp_path, case):
    tip, _, address = opened
    env = {}
    if case == "no codex":
        (tmp_path / "bin" / "codex").unlink()
        env["PATH"] = str(tmp_path / "bin")  # no codex of the machine's either
        said = "codex is not on PATH"
    else:
        closes = [] if case == "closes none" else [{"number": 7, "url": f"{address}/issues/7"},
                                                  {"number": 8, "url": f"{address}/issues/8"}]
        answer(outside, "pr-view", json.dumps({"title": "change: the work", "body": "", "headRefOid": tip,
                                               "closingIssuesReferences": closes}))
        said = f'pull request 23 closes {len(closes)} issues on GitHub: a review judges the "Done when" lines of one'
    done = run("jalon", "review", "23", "--model", "a-model", "--effort", "high", cwd=repo, env=env)
    assert done.returncode == 1 and done.stderr == f"jalon: refused: {said}\n"
    assert not (reviewer / "args").exists() and list((tmp_path / "tmp").iterdir()) == []
    assert all(call.startswith(("repo view", "pr view", "issue view")) for call in calls(outside, ""))


# review --reply: the author's one reply on a finding, answered in the last review's own thread.

FINDINGS = ("## Findings\n\n1. `work.txt:1` is not what the issue asks.\n\n   Shown by `cat work.txt`.\n\n"
            "2. `first.txt:1` is a note.\n\nVERDICT: changes requested\n")
ANSWER = "1. stands: `cat work.txt` still prints it.\n\nVERDICT: changes requested\n"
LEFT = ("Each finding replied to here has had its one reply: one that the answer says stands is left to the "
        "maintainer, and jalon posts nothing more for it.")


@pytest.fixture
def reviewed(repo, outside, reviewer, opened, tmp_path):
    """Pull request 23, private, after one review that found two things; the stand-in now answers ANSWER. Returns
    the review's folder."""
    answer(outside, "repo-visibility", "private\n")
    (reviewer / "report").write_text(FINDINGS)
    (reviewer / "events").write_text(events(FINISHED))
    assert run("jalon", "review", "23", "--model", "a-model", "--effort", "high", cwd=repo).returncode == 0
    (reviewer / "args").unlink()
    (reviewer / "report").write_text(ANSWER)
    (outside / "calls").write_text("")
    return folder_of(tmp_path)


def replying(tmp_path, *passages):
    path = tmp_path / "reply.md"
    path.write_text("".join(f"## {passage}\n\nThe author's argument, with `true` and its output.\n\n"
                            for passage in passages))
    return path


def test_review_reply_answers_in_the_last_review_s_thread_and_posts_the_reply_and_the_answer(
        repo, outside, reviewer, opened, reviewed, tmp_path):
    tip, _, address = opened
    reply = replying(tmp_path, "`work.txt:1` is not what")
    rewritten = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "url.file:///elsewhere/.insteadOf",
                 "GIT_CONFIG_VALUE_0": "git@github.com:"}  # git remote get-url would print another address
    done = run("jalon", "review", "23", "--reply", reply, cwd=repo, env=rewritten)
    assert done.returncode == 0, done.stderr
    [place] = reviewed.glob("reply-*")
    assert place.name.startswith("reply-1-") and done.stdout == ANSWER
    assert done.stderr.startswith("jalon: VERDICT: changes requested from a-model at high in ")
    assert (reviewer / "args").read_text().splitlines() == [
        "exec", "-m", "a-model", "-c", "model_reasoning_effort=high", "-s", "workspace-write", "-C",
        str(reviewed / "clone"), "--json", "-o", str(place / "answer.md"), "resume", "t", "-"]
    words = (place / "words.md").read_text()
    assert (reviewer / "stdin").read_text() == words
    assert words.endswith(f"The author's reply, as written:\n\n{reply.read_text()}")
    assert (place / "reply.md").read_text() == reply.read_text()
    assert re.sub(r'"wall_seconds": \d+,', '"wall_seconds": N,', (place / "record.md").read_text()) == (
        f"A reply to the last review of this pull request at `{tip}`, answered in that review's thread by `a-model` "
        f"at `high`, run by `jalon review --reply`. The author's reply, as written:\n\n{reply.read_text()}\n\n"
        f"The reviewer's answer, as written:\n\n{ANSWER}\n\n{LEFT}\n\n```json\n"
        f'{{"jalon": "review", "pull_request": 23, "head": "{tip}", "reviewer": "codex", "model": "a-model", '
        '"effort": "high", "verdict": "changes requested", "wall_seconds": N, '
        '"tokens": {"input": 649983, "cached_input": 579712, "output": 9459}, "reply": 1}\n```\n')
    assert calls(outside, "") == [
        "repo view --json url --jq .url", f"pr view 23 --repo {address} --json headRefOid",
        "api repos/owner/name --hostname github.com --jq .visibility",
        f"pr comment 23 --repo {address} --body-file {place / 'record.md'}"]
    # The other finding takes its own reply, the second.
    done = run("jalon", "review", "23", "--reply", replying(tmp_path, "`first.txt:1` is a note."), cwd=repo)
    [second] = reviewed.glob("reply-2-*")
    assert done.returncode == 0 and '"reply": 2}' in (second / "record.md").read_text()


def test_review_reply_with_no_verdict_posts_nothing_and_leaves_the_finding_its_reply(
        repo, outside, reviewer, opened, reviewed, tmp_path):
    (reviewer / "report").write_text("1. stands.\n")
    reply = replying(tmp_path, "`work.txt:1`")
    done = run("jalon", "review", "23", "--reply", reply, cwd=repo)
    [place] = reviewed.glob("reply-1-*")
    assert done.returncode == 1 and done.stderr == (
        f"jalon: no verdict: codex exited 0, and the report ends with no verdict line; kept in {place}\n")
    assert not (place / "record.md").exists() and calls(outside, "pr comment") == []
    (reviewer / "report").write_text(ANSWER)
    done = run("jalon", "review", "23", "--reply", reply, cwd=repo)
    assert done.returncode == 0 and len(list(reviewed.glob("reply-1-*/record.md"))) == 1


def test_review_reply_does_not_post_a_record_the_list_refuses(repo, outside, reviewer, opened, reviewed, tmp_path,
                                                             private_list):
    answer(outside, "repo-visibility", "public\n")
    said = ANSWER.replace("stands:", f"stands, as {NAME} said:")
    (reviewer / "report").write_text(said)
    done = run("jalon", "review", "23", "--reply", replying(tmp_path, "`work.txt:1`"), cwd=repo)
    [place] = reviewed.glob("reply-1-*")
    assert done.returncode == 1 and calls(outside, "pr comment") == []
    refusal = done.stderr.split("\n", 1)[1]  # the verdict line first, then the refusal
    assert refusal.startswith(f"jalon: refused: the record is not posted, and stays in {place}:\n")
    assert "private-name" in refusal
    assert f"The reviewer's answer, as written:\n\n{said}\n\n{LEFT}\n\n```json\n" in (place / "record.md").read_text()


@pytest.mark.parametrize("case", ["no kept folder", "another head", "no thread", "replied already", "names none",
                                  "not in the report", "in two findings", "not UTF-8"])
def test_review_reply_refuses_without_running_the_reviewer_or_posting(repo, outside, reviewer, opened, reviewed,
                                                                     tmp_path, case):
    tip, _, address = opened
    report = reviewed / "report.md"
    reply = replying(tmp_path, "Shown by `cat work.txt`.")
    if case == "no kept folder":
        shutil.rmtree(reviewed)
        said = (f"no review of pull request 23 of {address} is kept in {tmp_path / 'tmp'}: a reply answers a review "
                "whose folder this machine still holds")
    elif case == "another head":
        head = commit(repo, "more.txt", "a clean line\n", "more work")
        answer(outside, "pr-view", json.dumps({"headRefOid": head}))
        said = (f"pull request 23's head is {head}, not {tip}, the head of its last review, kept in {reviewed}: a reply "
                "answers that review at that head; a new head takes a new review")
    elif case == "no thread":
        (reviewed / "events.jsonl").write_text(events(FINISHED[1:]))
        said = (f"the last review of pull request 23, kept in {reviewed}, has no reviewer thread: its events.jsonl "
                "holds no thread.started with a thread_id")
    elif case == "replied already":  # a passage of the same finding, in its indented paragraph after a blank line
        assert run("jalon", "review", "23", "--reply", replying(tmp_path, "`work.txt:1`"), cwd=repo).returncode == 0
        (reviewer / "args").unlink()
        (outside / "calls").write_text("")
        reply = replying(tmp_path, "Shown by `cat work.txt`.")
        said = (f'"## Shown by `cat work.txt`." names the finding at line 3 of {report}, which had its one reply in '
                "reply 1: a finding that stands after it is left to the maintainer")
    elif case == "not UTF-8":
        reply.write_bytes(b"## \xff\n")
        said = "cannot read the reply file: 'utf-8' codec can't decode byte 0xff in position 3: invalid start byte"
    elif case == "names none":
        reply.write_text("The author's argument, with no finding named.\n")
        said = f"the reply does not open on a line `## <passage>`: each reply names its finding with a passage of it " \
               f"quoted from {report}"
    else:
        passage, where = (("txt:1", f"is in 2 findings of {report}") if case == "in two findings" else
                          ("a passage the report lacks", f"is not in {report}"))
        reply = replying(tmp_path, passage)
        said = f'"## {passage}" {where}: each reply names one finding, quoted as the report writes it'
    replies = sorted(reviewed.glob("reply-*")) if reviewed.exists() else []
    done = run("jalon", "review", "23", "--reply", reply, cwd=repo)
    assert (done.returncode, done.stdout, done.stderr) == (1, "", f"jalon: refused: {said}\n")
    assert not (reviewer / "args").exists() and calls(outside, "pr comment") == []
    assert (sorted(reviewed.glob("reply-*")) if reviewed.exists() else []) == replies


@pytest.mark.parametrize("given", [["--reply", "reply.md", "--model", "a-model"], ["--reply", "reply.md", "--effort",
                                   "high"], ["--model", "a-model"], []])
def test_review_takes_a_model_and_an_effort_or_a_reply_without_them(repo, outside, reviewer, given):
    done = run("jalon", "review", "23", *given, cwd=repo)
    assert done.returncode == 2 and done.stderr.endswith(
        "jalon: error: review takes --model and --effort, or --reply without them: a reply runs on its review's\n")
    assert not (reviewer / "args").exists() and calls(outside, "") == []


# open: one pull request from the branch HEAD is on, which origin holds, closing its issue.

CREATE = ("pr create --repo https://github.com/owner/name --base main --head 34-work --title change: the work "
          "--body-file -")


def pushed(repo, outside):
    """Branch 34-work, one commit, which origin holds, in a checkout of owner/name whose default branch is main;
    and a body file."""
    run("git", "switch", "-q", "-c", "34-work", cwd=repo)
    commit(repo, "work.txt", "a clean line\n", "the work")
    assert run("git", "push", "-q", "origin", "34-work", cwd=repo).returncode == 0
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answer(outside, "repo-default", "main\n")
    answer(outside, "pr-create", "https://github.com/owner/name/pull/35\n")
    (repo / "body.md").write_text("What changed, and why.\n")


def open_it(repo, title="change: the work", env=None):
    return run("jalon", "open", "34", "--title", title, "--body-file", "body.md", cwd=repo, env=env)


def test_open_creates_one_ready_pull_request_whose_body_closes_the_issue(repo, outside, private_list):
    pushed(repo, outside)
    (repo / "body.md").write_bytes(b"What changed,\r\nand why.\n")  # one line break as CRLF: the body keeps it
    done = open_it(repo, env={"GH_REPO": "someone/else"})
    assert (done.returncode, done.stdout) == (0, "https://github.com/owner/name/pull/35\n"), done.stderr
    assert calls(outside, "pr ") == [CREATE]  # one call, no --draft, this checkout's repository: GH_REPO is left out
    assert (outside / "stdin").read_bytes() == b"Closes #34\n\nWhat changed,\r\nand why.\n"
    assert calls(outside, "repo view https") + calls(outside, "api") == [  # the visibility with GH_REPO unread
        "repo view https://github.com/owner/name --json defaultBranchRef --jq .defaultBranchRef.name",
        "api repos/owner/name --hostname github.com --jq .visibility GH_REPO=someone/else"]


@pytest.mark.parametrize("where", ["title", "body"])
def test_open_creates_nothing_when_the_list_refuses_the_title_or_the_body(repo, outside, private_list, where):
    pushed(repo, outside)
    if where == "body":
        (repo / "body.md").write_text(f"What {NAME} asked for.\n")
    done = open_it(repo, **({"title": f"change: what {NAME} asked for"} if where == "title" else {}))
    assert done.returncode == 1 and "private-name" in done.stderr and calls(outside, "pr create") == []


def test_open_on_a_private_repository_creates_it_with_no_list_on_the_machine(repo, outside):
    pushed(repo, outside)
    answer(outside, "repo-visibility", "private\n")
    done = open_it(repo)  # no list on this machine: none is read
    assert done.returncode == 0 and calls(outside, "pr create") == [CREATE], done.stderr


@pytest.mark.parametrize("case, said", [
    ("on no branch", "HEAD is on no branch"), ("on the default branch", "HEAD is on main, the default branch"),
    ("a commit origin lacks", "origin does not hold 34-work at "), ("never pushed", "origin does not hold 34-more at "),
    ("no body file", "cannot read the body file")])
def test_open_refuses_and_creates_nothing(repo, outside, private_list, case, said):
    pushed(repo, outside)
    if case == "on no branch":
        run("git", "switch", "-q", "--detach", cwd=repo)
    elif case == "on the default branch":
        run("git", "switch", "-q", "main", cwd=repo)
    elif case == "a commit origin lacks":
        commit(repo, "more.txt", "a clean line\n", "more work")
    elif case == "never pushed":
        run("git", "switch", "-q", "-c", "34-more", cwd=repo)
    else:
        (repo / "body.md").unlink()
    done = open_it(repo)
    assert done.returncode == 1 and done.stderr.startswith(f"jalon: refused: {said}"), done.stderr
    assert calls(outside, "pr create") == []


# onboard: a repository measured, and nothing written.

API = "api-repos/owner/name"
PROTECTION = {"url": "https://example.org/protection", "required_status_checks": {
    "contexts": ["jalon/tests", "jalon/title"], "checks": [{"context": "jalon/tests", "app_id": None}]},
    "enforce_admins": {"url": "https://example.org/admins", "enabled": True}}
LANDINGS = [  # days before the run, the subject, the paths, and whether it is a merge commit
    (200, "the first commit", ["first.txt"], False), (40, "fix: a thing", ["src/a.txt"], False),
    (30, "change(leak): more", ["src/b.txt", "docs/x.md"], False), (20, "Merge branch 'side'", ["records/r.txt"], True),
    (10, "record: a figure", ["records/s.txt"], False), (5, "Tidy up", ["docs/y.md"], False)]
DRAFT = '[commits]\ntypes = ["fix", "change", "record"]\nretired = { plan = "design" }\ndata = ["records/"]\n'


def answered(standin, tail, out, code=0):
    """An answer to one read of the scratch repository through `gh api`."""
    path = standin / f"{API}{tail}.out"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(out if isinstance(out, str) else json.dumps(out))
    path.with_suffix(".exit").write_text(str(code))


def ago(days):
    return datetime.datetime.now(datetime.UTC).replace(microsecond=0) - datetime.timedelta(days=days)


@pytest.fixture
def measured(alone, outside, tmp_path):
    """A clone whose pushed `main` holds LANDINGS, each at its own committer time, the fourth a merge commit and the
    fifth the merge commit of pull request 9; and GitHub's answers about it, a repository of owner/name that holds
    two of the five labels and a rule that requires two of the three statuses."""
    remote = tmp_path / "remote.git"
    run("git", "init", "-q", "--bare", "-b", "main", remote)
    run("git", "init", "-q", "-b", "main", alone)
    run("git", "remote", "add", "origin", remote.as_uri(), cwd=alone)
    ids = []
    for days, subject, paths, merge in LANDINGS:
        when = {f"GIT_{who}_DATE": ago(days).isoformat() for who in ("AUTHOR", "COMMITTER")}
        if merge:
            run("git", "switch", "-q", "-c", "side", cwd=alone)
        for path in paths:
            (alone / path).parent.mkdir(exist_ok=True)
            (alone / path).write_text("a clean line\n")
            run("git", "add", path, cwd=alone)
        assert run("git", "commit", "-q", "-m", "on the side" if merge else subject, cwd=alone, env=when).returncode == 0
        if merge:
            run("git", "switch", "-q", "main", cwd=alone)
            assert run("git", "merge", "-q", "--no-ff", "-m", subject, "side", cwd=alone, env=when).returncode == 0
            run("git", "branch", "-q", "-D", "side", cwd=alone)
        ids.append(run("git", "rev-parse", "HEAD", cwd=alone).stdout.strip())
    assert run("git", "push", "-q", "origin", "main", cwd=alone).returncode == 0
    run("git", "fetch", "-q", "origin", cwd=alone)
    answer(outside, "repo-url", "https://github.com/owner/name\n")
    answered(outside, "", {"visibility": "private", "default_branch": "main", "allow_merge_commit": False,
                         "allow_squash_merge": True, "allow_rebase_merge": False, "allow_auto_merge": False,
                         "delete_branch_on_merge": False, "url": "https://example.org/repo"})
    answered(outside, "/branches/main/protection", PROTECTION)
    answered(outside, "/rulesets", [[{"name": "tags", "target": "tag", "enforcement": "active"}]])  # lists come in pages
    answered(outside, "/rules/branches/main", [[]])
    answered(outside, "/actions/workflows", [{"total_count": 1, "workflows": [
        {"path": ".github/workflows/ci.yml", "state": "active"}]}])
    answered(outside, "/collaborators", [[{"login": "someone", "role_name": "admin"}]])
    answered(outside, "/keys", [[{"read_only": True}]])
    answered(outside, "/commits/main", {"sha": ids[-1], "commit": {"message": "Tidy up"}})
    answer(outside, "label-list", json.dumps([{"name": "quick"}, {"name": "bug"}, {"name": "decision"}]))
    answer(outside, "pr-list", json.dumps([{"number": 9, "mergeCommit": {"oid": ids[4]}}, {"number": 3, "mergeCommit": None}]))
    return alone, ids


def state_of(repo):
    """What #56 compares before and after a run: the refs, the changes, the stash and the clone's configuration."""
    return [run("git", *args, cwd=repo).stdout for args in (
        ("for-each-ref",), ("status", "--porcelain"), ("stash", "list"), ("config", "--list", "--local"))]


def months(landings):
    """The per-month lines for LANDINGS, the fifth of them the merge commit of a merged pull request."""
    rows = {}
    for days, _, _, merge in landings:
        row = rows.setdefault(ago(days).strftime("%Y-%m"), [0, 0, 0])
        row[0], row[1], row[2] = row[0] + 1, row[1] + merge, row[2] + (days == 10)
    return [f"{month}: {row[0]}, {row[1]}, {row[2]}" for month, row in sorted(rows.items())]


@pytest.mark.parametrize("draft", [False, True])
def test_onboard_measures_with_reads_alone_and_leaves_the_repository_as_it_was(measured, outside, tmp_path, draft):
    repo, ids = measured
    (repo / "untracked.txt").write_text("work in progress\n")
    (repo / ".git" / "hooks" / "pre-push").write_text("#!/bin/sh\n")
    (repo / ".git" / "hooks" / "pre-push").chmod(0o755)
    (repo / ".git" / "hooks" / "commit-msg").write_text("#!/bin/sh\n")  # present, not executable
    (tmp_path / "draft.toml").write_text(DRAFT)
    before = state_of(repo)
    done = run("jalon", "onboard", *(["--draft", tmp_path / "draft.toml"] if draft else []), cwd=repo,
               env={"GH_REPO": "owner/other"})
    assert done.returncode == 0, done.stderr
    assert state_of(repo) == before and "?? untracked.txt" in before[1]
    made = [line.removesuffix(" GH_REPO=owner/other") for line in calls(outside, "")]
    assert "GH_REPO" not in (outside / "calls").read_text().splitlines()[0]  # the checkout's repository, not GH_REPO's
    address = "https://github.com/owner/name"
    pages = " --paginate --slurp"
    assert made == ["repo view --json url --jq .url"] + [
        f"api repos/owner/name{tail} --hostname github.com" for tail in ("", "/branches/main/protection")] + [
        f"api repos/owner/name/rulesets --hostname github.com{pages}",
        f"api repos/owner/name/rules/branches/main --hostname github.com{pages}",
        f"label list --repo {address} --limit 1000 --json name"] + [
        f"api repos/owner/name{tail} --hostname github.com{pages}" for tail in (
            "/actions/workflows", "/collaborators", "/keys")] + ["api repos/owner/name/commits/main --hostname github.com"] + [
        f"pr list --repo {address} --state merged --base main --limit 10000 --json number,mergeCommit"]
    writes = {"-X", "--method", "-f", "-F", "--field", "--raw-field", "--input"}
    for call in made:
        words = call.split()
        assert words[:2] in (["repo", "view"], ["label", "list"], ["pr", "list"]) or (
            words[0] == "api" and not any(word.split("=")[0] in writes for word in words)), call
    out = done.stdout.splitlines()
    for line in [
            "visibility: private",
            "merge methods: merge_commit not allowed, squash_merge allowed, rebase_merge not allowed",
            "allow_auto_merge: false", "delete_branch_on_merge: false",
            'rule on main: {"required_status_checks": {"contexts": ["jalon/tests", "jalon/title"], "checks": '
            '[{"context": "jalon/tests", "app_id": null}]}, "enforce_admins": {"enabled": true}}',
            "rulesets: tags (tag, active)", "rules that apply to main: none",
            "labels held: decision, quick; lacking: parked, none, full",
            "workflows GitHub lists: .github/workflows/ci.yml (active)",
            "collaborators: someone (admin)", "deploy keys: 1",
            "hooks folder: .git/hooks (core.hooksPath is not set); executable there: pre-push; "
            "lacking: pre-commit, commit-msg",
            "worktrees: 1; main is checked out in one",
            f"private list: not held at {tmp_path / 'home' / '.config' / 'jalon' / 'private.toml'}",
            f"gitleaks on PATH: {shutil.which('gitleaks')}",
            f"refs/remotes/origin/main in this clone: {ids[-1]}", f"main on GitHub: {ids[-1]}",
            "merged pull requests GitHub lists into main: 2", *months(LANDINGS),
            "landings: 5; merge commits: 1; merge commit of a merged pull request: 1",
            "first word of each subject: Tidy 1, record 1, Merge 1, change 1, fix 1",
            "landings that touch one top-level entry alone: records 2, docs 1, src 1",
            "landings that touch two or more: 1; landings that change no path: 0",
            "labels to create: parked, none, full", "hooks to place in .git/hooks: pre-commit, commit-msg",
            "the scope skill: no tracked SKILL.md sits in a folder named scope",
            "the rule on main: required of the three statuses: jalon/tests, jalon/title; not required: jalon/review; "
            "signed commits are not required; a pull request is not required",
            "rules that apply and that jalon has not measured: none",
            'the situation, as the README\'s "What jalon needs of a repository" titles it: '
            "No rule requires the three statuses",
            "branches deleted on merge: no: a landed head branch stays until it is deleted by hand",
            "[tests]: none proposed; a session reads the repository's own files for its test commands",
            "What this version of jalon does not carry:", "- placing the hooks: each clone places them by hand",
            "- a landing with no pull request", "- a type that takes no scope",
            "- a check of a commit's type against its paths",
            "- a data place that is the start of a file name: a data place is a folder",
            "- a `codex` that is not on `PATH`"]:
        assert line in out, line
    assert "The two differ" not in done.stdout
    judged = ["subjects the draft passes: 2 of 5", "  refused 2: it does not read <type>[(<scope>)][!]: <subject>",
              "  refused 1: the scope 'leak' is not declared in jalon.toml [commits]",
              "landings whose every path lies in a declared data folder: 2; merge commits: 1",
              "[commits]", 'types = ["fix", "change", "record"]', 'retired = { "plan" = "design" }',
              'data = ["records/"]']
    silent = ["No --draft was given: the first words stand alone, and no [commits] is proposed.",
              "[commits]: none proposed, as no --draft was given"]
    assert all(line in out for line in (judged if draft else silent))
    assert not any(line in out for line in (silent if draft else judged))


def test_onboard_counts_the_period_since_gives_and_says_where_the_clone_and_github_differ(measured, outside):
    repo, ids = measured
    answered(outside, "/commits/main", {"sha": "f" * 40})
    answered(outside, "/branches/main/protection", "gh: Branch not protected (HTTP 404)", 1)
    answered(outside, "/keys", "gh: Not Found (HTTP 404)", 1)
    for path in ("AGENTS.md", ".github/workflows/ci.yml", ".claude/settings.json", "skills/scope/SKILL.md", "docs/CLAUDE.md"):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("a clean line\n")
        run("git", "add", path, cwd=repo)  # tracked, in the index alone
    run("git", "config", "core.hooksPath", "kept/hooks", cwd=repo)
    run("git", "worktree", "add", "-q", "--detach", repo.parent / "second", cwd=repo)
    run("git", "switch", "-q", "--detach", cwd=repo)
    since = ago(25).astimezone(datetime.timezone(datetime.timedelta(hours=2)))
    done = run("jalon", "onboard", "--since", since.isoformat(), cwd=repo)
    assert done.returncode == 0, done.stderr
    out = done.stdout.splitlines()
    for line in [
            "rule on main: none GitHub gives: gh: Branch not protected (HTTP 404)", "deploy keys: gh: Not Found (HTTP 404)",
            "hooks folder: kept/hooks (core.hooksPath is kept/hooks); executable there: none; "
            "lacking: pre-push, pre-commit, commit-msg",
            "tracked under .github: .github/workflows/ci.yml",
            "tracked instruction files: .claude/settings.json, AGENTS.md, docs/CLAUDE.md, skills/scope/SKILL.md",
            "worktrees: 2; main is checked out in none",
            f"refs/remotes/origin/main in this clone: {ids[-1]}", "main on GitHub: " + "f" * 40,
            "The two differ, and nothing was fetched: what follows counts the clone's copy.", *months(LANDINGS),
            "landings: 3; merge commits: 1; merge commit of a merged pull request: 1",
            "the scope skill: tracked as skills/scope/SKILL.md",
            "the rule on main: GitHub gives no branch rule; required of the three statuses: none; not required: "
            "jalon/tests, jalon/title, jalon/review; signed commits are not required; a pull request is not required"]:
        assert line in out, line
    period = next(line for line in out if line.startswith("## The period, from "))
    assert period.startswith(f"## The period, from {since.astimezone(datetime.UTC):%Y-%m-%dT%H:%M:%SZ} to ")


NONE = ("gh: Branch not protected (HTTP 404)", 1)  # GitHub's answer for a branch with no branch rule
THREE = [{"context": "jalon/tests"}, {"context": "jalon/title"}, {"context": "jalon/review"}]
TAKEN = ("GitHub takes the push of an approved head, as jalon's decisions/92-landing-under-a-required-pull-request.md "
         "says")
RULES = {  # the branch rule, the rules that apply, the line on the rule, the rules not measured, the situation
    "the branch rule alone": (
        {"required_pull_request_reviews": {"required_approving_review_count": 1}}, [],
        "required of the three statuses: none; not required: jalon/tests, jalon/title, jalon/review; signed commits "
        f"are not required; a pull request is required, with 1 approving review: {TAKEN}",
        "none", "A pull request and an approval required"),
    "the rules that apply alone": (
        NONE, [{"type": "required_status_checks", "parameters": {"required_status_checks": THREE}},
               {"type": "deletion"}, {"type": "non_fast_forward"}, {"type": "required_linear_history"}],
        "GitHub gives no branch rule; required of the three statuses: jalon/tests, jalon/title, jalon/review; "
        "not required: none; signed commits are not required; a pull request is not required",
        "none", "The three statuses required, and no pull request"),
    "both": (
        {"required_status_checks": {"contexts": ["jalon/tests"], "checks": [{"context": "jalon/title", "app_id": None}]},
         "required_pull_request_reviews": {"required_approving_review_count": 1},
         "required_signatures": {"enabled": False}},
        [{"type": "required_status_checks", "parameters": {"required_status_checks": [{"context": "jalon/review"}]}},
         {"type": "pull_request", "parameters": {"required_approving_review_count": 2, "require_code_owner_review": True,
                                                 "required_reviewers": [{"minimum_approvals": 1}]}},
         {"type": "required_signatures"}, {"type": "merge_queue", "parameters": {}}, {"type": "copilot_code_review"},
         {"type": "merge_queue", "parameters": {}}],
        "required of the three statuses: jalon/tests, jalon/title, jalon/review; not required: none; signed commits "
        f"are required; a pull request is required, with 2 approving reviews: {TAKEN}",
        "required_reviewers, require_code_owner_review, merge_queue, copilot_code_review",
        "A pull request and an approval required; Signed commits required; Not supported, or not measured"),
    "neither": (
        NONE, [],
        "GitHub gives no branch rule; required of the three statuses: none; not required: jalon/tests, jalon/title, "
        "jalon/review; signed commits are not required; a pull request is not required",
        "none", "No rule requires the three statuses"),
    "jalon's own repository, as GitHub answered on 2026-12-20": (
        {"required_status_checks": {"strict": False, "contexts": ["jalon/tests", "jalon/title", "jalon/review"],
                                    "checks": [{**check, "app_id": None} for check in THREE]},
         "required_signatures": {"enabled": False}, "enforce_admins": {"enabled": True}}, [],
        "required of the three statuses: jalon/tests, jalon/title, jalon/review; not required: none; signed commits "
        "are not required; a pull request is not required",
        "none", "The three statuses required, and no pull request"),
    "a pull request with no approval asked, by a ruleset": (
        NONE, [{"type": "pull_request", "parameters": {"required_approving_review_count": 0, "required_reviewers": []}}],
        "GitHub gives no branch rule; required of the three statuses: none; not required: jalon/tests, jalon/title, "
        "jalon/review; signed commits are not required; a pull request is required, and the count of approving reviews it asks for is zero",
        "none", "Not supported, or not measured"),
    "a count of zero beside a code owner's review and a required reviewer": (
        NONE, [{"type": "pull_request", "parameters": {
            "required_approving_review_count": 0, "require_code_owner_review": True,
            "required_reviewers": [{"minimum_approvals": 1}]}}],
        "GitHub gives no branch rule; required of the three statuses: none; not required: jalon/tests, jalon/title, "
        "jalon/review; signed commits are not required; a pull request is required, and the count of approving "
        "reviews it asks for is zero",
        "required_reviewers, require_code_owner_review", "Not supported, or not measured"),
    "a pull request with no approval asked, by the branch rule": (
        {"required_pull_request_reviews": {"required_approving_review_count": 0},
         "required_signatures": {"enabled": True}}, [],
        "required of the three statuses: none; not required: jalon/tests, jalon/title, jalon/review; signed commits "
        "are required; a pull request is required, and the count of approving reviews it asks for is zero",
        "none", "Not supported, or not measured; Signed commits required")}
SITUATION = 'the situation, as the README\'s "What jalon needs of a repository" titles it: '


def proposed(repo, outside, rule, applied):
    """What `jalon onboard` prints for one branch rule and one list of rules that apply."""
    answered(outside, "/branches/main/protection", *(rule if isinstance(rule, tuple) else (rule,)))
    answered(outside, "/rules/branches/main", *(applied if isinstance(applied, tuple) else ([applied[:1], applied[1:]],)))
    done = run("jalon", "onboard", cwd=repo)
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.mark.parametrize("case", RULES)
def test_onboard_draws_the_proposal_from_the_branch_rule_and_the_rules_that_apply_together(measured, outside, case):
    repo, _ = measured
    rule, applied, line, others, situation = RULES[case]
    out = proposed(repo, outside, rule, applied).splitlines()
    assert "rules that apply to main: " + (", ".join(each["type"] for each in applied) or "none") in out
    assert "the rule on main: " + line in out
    assert "rules that apply and that jalon has not measured: " + others in out
    assert SITUATION + situation in out
    assert "with an approval" not in "\n".join(out) and "no approving review is asked" not in "\n".join(out)


def test_onboard_names_each_situation_as_the_readme_titles_it(measured, outside):
    repo, _ = measured
    readme = (SRC.parent / "README.md").read_text()
    section = readme.split("\n## What jalon needs of a repository\n", 1)[1].split("\n## ", 1)[0]
    named = set()
    for rule, applied, *_ in RULES.values():
        named.update(next(line for line in proposed(repo, outside, rule, applied).splitlines()
                          if line.startswith(SITUATION)).removeprefix(SITUATION).split("; "))
    assert named == set(re.findall(r"^### (.+)$", section, re.M)) and len(named) == 5


@pytest.mark.parametrize("rule, applied, lost", [
    (("gh: Resource not accessible (HTTP 403)", 1), [], "the branch rule"),
    ({}, ("gh: Not Found (HTTP 404)", 1), "the rules that apply"),
    (("gh: Not Found (HTTP 404)", 1), ("gh: Not Found (HTTP 404)", 1), "the branch rule and the rules that apply")])
def test_onboard_names_no_situation_where_github_refuses_a_read_of_the_rules(measured, outside, rule, applied, lost):
    repo, _ = measured
    out = proposed(repo, outside, rule, applied)
    assert (f"the rule on main: not read: {lost}; so nothing is said of the statuses, of signed commits or of a pull "
            "request, and no situation is named") in out.splitlines()
    if isinstance(applied, tuple):
        assert "rules that apply to main: gh: Not Found (HTTP 404)" in out.splitlines()
    assert "the situation" not in out and "required of the three statuses" not in out and "not measured" not in out
    assert "branches deleted on merge: " in out  # the run goes on


@pytest.mark.parametrize("case, said", [
    ("a date alone", "--since '2026-06-01' is not a time with its UTC offset"),
    ("a time with no offset", "--since '2026-06-01T10:00:00' is not a time with its UTC offset"),
    ("not TOML", "cannot be read as TOML"), ("no file", "cannot be read as TOML"),
    ("no [commits]", "holds no [commits] table"),
    ("a key rules refuses", "[commits] holds 'kinds', which this version does not read")])
def test_onboard_refuses_a_period_or_a_draft_before_anything_is_read(measured, outside, tmp_path, case, said):
    repo, _ = measured
    draft = tmp_path / "draft.toml"
    texts = {"not TOML": "[commits", "no [commits]": "[tests]\n", "a key rules refuses": '[commits]\nkinds = ["fix"]\n'}
    if case in texts:
        draft.write_text(texts[case])
    option = ["--since", said.split("'")[1]] if "since" in said else ["--draft", draft]
    done = run("jalon", "onboard", *option, cwd=repo)
    assert (done.returncode, done.stdout) == (1, "") and said in done.stderr, done.stderr
    assert calls(outside, "") == []


def test_onboard_fetches_no_object_a_partial_clone_lacks(measured, outside, tmp_path):
    repo, _ = measured
    remote = tmp_path / "remote.git"
    run("git", "config", "uploadpack.allowFilter", "true", cwd=remote)
    run("git", "config", "uploadpack.allowAnySHA1InWant", "true", cwd=remote)
    partial = tmp_path / "partial"
    assert run("git", "clone", "-q", "--filter=tree:0", remote.as_uri(), partial).returncode == 0
    packs = sorted((partial / ".git" / "objects" / "pack").iterdir())
    done = run("jalon", "onboard", cwd=partial)
    assert sorted((partial / ".git" / "objects" / "pack").iterdir()) == packs
    assert done.returncode == 1 and done.stderr.startswith("jalon: refused: git log"), done.stderr


def test_onboard_draws_nothing_from_a_read_github_refused(measured, outside):
    repo, ids = measured
    answered(outside, "/branches/main/protection", "gh: Resource not accessible (HTTP 403)", 1)
    answered(outside, "/commits/main", "gh: Service Unavailable (HTTP 503)", 1)
    done = run("jalon", "onboard", cwd=repo)
    assert done.returncode == 0, done.stderr
    out = done.stdout.splitlines()
    assert "rule on main: not read: gh: Resource not accessible (HTTP 403)" in out
    assert ("the rule on main: not read: the branch rule; so nothing is said of the statuses, of signed commits or of a "
            "pull request, and no situation is named") in out
    assert "main on GitHub: not read: gh: Service Unavailable (HTTP 503)" in out
    assert "The two differ" not in done.stdout and "required of the three statuses" not in done.stdout


def test_onboard_reads_the_whole_checkout_from_a_subfolder_and_every_page_of_a_list(measured, outside):
    repo, _ = measured
    for path in (".github/workflows/ci.yml", "skills/scope/SKILL.md"):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("a clean line\n")
        run("git", "add", path, cwd=repo)
    answered(outside, "/actions/workflows", [{"total_count": 2, "workflows": [{"path": "one.yml", "state": "active"}]},
                                            {"total_count": 2, "workflows": [{"path": "two.yml", "state": "active"}]}])
    answered(outside, "/keys", [[{"read_only": True}], [{"read_only": False}, {"read_only": True}]])
    done = run("jalon", "onboard", cwd=repo / "docs")
    assert done.returncode == 0, done.stderr
    out = done.stdout.splitlines()
    for line in ["tracked under .github: .github/workflows/ci.yml", "the scope skill: tracked as skills/scope/SKILL.md",
                 "workflows GitHub lists: one.yml (active), two.yml (active)", "deploy keys: 3"]:
        assert line in out, line


def test_onboard_counts_a_late_landing_after_an_old_one_and_a_path_git_would_quote(measured, outside, tmp_path):
    repo, _ = measured
    for days, subject, path in ((300, "fix: dated long ago", "other.txt"), (2, "record: a screen", 'records/12" display.txt')):
        (repo / path).write_text("a clean line\n")
        run("git", "add", path, cwd=repo)
        when = {f"GIT_{who}_DATE": ago(days).isoformat() for who in ("AUTHOR", "COMMITTER")}
        assert run("git", "commit", "-q", "-m", subject, cwd=repo, env=when).returncode == 0
    assert run("git", "push", "-q", "origin", "main", cwd=repo).returncode == 0
    table = {"types": ["fix", "change", "record"], "data": ["records/", "\U0001F4DA/"]}
    (tmp_path / "draft.toml").write_text(f'[commits]\ntypes = {json.dumps(table["types"])}\n'
                                         f'data = ["records/", "\U0001F4DA/"]\n', encoding="utf-8")
    done = run("jalon", "onboard", "--draft", tmp_path / "draft.toml", cwd=repo)
    assert done.returncode == 0, done.stderr
    out = done.stdout.splitlines()
    for line in ["landings: 6; merge commits: 1; merge commit of a merged pull request: 1",
                 "landings that touch one top-level entry alone: records 3, docs 1, src 1",
                 "landings whose every path lies in a declared data folder: 3; merge commits: 1"]:
        assert line in out, line
    proposed = "\n".join(out[out.index("[commits]"):out.index("", out.index("[commits]"))])
    assert tomllib.loads(proposed) == {"commits": table}


def test_onboard_reads_no_patch_of_a_merge_commit_into_its_history(measured, outside):
    # A live run showed it: the whole history was asked with a merge commit's patch, and a patch may hold any byte.
    repo, _ = measured
    run("git", "switch", "-q", "-c", "side", cwd=repo)
    commit(repo, "marks.txt", "a line of \x01 and \x02 marks\n", "on the side")
    run("git", "switch", "-q", "main", cwd=repo)
    assert run("git", "merge", "-q", "--no-ff", "-m", "Merge branch 'side'", "side", cwd=repo).returncode == 0
    assert run("git", "push", "-q", "origin", "main", cwd=repo).returncode == 0
    done = run("jalon", "onboard", cwd=repo)
    assert done.returncode == 0, done.stderr
    assert "landings: 6; merge commits: 2; merge commit of a merged pull request: 1" in done.stdout.splitlines()


def test_onboard_refuses_a_shallow_clone_before_anything_is_read(measured, outside, tmp_path):
    shallow = tmp_path / "shallow"
    assert run("git", "clone", "-q", "--depth", "1", (tmp_path / "remote.git").as_uri(), shallow).returncode == 0
    done = run("jalon", "onboard", cwd=shallow)
    assert (done.returncode, done.stdout) == (1, "") and "this clone is shallow" in done.stderr, done.stderr
    assert calls(outside, "") == []


def test_onboard_counts_the_commit_it_printed_though_the_branch_moves_under_it(measured, outside, tmp_path):
    # Another process moves the clone's copy of the branch while GitHub is read: here, back by one commit.
    repo, ids = measured
    (tmp_path / "bin" / "gh").rename(tmp_path / "bin" / "gh-as-set")
    (tmp_path / "bin" / "gh").write_text(f'#!/bin/sh\n[ "$1 $2" = "pr list" ] && git -C "{repo}" update-ref '
                                         f'refs/remotes/origin/main {ids[-2]}\nexec gh-as-set "$@"\n')
    (tmp_path / "bin" / "gh").chmod(0o755)
    done = run("jalon", "onboard", cwd=repo)
    assert done.returncode == 0, done.stderr
    out = done.stdout.splitlines()
    assert f"refs/remotes/origin/main in this clone: {ids[-1]}" in out
    assert "landings: 5; merge commits: 1; merge commit of a merged pull request: 1" in out


@pytest.mark.parametrize("key, entry, count, said", [
    ("label-list", {"name": "bug"}, 1000, "holds 1,000 labels or more"),
    ("pr-list", {"number": 1, "mergeCommit": None}, 10000, "10,000 merged pull requests or more")])
def test_onboard_refuses_a_list_it_would_read_only_the_start_of(measured, outside, key, entry, count, said):
    repo, _ = measured
    answer(outside, key, json.dumps([entry] * count))
    done = run("jalon", "onboard", cwd=repo)
    assert done.returncode == 1 and said in done.stderr and "## Proposal" not in done.stdout, done.stderr


def test_onboard_says_not_given_and_not_read_where_github_does_not_answer(measured, outside):
    repo, _ = measured
    answered(outside, "", {"visibility": "private", "default_branch": "main"})
    answered(outside, "/branches/main/protection", "gh: Not Found (HTTP 404)", 1)
    done = run("jalon", "onboard", cwd=repo)
    assert done.returncode == 0, done.stderr
    out = done.stdout.splitlines()
    for line in ["merge methods: merge_commit not given, squash_merge not given, rebase_merge not given",
                 "allow_auto_merge: not given", "delete_branch_on_merge: not given",
                 "rule on main: not read: gh: Not Found (HTTP 404)",
                 "the rule on main: not read: the branch rule; so nothing is said of the statuses, of signed commits "
                 "or of a pull request, and no situation is named",
                 "branches deleted on merge: not given"]:
        assert line in out, line


def test_onboard_counts_from_the_second_it_prints_where_since_holds_a_fraction(measured, outside):
    repo, _ = measured
    tip = datetime.datetime.fromisoformat(run("git", "log", "-1", "--format=%cI", cwd=repo).stdout.strip())
    done = run("jalon", "onboard", "--since", (tip + datetime.timedelta(milliseconds=500)).isoformat(), cwd=repo)
    assert done.returncode == 0, done.stderr
    assert "landings: 1; merge commits: 0; merge commit of a merged pull request: 0" in done.stdout.splitlines()
    assert f"## The period, from {tip.astimezone(datetime.UTC):%Y-%m-%dT%H:%M:%SZ} to " in done.stdout
