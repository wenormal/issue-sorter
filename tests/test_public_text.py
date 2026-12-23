"""Style of every tracked text file: no path of somebody's home folder, no long
dash, no emoji."""

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Built from parts, so that this file passes its own check.
HOME_PATHS = ["/Us" + "ers/", "~" + "/"]

# Long dashes and emoji ranges. Joiners and variation selectors are not
# listed: the evasion tests use them on purpose, and real emoji are caught.
LONG_DASHES = [chr(0x2014), chr(0x2013)]
EMOJI_RANGES = [
    (0x1F000, 0x1FAFF),
    (0x2600, 0x27BF),
    (0x2B00, 0x2BFF),
]


def tracked_text_files():
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8")
    files = []
    for name in filter(None, out.split("\0")):
        path = ROOT / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue  # binary file
        files.append((name, text))
    return files


def problems(text):
    found = []
    for path in HOME_PATHS:
        if path in text:
            found.append(("home path", path))
    for dash in LONG_DASHES:
        if dash in text:
            found.append(("style", "long dash U+%04X" % ord(dash)))
    for ch in text:
        if any(lo <= ord(ch) <= hi for lo, hi in EMOJI_RANGES):
            found.append(("style", "emoji U+%04X" % ord(ch)))
            break
    return found


FILES = tracked_text_files()


def test_there_are_files_to_check():
    names = [n for n, _ in FILES]
    assert "Makefile" in names and "tests/test_public_text.py" in names


@pytest.mark.parametrize("name, text", FILES, ids=[n for n, _ in FILES])
def test_file_keeps_to_the_style(name, text):
    assert problems(text) == []


@pytest.mark.parametrize(
    "sample, rule",
    [
        ("see /Us" + "ers/someone/x", "home path"),
        ("cp a ~" + "/b", "home path"),
        ("a " + chr(0x2014) + " b", "style"),
        ("a " + chr(0x2013) + " b", "style"),
        ("done " + chr(0x1F600), "style"),
    ],
)
def test_checker_catches_each_rule(sample, rule):
    assert rule in {r for r, _ in problems(sample)}


def test_checker_leaves_plain_text_alone():
    assert problems("Move files to trash/ with $HOME/ and " + "/" + "home" + "/user/ paths. 2026-12-21.") == []
