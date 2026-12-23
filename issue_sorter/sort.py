"""Ask about one issue, check the answer, ask once more if it was refused."""

from .answer import AnswerError, parse_answer
from .model import Outcome
from .prompt import build_prompt, issue_text, new_mark
from .providers import PROVIDER_REASONS, TOO_SLOW, ProviderError, Request

FAILED = "the provider failed"


def sort_issue(issue, labels, provider) -> Outcome:
    """ProviderMissing is not caught here: without a program nothing can work."""
    labels = tuple(labels)
    mark = new_mark()
    truncated = issue_text(issue)[2]
    why = ""
    for calls, again in enumerate((False, True), 1):
        request = Request(issue, labels, build_prompt(issue, labels, mark, again))
        try:
            text = provider(request)
        except TimeoutError:
            return Outcome(issue, None, TOO_SLOW, truncated, calls)
        except ProviderError as error:
            # Only a fixed text may go on: a provider could quote the issue.
            why = str(error) if str(error) in PROVIDER_REASONS else FAILED
            return Outcome(issue, None, why, truncated, calls)
        try:
            suggestion = parse_answer(text, labels, mark)
        except AnswerError as error:
            why = str(error)
        else:
            return Outcome(issue, suggestion, "", truncated, calls)
    return Outcome(issue, None, why, truncated, calls)
