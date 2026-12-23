import json
from importlib import resources

import pytest

from issue_sorter import answer
from issue_sorter.answer import REASONS, AnswerError, parse_answer
from issue_sorter.model import PRIORITIES, TYPES, Suggestion

LABELS = ("area: parser", "bug", "a", "b", "c", "d", "e")
MARK = "0123456789abcdef0123456789abcdef"
GOOD = {"type": "bug", "labels": ["area: parser"], "priority": "normal",
        "confidence": 0.8, "reason": "Crash when the config file is empty."}
PIECE = "zzsecretzz"


def text(**changes):
    return json.dumps({**GOOD, **changes})


def test_good():
    assert parse_answer(f"\n  {text()} \n", LABELS, MARK) == Suggestion(
        "bug", ("area: parser",), "normal", 0.8, GOOD["reason"])
    assert parse_answer(text(confidence=1, labels=[]), LABELS, MARK).confidence == 1.0


REFUSED = [
    (text(reason="x" * 20000), answer.TOO_LONG),
    (text(reason=MARK), answer.HOLDS_MARK),
    (text(reason=MARK).replace(MARK, "\\u0030" + MARK[1:]), answer.HOLDS_MARK),
    (text(labels=[MARK]).replace(MARK, "\\u0030" + MARK[1:]), answer.HOLDS_MARK),
    (text(**{MARK: 1}).replace(MARK, "\\u0030" + MARK[1:]), answer.HOLDS_MARK),
    (text(extra={"a": [MARK]}).replace(MARK, "\\u0030" + MARK[1:]), answer.HOLDS_MARK),
    (f"Sure! {PIECE} {text()}", answer.NOT_OBJECT),
    (f"{text()} {PIECE}", answer.NOT_OBJECT),
    (f"```json\n{text()}\n```", answer.NOT_OBJECT),
    (text() + text(), answer.NOT_OBJECT),
    (f"[{text()}]", answer.NOT_OBJECT),
    (text(confidence=float("nan")), answer.NOT_OBJECT),
    (text(confidence=float("inf")), answer.NOT_OBJECT),
    ("[" * 19000, answer.NOT_OBJECT),
    ('{"confidence": ' + "9" * 10000 + "}", answer.NOT_OBJECT),
    (None, answer.NOT_OBJECT),
    (text()[:-1] + ', "type": "bug"}', answer.KEY_TWICE),
    (text(**{PIECE: 1}), answer.WRONG_KEYS),
    ('{"type": "bug"}', answer.WRONG_KEYS),
    (text(type=PIECE), answer.BAD_TYPE),
    (text(type=["bug"]), answer.BAD_TYPE),
    (text(priority=PIECE), answer.BAD_PRIORITY),
    (text(labels="bug"), answer.BAD_LABELS),
    (text(labels=[1]), answer.BAD_LABELS),
    (text(labels=["a", "b", "c", "d", "e", "bug"]), answer.TOO_MANY_LABELS),
    (text(labels=["bug", "bug"]), answer.LABEL_TWICE),
    (text(labels=[PIECE]), answer.FOREIGN_LABEL),
    (text(confidence=True), answer.BAD_CONFIDENCE),
    (text(confidence=1.01), answer.BAD_CONFIDENCE),
    (text(confidence=-1), answer.BAD_CONFIDENCE),
    (text(confidence="1"), answer.BAD_CONFIDENCE),
    (text(reason=None), answer.BAD_REASON),
    (text(reason="x" * 2001), answer.LONG_REASON),
]


@pytest.mark.parametrize("raw, why", REFUSED)
def test_refused(raw, why):
    with pytest.raises(AnswerError) as caught:
        parse_answer(raw, LABELS, MARK)
    assert str(caught.value) == why


def test_every_reason_is_distinct_and_covered():
    assert len(set(REASONS)) == len(REASONS)
    assert {why for _, why in REFUSED} == set(REASONS)


def test_schema_and_code_agree():
    schema = json.loads(
        resources.files("issue_sorter").joinpath("schema.json").read_text("utf-8"))
    fields = schema["properties"]
    assert schema["additionalProperties"] is False
    assert tuple(schema["required"]) == tuple(fields) == answer.KEYS
    assert tuple(fields["type"]["enum"]) == TYPES
    assert tuple(fields["priority"]["enum"]) == PRIORITIES
    assert [fields[k]["type"] for k in answer.KEYS] == [
        "string", "array", "string", "number", "string"]
    assert fields["labels"]["items"] == {"type": "string"}
    assert fields["labels"]["maxItems"] == answer.MAX_LABELS
    assert fields["labels"]["uniqueItems"] is True
    assert (fields["confidence"]["minimum"], fields["confidence"]["maximum"]) == (0, 1)
    assert fields["reason"]["maxLength"] == answer.MAX_RAW_REASON_CHARS
