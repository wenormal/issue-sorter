"""The reason is the only free text of a model that anybody sees.

GitHub turns many patterns into links, mentions, pictures or markup. So nothing
is searched for and removed. Only what is listed here is kept.
"""

import re
import unicodedata

MAX_REASON_CHARS = 200
_DIGITS = "0123456789"
_APOSTROPHES = str.maketrans("\u2018\u2019", "''")
# These show nothing, but Unicode counts them as letters or marks.
_INVISIBLE = frozenset(map(chr, (
    0x034F, 0x115F, 0x1160, 0x17B4, 0x17B5, *range(0x180B, 0x180E), 0x180F,
    0x3164, *range(0xFE00, 0xFE10), 0xFFA0, *range(0xE0100, 0xE01F0))))


def _is_letter(c: str) -> bool:
    return (c != "" and c not in _INVISIBLE
            and unicodedata.category(c).startswith("L"))


def _is_digit(c: str) -> bool:
    return c != "" and c in _DIGITS


def _keep(text: str) -> str:
    """Return text of the same length with every unwanted character as a blank."""
    out = []
    for i, c in enumerate(text):
        before = text[i - 1] if i else ""
        after = text[i + 1:i + 2]
        keep = (
            _is_digit(c)
            or _is_letter(c)
            or (c not in _INVISIBLE and unicodedata.category(c) in ("Mn", "Mc"))
            or (c in ".,;:!?" and (after in ("", "'") or after.isspace()))
            or (c == "." and _is_digit(before) and _is_digit(after))
            or (c == "'" and _is_letter(before) and _is_letter(after))
        )
        out.append(c if keep else " ")
    return "".join(out)


def _drop_hashes(text: str) -> str:
    """Blank every run of 7 to 64 hex digits that stands alone: a commit id."""
    def swap(match):
        run = match.group()
        beside = (text[match.start() - 1:match.start()], text[match.end():match.end() + 1])
        # Only an ASCII neighbour counts: an accented letter does not save a run.
        alone = not any(c.isascii() and c.isalnum() for c in beside)
        return " " if alone and 7 <= len(run) <= 64 else run
    return re.sub("[0-9A-Fa-f]+", swap, text)


def clean_reason(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(_APOSTROPHES)
    # The second pass catches a mark that lost its neighbour with a dropped run.
    text = _keep(_drop_hashes(_keep(text)))
    text = " ".join(text.split()).lstrip(" .,;:!?'-")
    text = re.sub(r"^([0-9]+)\.(?= |$)", r"\1", text)
    if len(text) <= MAX_REASON_CHARS:
        return text
    # Cut at a blank only: cutting inside a word could make a new commit id.
    end = text.rfind(" ", 0, MAX_REASON_CHARS - 2)
    head = text[:max(end, 0)].rstrip(" .,;:!?")
    return head + "..." if head else ""
