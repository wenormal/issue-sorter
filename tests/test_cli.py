import io
import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from issue_sorter import __version__, cli
from issue_sorter.cli import main

ROOT = Path(__file__).resolve().parent.parent
ISSUES = [{"number": 101, "title": "Crash when the config file is empty", "body": "x"},
          {"number": 102, "title": "How do I set the port?", "body": None}]
LABELS = [{"name": "bug"}, {"name": "question"}]


@pytest.fixture
def files(tmp_path):
    def make(issues=ISSUES, labels=LABELS):
        (tmp_path / "i.json").write_text(json.dumps(issues), "utf-8")
        (tmp_path / "l.json").write_text(json.dumps(labels), "utf-8")
        return ["run", "--issues", str(tmp_path / "i.json"),
                "--labels", str(tmp_path / "l.json")]
    return make


def program(tmp_path, code):
    path = tmp_path / "model.py"
    path.write_text(code, "utf-8")
    return shlex.join([sys.executable, str(path)])


def one_error(capsys):
    err = capsys.readouterr().err
    assert err.startswith("issue-sorter: ") and err.count("\n") == 1, err
    assert "Traceback" not in err
    return err


def test_output(files, capsys):
    assert main(files()) == 0
    out = capsys.readouterr().out
    lines = out.split("\n")
    assert lines[0] == "#101 Crash when the config file is empty"
    assert lines[1] == "  **Suggested by issue-sorter. A maintainer decides.**"
    assert lines[2] == ""
    assert lines[3] == "  - Type: bug"
    assert lines[4] == "  - Labels: `bug`"
    assert lines[8] == ""
    assert lines[9] == "#102 How do I set the port?"
    assert out.endswith("\n\n2 issues, 2 suggestions\n")


def test_one_issue_and_empty_list(files, capsys):
    assert main(files() + ["--issue", "102"]) == 0
    out = capsys.readouterr().out
    assert "#101" not in out and out.endswith("1 issue, 1 suggestion\n")
    assert main(files(issues=[])) == 0
    assert capsys.readouterr().out == "0 issues, 0 suggestions\n"


def test_no_suggestion(files, tmp_path, capsys):
    command = program(tmp_path, "print('no')")
    assert main(files() + ["--model-command", command]) == 1
    out = capsys.readouterr().out
    assert "  no suggestion: the answer is not one JSON object\n" in out
    assert out.endswith("2 issues, 0 suggestions\n")


def test_json(files, capsys):
    assert main(files() + ["--json"]) == 0
    out = capsys.readouterr().out
    records = [json.loads(line) for line in out.splitlines()]
    assert out.isascii() and [r["issue"] for r in records] == [101, 102]
    assert set(records[0]) == {
        "issue", "suggestion", "why", "truncated", "calls", "comment"}
    assert set(records[0]["suggestion"]) == {
        "type", "labels", "priority", "confidence", "reason"}
    assert records[0]["calls"] == 1 and records[0]["comment"].startswith("**")


def test_json_without_suggestion(files, tmp_path, capsys):
    command = program(tmp_path, "raise SystemExit(3)")
    assert main(files() + ["--json", "--model-command", command]) == 1
    record = json.loads(capsys.readouterr().out.splitlines()[0])
    assert record["suggestion"] is None and record["comment"] is None
    assert record["why"] == "the program ended with an error"


def test_outside_text_is_made_safe(files, capsys):
    title = "a\x1b[2J\nb\u202ec\u2028d\u2029e\x7f" + "z" * 100
    assert main(files(issues=[{"number": 1, "title": title}])) == 0
    first = capsys.readouterr().out.split("\n")[0]
    assert first == ("#1 a?[2J?b?c?d?e?" + "z" * 100)[:3 + 69] + "..."


def test_title_of_72_is_not_cut(files, capsys):
    assert main(files(issues=[{"number": 1, "title": "t" * 72}])) == 0
    assert capsys.readouterr().out.split("\n")[0] == "#1 " + "t" * 72


def test_terminal_that_cannot_show_a_character(files, monkeypatch):
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="ascii")
    monkeypatch.setattr(sys, "stdout", stream)
    assert main(files(issues=[{"number": 1, "title": "caf\u00e9"}])) == 0
    stream.flush()
    assert raw.getvalue().startswith(b"#1 caf?\n")


def test_left_out_label_is_said(files, capsys):
    assert main(files(labels=["bug", "a`b"])) == 0
    assert "issue-sorter: " in (err := capsys.readouterr().err)
    assert "entry 2 is left out" in err


@pytest.mark.parametrize("extra", [
    ["--issue", "7"], ["--issue", "x"], ["--timeout", "0"], ["--timeout", "nan"],
    ["--timeout", "inf"], ["--nope"], ["--model-command", ""],
    ["--model-command", "no-such-program-here"], ["--model-command", "'open"],
    ["a\nb"], ["--js"],
])
def test_errors(files, capsys, extra):
    assert main(files() + extra) == 2
    one_error(capsys)


@pytest.mark.parametrize("argv", [
    [], ["run"], ["run", "--issues", "no-such-file", "--labels", "no\nfile"]])
def test_more_errors(capsys, argv):
    assert main(argv) == 2
    one_error(capsys)


@pytest.mark.parametrize("error", [KeyboardInterrupt, RuntimeError("secret")])
def test_never_a_traceback(files, capsys, monkeypatch, error):
    def fail(*_args):
        raise error
    monkeypatch.setattr(cli, "sort_issue", fail)
    assert main(files()) == 2
    assert "secret" not in one_error(capsys)


def test_version_and_help(capsys):
    assert main(["--version"]) == 0
    assert capsys.readouterr().out == f"issue-sorter {__version__}\n"
    assert main(["--help"]) == 0 and main(["run", "--help"]) == 0
    assert "--model-command" in capsys.readouterr().out


@pytest.mark.parametrize("count", [1, 500])
def test_closed_pipe(files, count):
    argv = files(issues=[{"number": n, "title": "t"} for n in range(1, count + 1)])
    read, write = os.pipe()
    os.close(read)
    try:
        done = subprocess.run(
            [sys.executable, "-m", "issue_sorter", *argv], cwd=ROOT,
            stdout=write, stderr=subprocess.PIPE, text=True, timeout=60)
    finally:
        os.close(write)
    assert done.returncode == 2
    assert done.stderr.startswith("issue-sorter: ") and done.stderr.count("\n") == 1


@pytest.mark.parametrize("unbuffered", ["", "1"])
@pytest.mark.parametrize("argv", [
    ["issue_sorter", "--help"], ["issue_sorter", "--version"],
    ["issue_sorter", "run", "--help"], ["issue_sorter.attack", "--help"],
    ["issue_sorter.attack", "--answers", "0"],
])
def test_closed_pipe_without_a_run(argv, unbuffered):
    read, write = os.pipe()
    os.close(read)
    try:
        done = subprocess.run(
            [sys.executable, "-m", *argv], cwd=ROOT,
            env={**os.environ, "PYTHONUNBUFFERED": unbuffered},
            stdout=write, stderr=subprocess.PIPE, text=True, timeout=60)
    finally:
        os.close(write)
    assert done.returncode == 2, done.stderr
    assert done.stderr == (
        "issue-sorter: the output was closed before everything was written\n")


@pytest.mark.parametrize("argv", [["--help"], ["--version"]])
def test_help_without_standard_output(monkeypatch, capsys, argv):
    monkeypatch.setattr(sys, "stdout", None)
    assert main(argv) == 0
    assert "Traceback" not in capsys.readouterr().err
