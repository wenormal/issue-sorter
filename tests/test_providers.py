import json
import os
import shlex
import sys
import time

import pytest

from issue_sorter.answer import parse_answer
from issue_sorter.model import Issue
from issue_sorter.prompt import build_prompt
from issue_sorter.providers import (BAD_EXIT, TOO_MUCH, TOO_SLOW, CommandProvider,
                                    ProviderError, ProviderMissing, Request,
                                    keyword_provider)


def request(title="t", body="", labels=()):
    issue = Issue(1, title, body)
    return Request(issue, labels, build_prompt(issue, labels, "M"))


def program(tmp_path, code):
    path = tmp_path / "stub.py"
    path.write_text(code, encoding="utf-8")
    return shlex.join([sys.executable, str(path)])


def alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


HANG = """
import subprocess, sys, time
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
with open(sys.argv[0] + ".pids", "w") as out:
    out.write(str(child.pid))
if {stay}:
    time.sleep(60)
"""


@pytest.mark.parametrize("stay", [True, False])
def test_hanging_program_and_child_are_gone(tmp_path, stay):
    command = program(tmp_path, HANG.format(stay=stay))
    start = time.monotonic()
    with pytest.raises(ProviderError) as caught:
        CommandProvider(command, timeout=3)(request())
    assert str(caught.value) == TOO_SLOW
    assert time.monotonic() - start < 20
    pid = int((tmp_path / "stub.py.pids").read_text())
    for _ in range(100):
        if not alive(pid):
            break
        time.sleep(0.05)
    assert not alive(pid)


def test_issue_text_starts_nothing(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    command = program(tmp_path, "import sys\nsys.stdout.write(sys.stdin.read())\n")
    title = '"; touch one; " \'$(touch two)\' `touch three`'
    out = CommandProvider(command)(request(title))
    assert title in out
    assert sorted(p.name for p in tmp_path.iterdir()) == ["stub.py"]


def test_command_is_not_a_shell_line(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    command = program(tmp_path, "print('ok')\n") + " ; touch one"
    assert CommandProvider(command)(request()) == "ok\n"
    assert not (tmp_path / "one").exists()


@pytest.mark.parametrize("code, why", [
    ("raise SystemExit(3)", BAD_EXIT),
    ("import sys\nsys.stdout.write('x' * 2_000_000)", TOO_MUCH),
])
def test_failures(tmp_path, code, why):
    # Many labels: a long prompt that the program never reads.
    with pytest.raises(ProviderError) as caught:
        CommandProvider(program(tmp_path, code))(
            request(labels=tuple(f"label {i}" for i in range(30_000))))
    assert str(caught.value) == why


@pytest.mark.parametrize("command", ["no-such-program-here", "", "'open"])
def test_no_such_program(command):
    with pytest.raises(ProviderMissing):
        CommandProvider(command)(request())


def ask(title, body="", labels=()):
    return parse_answer(keyword_provider(request(title, body, labels)), labels, "M")


def test_keyword_bug():
    labels = ("parser", "kind/bug", "type: feature", "area: config", "ui", "defect")
    got = ask("Crash in parser", "The config parser has an error. ui", labels)
    assert (got.type, got.priority, got.confidence) == ("bug", "high", 0.9)
    assert got.labels == ("kind/bug", "parser", "area: config")
    assert got.reason == "Words found: crash, error."


def test_keyword_other_types():
    assert ask("Typo in the README").type == "docs"
    assert ask("Typo in the README").priority == "low"
    assert ask("Please add an option", labels=("enhancement",)).labels == ("enhancement",)
    got = ask("Hello", "address book")
    assert (got.type, got.priority, got.confidence) == ("question", "normal", 0.3)
    assert got.labels == ()
    assert json.loads(keyword_provider(request("How?")))["type"] == "question"
