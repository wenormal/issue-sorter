"""The command line: read two files, sort each issue, print the comments."""

import argparse
import json
import os
import sys
import unicodedata

from . import __version__
from .comment import render_comment
from .model import InputError, load_issues, load_labels
from .providers import CommandProvider, ProviderMissing, keyword_provider
from .sort import sort_issue

MAX_TITLE_SHOWN = 72
MAX_TIMEOUT = 86_400
_HIDDEN = {"Cc", "Cf", "Cs", "Zl", "Zp"}


class UsageError(Exception):
    """The command line or what it names cannot be used."""


class HelpParser(argparse.ArgumentParser):
    def _print_message(self, message, file=None):
        # argparse hides a failed write. A closed pipe has to reach main, also
        # when the output is not buffered.
        if message:
            (file or sys.stderr).write(message)


class _Parser(HelpParser):
    def error(self, message):  # one line, printed by main
        raise UsageError(message)


def shown(text: str, stream) -> str:
    """Text that came from outside, made safe for the terminal behind stream."""
    text = "".join(
        "?" if unicodedata.category(c) in _HIDDEN else c for c in text)
    encoding = getattr(stream, "encoding", None) or "utf-8"
    return text.encode(encoding, "replace").decode(encoding, "replace")


def _say(text: str, stream) -> None:
    print(shown(text, stream), file=stream)


def _complain(text: str) -> None:
    try:
        _say(f"issue-sorter: {text}", sys.stderr)
        sys.stderr.flush()
    except (OSError, ValueError):
        pass  # nobody is listening


def _seconds(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        value = 0.0
    if not 0 < value <= MAX_TIMEOUT:  # also false for nan
        raise argparse.ArgumentTypeError(
            f"must be a number above 0 and at most {MAX_TIMEOUT:,}")
    return value


def _parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="issue-sorter", allow_abbrev=False,
        description="Suggest a type, labels and a priority for GitHub issues, "
                    "as comments that a maintainer reviews. Nothing is sent "
                    "to GitHub.")
    parser.add_argument("--version", action="version",
                        version=f"issue-sorter {__version__}")
    commands = parser.add_subparsers(dest="command", parser_class=_Parser)
    run = commands.add_parser(
        "run", allow_abbrev=False, help="sort the issues of an export file",
        description="Sort the issues of an export file and print the comments. "
                    "Exit code 0: every issue has a suggestion. 1: at least "
                    "one has none. 2: an error.")
    run.add_argument("--issues", required=True, metavar="FILE",
                     help="from: gh issue list --limit 1000 --json "
                          "number,title,body")
    run.add_argument("--labels", required=True, metavar="FILE",
                     help="the allowed labels, from: gh label list --limit "
                          "1000 --json name,description")
    run.add_argument("--issue", type=int, metavar="N",
                     help="sort only the issue with this number")
    run.add_argument("--model-command", metavar='"PROGRAM ARGS"',
                     help="a program that reads the prompt and writes the "
                          "answer; without it, fixed word lists are used")
    run.add_argument("--timeout", type=_seconds, default=60.0, metavar="SECONDS",
                     help="time limit for each call of the program (default 60)")
    run.add_argument("--json", action="store_true",
                     help="print one JSON object per issue")
    return parser


def _json_line(outcome, comment) -> str:
    s = outcome.suggestion
    suggestion = None if s is None else {
        "type": s.type, "labels": list(s.labels), "priority": s.priority,
        "confidence": s.confidence, "reason": s.reason}
    return json.dumps({
        "issue": outcome.issue.number, "suggestion": suggestion,
        "why": outcome.why, "truncated": outcome.truncated,
        "calls": outcome.calls, "comment": comment}, ensure_ascii=True)


def _print_block(outcome, comment) -> None:
    # The title is made safe before it is cut, the lines of the comment one by one.
    title = shown(outcome.issue.title, sys.stdout)
    if len(title) > MAX_TITLE_SHOWN:
        title = title[:MAX_TITLE_SHOWN - 3] + "..."
    _say(f"#{outcome.issue.number} {title}", sys.stdout)
    if comment is None:
        _say(f"  no suggestion: {outcome.why}", sys.stdout)
    else:
        for line in comment.split("\n"):
            _say(f"  {line}".rstrip(), sys.stdout)
    _say("", sys.stdout)


def _count(number: int, word: str) -> str:
    return f"{number:,} {word}{'' if number == 1 else 's'}"


def _run(args) -> int:
    issues = load_issues(args.issues)
    labels, notes = load_labels(args.labels)
    if args.issue is not None:
        issues = [issue for issue in issues if issue.number == args.issue]
        if not issues:
            raise UsageError(f"{args.issues}: there is no issue {args.issue}")
    for note in notes:
        _complain(note)
    provider = keyword_provider
    if args.model_command is not None:
        provider = CommandProvider(args.model_command, args.timeout)
    suggestions = 0
    for issue in issues:
        outcome = sort_issue(issue, labels, provider)
        comment = None
        if outcome.suggestion is not None:
            suggestions += 1
            comment = render_comment(outcome.suggestion, outcome.truncated)
        if args.json:
            print(_json_line(outcome, comment))
        else:
            _print_block(outcome, comment)
        sys.stdout.flush()  # show each issue as soon as it is done
    if not args.json:
        _say(f"{_count(len(issues), 'issue')}, "
             f"{_count(suggestions, 'suggestion')}", sys.stdout)
    return 0 if suggestions == len(issues) else 1


def _drop_output() -> None:
    """After a closed pipe: keep Python from writing to it again at exit."""
    try:
        null = os.open(os.devnull, os.O_WRONLY)
        os.dup2(null, sys.stdout.fileno())
        os.close(null)
    except (OSError, ValueError, AttributeError):
        pass


def closed_output() -> None:
    _drop_output()
    _complain("the output was closed before everything was written")


def main(argv=None) -> int:
    try:
        args = _parser().parse_args(argv)
        if args.command is None:
            raise UsageError("a command is needed: run (see --help)")
        code = _run(args)
        sys.stdout.flush()
        return code
    except SystemExit as stop:  # --help and --version
        try:
            if sys.stdout is not None:
                sys.stdout.flush()
            return stop.code if isinstance(stop.code, int) else 2
        except BrokenPipeError:
            closed_output()
    except (UsageError, InputError, ProviderMissing) as error:
        _complain(str(error))
    except BrokenPipeError:
        closed_output()
    except KeyboardInterrupt:
        _complain("stopped by Ctrl-C")
    except Exception as error:  # never a traceback
        _complain(f"unexpected error ({type(error).__name__})")
    return 2
