from issue_sorter.comment import render_comment
from issue_sorter.model import Issue, Suggestion
from issue_sorter.providers import keyword_provider
from issue_sorter.sort import sort_issue


def test_full():
    suggestion = Suggestion("bug", ("area: parser", "bug"), "normal", 0.8,
                            "Crash when the config file is empty.")
    assert render_comment(suggestion) == (
        "**Suggested by issue-sorter. A maintainer decides.**\n\n"
        "- Type: bug\n- Labels: `area: parser`, `bug`\n- Priority: normal\n"
        "- Confidence: 0.80\n- Reason: Crash when the config file is empty.")


def test_empty_and_cut():
    lines = render_comment(Suggestion("docs", (), "low", 0.0, ""), True).split("\n")
    assert len(lines) == 8
    assert lines[3] == "- Labels: none"
    assert lines[6] == "- Reason: none given"
    assert lines[7] == "- Only a part of the issue was read."


def test_hand_made_reason_is_cleaned_too():
    out = render_comment(Suggestion("bug", (), "low", 1.0, "a\n@name #1 http://x"))
    assert len(out.split("\n")) == 7
    assert "@" not in out and "#" not in out and "http:/" not in out
    assert render_comment(
        Suggestion("bug", (), "low", 1.0, "long text...")).endswith("long text...")


def test_cut_title_alone_says_a_part_was_read():
    outcome = sort_issue(Issue(1, "t" * 301, "short"), (), keyword_provider)
    assert outcome.truncated is True
    out = render_comment(outcome.suggestion, outcome.truncated)
    assert out.split("\n")[-1] == "- Only a part of the issue was read."
