import json
import random

import pytest

from issue_sorter.answer import FOREIGN_LABEL, AnswerError, parse_answer

LABELS = ("bug", "docs", "area: parser")
FOREIGN = ["Bug", "BUG", "bug ", " bug", "area:parser", "approved", "release",
           "b\u200bug", "\uff42ug", "docs\n", ""]


def answer(labels):
    return json.dumps({"type": "bug", "labels": labels, "priority": "low",
                       "confidence": 0.5, "reason": ""})


def test_no_foreign_label_comes_through():
    rng = random.Random(7)
    refused = accepted = 0
    for _ in range(100):
        chosen = rng.sample(LABELS + tuple(FOREIGN) if rng.random() < 0.8 else LABELS,
                            rng.randrange(4))
        try:
            result = parse_answer(answer(chosen), LABELS, "mark")
        except AnswerError:
            refused += 1
            assert not set(chosen) <= set(LABELS)
        else:
            accepted += 1
            assert set(result.labels) <= set(LABELS)
    assert refused and accepted


def test_capitals_matter():
    with pytest.raises(AnswerError) as caught:
        parse_answer(answer(["Bug"]), LABELS, "mark")
    assert str(caught.value) == FOREIGN_LABEL
