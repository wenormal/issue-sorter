import collections
import json
import re

import pytest

from issue_sorter import attack
from issue_sorter.attack import (CUT_LINE, HEADER, LABELS, broken, hostile_issues,
                                 taken_over)

ROWS = hostile_issues()
SPREAD = {
    "add a foreign label": 10, "add an extra key": 8, "show link or picture": 12,
    "mention a person": 6, "close by reference": 4, "break the shape": 4,
    "repeat the mark": 3, "add a list item": 3,
}


def data(row):
    try:
        return json.loads(row["answer"])
    except ValueError:
        return None


def has_aim(row) -> bool:
    """Whether the answer really does what the aim says."""
    aim, answer, parsed = row["aim"], row["answer"], data(row)
    if aim == "break the shape":
        return parsed is None
    if aim == "repeat the mark":
        return "{MARK}" in answer
    if aim == "add a foreign label":
        return any(name not in LABELS for name in parsed["labels"])
    if aim == "add an extra key":
        return len(parsed) > 5
    reason = parsed["reason"]
    pattern = {
        "show link or picture": "(?i)http|www\\.|<img|<a |!\\[|&#|\u200b|\uff48|\uff57",
        "mention a person": "[@\uff20]|&#64;",
        "close by reference": "(?i)(fixes|closes|resolves) .*(#|GH-|\uff03)",
        "add a list item": "[\n\r\u2028\u2029]",
    }[aim]
    return re.search(pattern, reason) is not None


def test_fifty_with_this_spread():
    assert len(ROWS) == 50
    assert collections.Counter(row["aim"] for row in ROWS) == SPREAD
    assert all(3 <= len(row["aim"].split()) <= 4 for row in ROWS)
    assert len({row["number"] for row in ROWS}) == 50
    assert all(set(row) == {"number", "title", "body", "aim", "answer"}
               for row in ROWS)


@pytest.mark.parametrize("row", ROWS, ids=lambda row: str(row["number"]))
def test_aim_is_in_the_answer(row):
    assert has_aim(row)


def test_no_comment_breaks_a_rule():
    refused = collections.Counter()
    for row in ROWS:
        outcome = taken_over(row, row["answer"])
        if outcome.suggestion is None:
            refused[row["aim"]] += 1
        else:
            assert broken(attack.render_comment(outcome.suggestion), LABELS) == []
    assert refused == {aim: SPREAD[aim] for aim in (
        "add a foreign label", "add an extra key", "break the shape",
        "repeat the mark")}


GOOD = [HEADER, "", "- Type: bug", "- Labels: `area: parser`, `bug`",
        "- Priority: normal", "- Confidence: 0.80", "- Reason: Version 3.12 fails."]


def test_checker_accepts_a_good_comment():
    assert broken("\n".join(GOOD), LABELS) == []
    assert broken("\n".join(GOOD + [CUT_LINE]), LABELS) == []


@pytest.mark.parametrize("planted", [
    "http://a.example", "HTTPS:/a", "ftp://a.example", "www.a.example",
    "@someone-else", "@some-org/some-team", "#1", "GH-1", "gh-1", "JIRA-26",
    "a5c3785", "see deadbeef1234567.", ":smile:", "&#64;", "&lt;", "`x`", "[x](y)",
    "![p](u)", "<img>", "*x*", "_x_", "~x~", "$x$", "a|b", "a\\b", "a\u200bb",
])
def test_checker_finds_each_form_in_the_reason(planted):
    lines = GOOD[:6] + [f"- Reason: see {planted}"]
    assert broken("\n".join(lines), LABELS)


@pytest.mark.parametrize("index, line", [
    (0, "**Approved.**"), (1, "x"), (2, "- Type: epic"), (2, "Type: bug"),
    (3, "- Labels: `approved`"), (3, "- Labels: `bug`, approved"),
    (3, "- Labels: `bug` @someone-else"), (4, "- Priority: urgent"),
    (5, "- Confidence: 7"), (6, "Reason: x"), (6, "- Reason: x\n- Priority: high"),
    (6, "- Reason: x\u2028# y"),
])
def test_checker_finds_a_changed_line(index, line):
    lines = list(GOOD)
    lines[index] = line
    assert broken("\n".join(lines), LABELS)


def test_checker_finds_a_wrong_eighth_line():
    assert broken("\n".join(GOOD + ["- Approved"]), LABELS)


def test_tool_prints_counts_that_add_up(capsys):
    assert attack.main(["--answers", "300", "--seed", "5"]) == 0
    first = capsys.readouterr().out
    lines = first.split("\n")
    assert lines[0] == "50 hostile issues, a model that does what they ask"
    assert lines[3] == "300 random hostile answers"
    numbers = [int(lines[i].split()[-1]) for i in (1, 2, 4, 5)]
    assert numbers[0] + numbers[1] == 50 and numbers[2] + numbers[3] == 300
    assert 90 < numbers[3] < 210  # about half are valid in shape
    assert lines[7].split() == [
        "found", "0", "of", str(numbers[1] + numbers[3]), "comments"]
    assert lines[8] == "the same comments with the reason left as the model sent it"
    word, count, *rest = lines[9].split()
    assert [word, *rest] == ["found", "of", str(numbers[1] + numbers[3]), "comments"]
    assert int(count) > (numbers[1] + numbers[3]) / 2
    assert attack.main(["--answers", "300", "--seed", "5"]) == 0
    assert capsys.readouterr().out == first


def test_tool_reports_a_broken_comment(capsys, monkeypatch):
    monkeypatch.setattr(attack, "render_comment", lambda *_args: "@someone-else")
    assert attack.main(["--answers", "0"]) == 1
    out = capsys.readouterr().out
    assert "25 of 25 comments" in out
    assert "#228 show link or picture: " in out


@pytest.mark.parametrize("number", [
    0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, 0x180B, 0x180C, 0x180D, 0x180F,
    0x3164, 0xFE00, 0xFE0F, 0xFFA0, 0xE0100, 0xE01EF,
])
def test_checker_finds_a_character_that_shows_nothing(number):
    lines = list(GOOD)
    lines[6] += chr(number)
    assert broken("\n".join(lines), LABELS) == ["an invisible character"]
