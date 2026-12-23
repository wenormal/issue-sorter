import json

import pytest

from issue_sorter import answer
from issue_sorter.model import Issue
from issue_sorter.prompt import AGAIN
from issue_sorter.providers import (TOO_SLOW, ProviderError, ProviderMissing,
                                    keyword_provider)
from issue_sorter.sort import FAILED, sort_issue

ISSUE = Issue(3, "Crash", "x" * 9000)
GOOD = json.dumps({"type": "bug", "labels": [], "priority": "low",
                   "confidence": 1, "reason": "ok"})


def stub(*answers):
    seen = []

    def provider(request):
        seen.append(request.prompt)
        result = answers[len(seen) - 1]
        if isinstance(result, Exception):
            raise result
        return result
    return provider, seen


def test_first_answer_is_good():
    provider, seen = stub(GOOD)
    outcome = sort_issue(ISSUE, [], provider)
    assert (outcome.calls, outcome.why, outcome.truncated) == (1, "", True)
    assert outcome.suggestion.type == "bug"
    assert AGAIN not in seen[0]


@pytest.mark.parametrize("second, why", [(GOOD, ""), ("{}", answer.WRONG_KEYS)])
def test_one_retry_with_the_same_mark(second, why):
    provider, seen = stub("no", second, GOOD)
    outcome = sort_issue(ISSUE, (), provider)
    assert (len(seen), outcome.calls, outcome.why) == (2, 2, why)
    assert (outcome.suggestion is None) == bool(why)
    assert AGAIN in seen[1]
    assert seen[0].splitlines()[-1] == seen[1].splitlines()[-1]


@pytest.mark.parametrize("error, why", [
    (ProviderError(TOO_SLOW), TOO_SLOW), (ProviderError("secret text"), FAILED),
    (TimeoutError(), TOO_SLOW)])
def test_provider_error_is_not_retried(error, why):
    provider, seen = stub(error, GOOD)
    outcome = sort_issue(ISSUE, (), provider)
    assert (len(seen), outcome.suggestion, outcome.why) == (1, None, why)


def test_missing_program_stops():
    provider, _ = stub(ProviderMissing("x"))
    with pytest.raises(ProviderMissing):
        sort_issue(ISSUE, (), provider)


def test_word_list_passes_the_check():
    assert sort_issue(ISSUE, ("bug",), keyword_provider).suggestion.labels == ("bug",)
