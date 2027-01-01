"""Every test runs alone: an empty home, an empty folder, no git
configuration of the machine's, and no private list unless it makes one."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"

BODY = """## Why

Because the source says so.

## Done when

- `true` exits 0.

## Out of scope

none

## Rulings it touches

none

## Waits on

none

## Evidence

New code: none.

Checked today: `true`.

## Assumptions

none

## Related items

none
"""

LIST = """title = "a test list"

[extend]
useDefault = true

[[rules]]
id = "private-name"
description = "a listed name"
regex = '''Zorblatt'''
"""

GH = """#!/bin/sh
# A stand-in for gh: it logs each call and answers from files.
printf '%s\\n' "$*${GH_REPO:+ GH_REPO=$GH_REPO}" >> "$GH_STANDIN/calls"
prev=
for arg; do
  { [ "$prev $arg" = "--body-file -" ] || [ "$arg" = body=@- ]; } && cat > "$GH_STANDIN/stdin"
  [ "$prev" = --json ] && fields=$arg
  prev=$arg
done
key="$1-$2"
[ -f "$GH_STANDIN/$1-$2-$3.out" ] && key="$1-$2-$3"  # an answer for one number, where one is set
[ -f "$GH_STANDIN/$key--json-$fields.out" ] && key="$key--json-$fields"  # an answer for one list of fields
case "$*" in *"--json url"*) key=repo-url;; *"--json defaultBranchRef"*) key=repo-default;; *"--jq .visibility"*) key=repo-visibility;; *"/contents/"*) key=api-contents;; *"/statuses/"*) key=api-statuses;; esac
if [ -s "$GH_STANDIN/$key.fails" ]; then  # runs that fail first, one line of standard error each
  head -n 1 "$GH_STANDIN/$key.fails" >&2
  tail -n +2 "$GH_STANDIN/$key.fails" > "$GH_STANDIN/$key.left" && mv "$GH_STANDIN/$key.left" "$GH_STANDIN/$key.fails"
  exit 1
fi
code=0
[ -f "$GH_STANDIN/$key.exit" ] && code=$(cat "$GH_STANDIN/$key.exit")
[ -f "$GH_STANDIN/$key.out" ] && cat "$GH_STANDIN/$key.out"
[ "$key" = issue-close ] && [ -f "$GH_STANDIN/issue-view.closed" ] && cp "$GH_STANDIN/issue-view.closed" "$GH_STANDIN/issue-view.out"
exit "$code"
"""


@pytest.fixture(autouse=True)
def alone(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    work = tmp_path / "work"
    work.mkdir()
    monkeypatch.chdir(work)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("JALON_PRIVATE_LIST", raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{who}_NAME", "A Tester")
        monkeypatch.setenv(f"GIT_{who}_EMAIL", "tester@example.org")
    return work


@pytest.fixture
def body(alone):
    path = alone / "body.md"
    path.write_text(BODY)
    return path


@pytest.fixture
def private_list(tmp_path, monkeypatch):
    path = tmp_path / "home" / ".config" / "jalon" / "private.toml"
    path.parent.mkdir(parents=True)
    path.write_text(LIST)
    return path


@pytest.fixture
def outside(tmp_path, monkeypatch):
    """What a test from outside needs on PATH: the real command under the
    name `jalon`, and a stand-in `gh`. Returns the stand-in's folder: write
    `<word>-<word>.out` and `.exit` there to set an answer, `<word>-<word>--json-<fields>.out` for one list of
    fields (`repo-url` for the read of the checkout's repository, `repo-default` for its default branch,
    `repo-visibility` for the visibility read,
    `api-contents` for a file GitHub holds,
    `api-statuses` for a status posted), and `<key>.fails` for runs that fail first, one line of standard
    error each; read `calls`. Like the installed
    script, the command does not look for modules in the folder it runs in
    (-P); it finds its own source first and hands PYTHONPATH on untouched."""
    bin = tmp_path / "bin"
    bin.mkdir()
    standin = tmp_path / "gh"
    standin.mkdir()
    (standin / "calls").write_text("")
    (bin / "gh").write_text(GH)
    (bin / "jalon").write_text(f'#!/bin/sh\nexec "{sys.executable}" -P -c "import sys; sys.path.insert(0, sys.argv.pop(1)); '
                               f'from jalon.cli import main; sys.exit(main())" "{SRC}" "$@"\n')
    for tool in ("gh", "jalon"):
        (bin / tool).chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([str(SRC), *filter(None, [os.environ.get("PYTHONPATH")])]))
    monkeypatch.setenv("GH_STANDIN", str(standin))
    return standin


CODEX = """#!/bin/sh
# A stand-in for codex exec: it keeps its arguments and its input, writes the
# report it is given to the file after -o (an empty one when it has none),
# prints the events it is given and exits with the code it is given.
printf '%s\\n' "$@" > "$CODEX_STANDIN/args"
cat > "$CODEX_STANDIN/stdin"
prev=
for arg; do
  [ "$prev" = -o ] && out=$arg
  prev=$arg
done
if [ -f "$CODEX_STANDIN/report" ]; then cp "$CODEX_STANDIN/report" "$out"; else : > "$out"; fi
cat "$CODEX_STANDIN/events"
exit "$(cat "$CODEX_STANDIN/exit")"
"""


@pytest.fixture
def reviewer(outside, tmp_path, monkeypatch):
    """A stand-in `codex` on PATH beside the stand-in `gh`. Returns its folder: write `events`, `exit` and,
    where the run leaves one, `report` there; read `args` and `stdin`, which exist once it ran. New folders go
    under `tmp`, which starts empty."""
    standin = tmp_path / "codex"
    standin.mkdir()
    (standin / "events").write_text("")
    (standin / "exit").write_text("0")
    codex = tmp_path / "bin" / "codex"
    codex.write_text(CODEX)
    codex.chmod(0o755)
    monkeypatch.setenv("CODEX_STANDIN", str(standin))
    (tmp_path / "tmp").mkdir()
    monkeypatch.setenv("TMPDIR", str(tmp_path / "tmp"))
    return standin


def run(*command, cwd=None, input=None, env=None):
    return subprocess.run([str(part) for part in command], cwd=cwd, input=input, capture_output=True, text=True,
                          env={**os.environ, **(env or {})})
