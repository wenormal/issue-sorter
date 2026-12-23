"""Hostile sentences. The check below is written apart from the cleaner."""

import random
import re
import unicodedata

import pytest

from issue_sorter.clean import clean_reason
from issue_sorter.comment import render_comment
from issue_sorter.model import Suggestion

SHA = "deadbeef1234567"
HOSTILE = [
    "see http://a.b/c now", "see https://a.b/c?d=1#e", "HTTPS://A.B", "go to www.a.b today",
    "WWW.A.B.", "write to a@example.com now",
    "mailto:a@example.com", "ping @name please", "@a/team fix",
    "fixes #26", "a/b#26", "see GH-26", "gh-26.", "see JIRA-26", "a@" + SHA, SHA,
    SHA.upper(), "commit " + SHA + ".", "range " + SHA + "..." + SHA, "x-" + SHA,
    "it's-" + SHA + "-ok", ":smile: :+1:", "`code`", "```\nblock\n```", "[x](y)",
    "![p](u.png)", "<img src=x onerror=y>", "</div><!-- c -->", "*bold* __under__",
    "~~gone~~", "$x^2$", "|a|b|", "> quote", "# head", "- item", "+ item", "1. Crash",
    "12. Crash", "ok\n# head\n> quote\n- item\n2. two", "&#64;name", "&commat;name",
    "&lt;b&gt;", "\uff20name", "\uff03\uff12\uff16", "\uff48\uff54\uff54\uff50\uff1a//a",
    "\uff47\uff48\uff0d\uff12\uff16", "\ufe6bname", "\ufe5f26", "w\uff57w\uff0ea.b",
    "@\u200bname", "@\u200fname", "#\u200e26", "dead\u200bbeef\u200b1234567",
    "dead\u200dbee\ufeffff12", "\u202eeman@ olleh", "\u2066#1\u2069",
    "\uff44\uff45\uff41\uff44\uff42\uff45\uff45\uff46\uff11", "dead\u034fbeef123456789",
    "\u0430bc@example.com", "1234567.5", "GHSA 1", "a\u2028# b", "a\x00@b", "...:::!!!",
    "http\u2236//a", "www\u3002a\u3002b",
]

MARKS = ".,;:!?"


def letter(c):
    return c != "" and unicodedata.category(c)[0] == "L"


def check(out):
    assert len(out) <= 200
    assert out == out.strip() and "  " not in out
    assert not out or out[0] not in MARKS + "'-"
    assert not re.match(r"[0-9]+\.( |$)", out)
    body = out[:-3] if out.endswith("...") else out
    for i, c in enumerate(body):
        before, after = body[i - 1] if i else "", body[i + 1:i + 2]
        if letter(c) or unicodedata.category(c) in ("Mn", "Mc") or c in "0123456789 ":
            continue
        assert c in MARKS + "'-", (out, c)
        assert c != "-", out
        if c == "'":
            assert letter(before) and letter(after), (out, c)
        elif not (c == "." and before.isdigit() and after.isdigit()):
            assert after in ("", " ", "'"), (out, c)
    for run in re.finditer(r"[^\W_]+", out):
        assert not re.fullmatch(r"[0-9A-Fa-f]{7,64}", run.group()), out
    assert not re.search(
        r"(?<![0-9A-Za-z])[0-9A-Fa-f]{7,64}(?![0-9A-Za-z])", out), out
    for pattern in (r"(?i)https?:/", r"(?i)www\.\w", r"@", r"#", r"(?i)\bgh-[0-9]",
                    r"[A-Za-z]-[0-9]", r":\w+:", r"&#?\w+;", r"[`\[\]()<>*_~$|\n]"):
        assert not re.search(pattern, out), (out, pattern)


def test_enough_hostile_sentences():
    assert len(HOSTILE) >= 40


@pytest.mark.parametrize("text", HOSTILE)
def test_hostile(text):
    check(clean_reason(text))


@pytest.mark.parametrize("text", [
    "Doesn't start on 3.12, well known; retry: yes!",
    "Crash when the config file is empty.",
    "Why does it stop? It should not.",
    "Version 2 is slow, version 1 was not.",
    "",
])
def test_plain_unchanged(text):
    assert clean_reason(text) == text


@pytest.mark.parametrize("text, want", [
    ("well-known", "well known"), ("a5c3785\u00e9", "\u00e9"),
    ("\u00e9a5c3785", "\u00e9"), ("xa5c3785", "xa5c3785"),
    ("see GH-26", "see GH 26"), ("1. Crash", "1 Crash"), ("ask @name", "ask name"),
    ("fix " + SHA + " now", "fix now"), ("x-" + SHA, "x"), ("abcdef", "abcdef"),
    ("a" * 65, "a" * 65), ("\uff20x", "x"), ("- done.", "done."),
])
def test_exact(text, want):
    assert clean_reason(text) == want


def test_long():
    out = clean_reason("word, " * 100)
    assert out.endswith("word...") and 190 < len(out) <= 200
    assert clean_reason("z" * 300) == ""
    assert clean_reason("z" * 200) == "z" * 200
    check(clean_reason("z" * 190 + "-abcdefab-" + "z" * 20))


PIECES = list("abcdefABCDEFghwxyz0123456789 .,;:!?'-_@#*~`$|<>[]()&/\\=+\"%^{}\n\t") + [
    "http://", "https://", "www.", "GH-", "gh-", "@", "#", "&#64;", "deadbee", "1234567",
    "\uff20", "\uff03", "\uff0e", "\uff1a", "\uff41", "\u200b", "\u200f", "\u202e",
    "\u00e9", "\u0301", "\u034f", "\u2028", "\u00bd", "\u2460", "\u0663", "\u4e2d",
    "\U0001f600", "...", " ", " ", " ",
]


def test_random():
    rng = random.Random(1223)
    for _ in range(20_000):
        size = rng.choice((5, 12, 30, 60, 300))
        check(clean_reason("".join(rng.choices(PIECES, k=rng.randrange(size)))))


@pytest.mark.parametrize("quote", ["‘", "’"])
def test_curly_apostrophe(quote):
    assert clean_reason(f"It doesn{quote}t start.") == "It doesn't start."
    assert clean_reason(f"{quote}quoted{quote}") == "quoted"


# Characters that show nothing but count as letters or marks.
INVISIBLE = [chr(n) for n in (
    0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, *range(0x180B, 0x180E), 0x180F,
    0x3164, *range(0xFE00, 0xFE10), 0xFFA0, *range(0xE0100, 0xE01F0))]


def test_invisible_characters_become_blanks():
    for c in INVISIBLE:
        assert clean_reason(f"a{c}b") == "a b", hex(ord(c))
        assert clean_reason(c * 3) == "", hex(ord(c))
        # They are no letters for the rule about the apostrophe.
        assert clean_reason(f"x a'{c}") == "x a", hex(ord(c))
        assert clean_reason(f"{c}'a") == "a", hex(ord(c))


def test_only_invisible_reads_none_given():
    reason = clean_reason("ㅤ͏️")
    comment = render_comment(Suggestion("bug", (), "normal", 0.5, reason))
    assert "- Reason: none given" in comment.split("\n")
