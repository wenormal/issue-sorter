from importlib import resources

from issue_sorter.model import Issue
from issue_sorter.prompt import (AGAIN, MAX_ISSUE_CHARS, build_prompt, issue_text,
                                 new_mark)


def test_prompt_holds_the_parts():
    prompt = build_prompt(Issue(1, "A title", "A body"), ("area: x", 'q"'), "M")
    schema = resources.files("issue_sorter").joinpath("schema.json").read_text("utf-8")
    assert schema in prompt
    assert '["area: x", "q\\""]' in prompt
    assert "BEGIN ISSUE M\nTitle: A title\n\nA body\nEND ISSUE M\n" in prompt
    assert AGAIN not in prompt
    assert AGAIN in build_prompt(Issue(1, "t", ""), (), "M", again=True)


def test_cut():
    title, body, cut = issue_text(Issue(1, "t" * 100, "b" * 7900))
    assert (len(title), len(body), cut) == (100, 7900, False)
    title, body, cut = issue_text(Issue(1, "t" * 100, "b" * 7901))
    assert (len(title) + len(body), cut) == (MAX_ISSUE_CHARS, True)
    title, body, cut = issue_text(Issue(1, "t" * 301, ""))
    assert (len(title), cut) == (300, True)
    assert issue_text(Issue(1, "", "\r\n" * 8000))[2] is False
    assert issue_text(Issue(1, "", "\r\n" * 9000))[2] is True


def test_mark():
    assert len(new_mark()) == 32
    int(new_mark(), 16)
