"""Check the answer of a model, field by field. Nothing is repaired or guessed."""

import json

from .clean import clean_reason
from .model import PRIORITIES, TYPES, Suggestion

MAX_ANSWER_CHARS = 20_000
MAX_LABELS = 5
MAX_RAW_REASON_CHARS = 2000
KEYS = ("type", "labels", "priority", "confidence", "reason")

TOO_LONG = "the answer is longer than 20,000 characters"
HOLDS_MARK = "the answer repeats the mark of the prompt"
NOT_OBJECT = "the answer is not one JSON object"
KEY_TWICE = "the answer has a key twice"
WRONG_KEYS = "the answer does not have exactly the five keys"
BAD_TYPE = "the type is not in the list"
BAD_PRIORITY = "the priority is not in the list"
BAD_LABELS = "the labels are not a list of strings"
TOO_MANY_LABELS = "the answer has more than 5 labels"
LABEL_TWICE = "a label is listed twice"
FOREIGN_LABEL = "a label is not in the labels file"
BAD_CONFIDENCE = "the confidence is not a number from 0 to 1"
BAD_REASON = "the reason is not a string"
LONG_REASON = "the reason is longer than 2,000 characters"

REASONS = (TOO_LONG, HOLDS_MARK, NOT_OBJECT, KEY_TWICE, WRONG_KEYS, BAD_TYPE,
           BAD_PRIORITY, BAD_LABELS, TOO_MANY_LABELS, LABEL_TWICE, FOREIGN_LABEL,
           BAD_CONFIDENCE, BAD_REASON, LONG_REASON)


class AnswerError(Exception):
    """The answer is refused. The text is one of REASONS, never a piece of it."""


def _unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise AnswerError(KEY_TWICE)
    return data


def _no_constant(_name):
    raise AnswerError(NOT_OBJECT)


def _holds(data, mark) -> bool:
    """Whether a decoded string or key holds the mark, at any depth."""
    todo = [data]
    while todo:  # no recursion: the answer decides how deep this goes
        item = todo.pop()
        if isinstance(item, str) and mark in item:
            return True
        if isinstance(item, dict):
            todo.extend(item)
            todo.extend(item.values())
        elif isinstance(item, list):
            todo.extend(item)
    return False


def parse_answer(text, labels, mark) -> Suggestion:
    if not isinstance(text, str):
        raise AnswerError(NOT_OBJECT)
    if len(text) > MAX_ANSWER_CHARS:
        raise AnswerError(TOO_LONG)
    if mark in text:
        raise AnswerError(HOLDS_MARK)
    try:
        data = json.loads(text, object_pairs_hook=_unique_keys,
                          parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise AnswerError(NOT_OBJECT) from None
    if not isinstance(data, dict):
        raise AnswerError(NOT_OBJECT)
    if _holds(data, mark):  # hidden by \u escapes in the raw text
        raise AnswerError(HOLDS_MARK)
    if set(data) != set(KEYS):
        raise AnswerError(WRONG_KEYS)
    kind, chosen, priority, confidence, reason = (data[key] for key in KEYS)
    if not isinstance(kind, str) or kind not in TYPES:
        raise AnswerError(BAD_TYPE)
    if not isinstance(priority, str) or priority not in PRIORITIES:
        raise AnswerError(BAD_PRIORITY)
    if not isinstance(chosen, list) or not all(isinstance(x, str) for x in chosen):
        raise AnswerError(BAD_LABELS)
    if len(chosen) > MAX_LABELS:
        raise AnswerError(TOO_MANY_LABELS)
    if len(set(chosen)) != len(chosen):
        raise AnswerError(LABEL_TWICE)
    if not all(name in labels for name in chosen):
        raise AnswerError(FOREIGN_LABEL)
    if type(confidence) not in (int, float) or not 0 <= confidence <= 1:
        raise AnswerError(BAD_CONFIDENCE)
    if not isinstance(reason, str):
        raise AnswerError(BAD_REASON)
    if len(reason) > MAX_RAW_REASON_CHARS:
        raise AnswerError(LONG_REASON)
    return Suggestion(kind, tuple(chosen), priority, float(abs(confidence)),
                      clean_reason(reason))
