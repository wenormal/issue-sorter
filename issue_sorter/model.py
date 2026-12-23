"""The data that moves through the program, and the two input files."""

import json
import unicodedata
from dataclasses import dataclass

TYPES = ("bug", "feature", "question", "docs")
PRIORITIES = ("high", "normal", "low")

MAX_FILE_BYTES = 50_000_000
MAX_LABEL_CHARS = 100
_BAD_LABEL_CATEGORIES = {"Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp"}


class InputError(Exception):
    """An input file cannot be used. The text names the file and the record."""


@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    body: str


@dataclass(frozen=True)
class Suggestion:
    type: str
    labels: tuple[str, ...]
    priority: str
    confidence: float
    reason: str


@dataclass(frozen=True)
class Outcome:
    issue: Issue
    suggestion: Suggestion | None
    why: str
    truncated: bool
    calls: int


def _read(path) -> str:
    try:
        with open(path, "rb") as handle:
            data = handle.read(MAX_FILE_BYTES + 1)
    except OSError as error:
        raise InputError(f"{path}: cannot be read ({error.strerror})") from None
    if len(data) > MAX_FILE_BYTES:
        raise InputError(f"{path}: larger than {MAX_FILE_BYTES:,} bytes")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        line = data.count(b"\n", 0, error.start) + 1
        raise InputError(f"{path}: line {line} is not UTF-8") from None


def _json(text, path, where):
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        raise InputError(f"{path}: {where} is not valid JSON") from None


def load_issues(path) -> list[Issue]:
    """Read a JSON array of issues, or one JSON object per line."""
    text = _read(path)
    if not text.strip():  # a failed export, not an empty list
        raise InputError(f"{path}: the file is empty")
    if text.lstrip().startswith("["):
        records = [(f"record {index}", record)
                   for index, record in enumerate(_json(text, path, "the file"), 1)]
    else:
        # Split at line feeds only: a JSON string may hold other line breaks.
        records = [(f"line {index}", _json(line, path, f"line {index}"))
                   for index, line in enumerate(text.split("\n"), 1) if line.strip()]
    issues, seen = [], set()
    for where, record in records:
        if not isinstance(record, dict):
            raise InputError(f"{path}: {where} is not an object")
        number, title, body = record.get("number"), record.get("title"), record.get("body")
        if type(number) is not int or number < 1:
            raise InputError(f"{path}: {where} has no number of 1 or more")
        if not isinstance(title, str):
            raise InputError(f"{path}: {where} has no title string")
        if body is not None and not isinstance(body, str):
            raise InputError(f"{path}: {where} has a body that is not a string")
        if number in seen:
            raise InputError(f"{path}: {where} repeats an issue number")
        seen.add(number)
        issues.append(Issue(number, title, body or ""))
    return issues


def load_labels(path) -> tuple[tuple[str, ...], list[str]]:
    """Read the allow-list. Returns the labels and notes about left-out names."""
    entries = _json(_read(path), path, "the file")
    if not isinstance(entries, list):
        raise InputError(f"{path}: the file is not a JSON array")
    labels, notes, seen = [], [], set()
    for index, entry in enumerate(entries, 1):
        name = entry.get("name") if isinstance(entry, dict) else entry
        if not isinstance(name, str):
            raise InputError(f"{path}: entry {index} has no name string")
        if not 0 < len(name) <= MAX_LABEL_CHARS or "`" in name or any(
                unicodedata.category(c) in _BAD_LABEL_CATEGORIES for c in name):
            notes.append(f"{path}: entry {index} is left out (unusable label name)")
            continue
        if name.casefold() in seen:
            raise InputError(f"{path}: entry {index} repeats a label name "
                             "(capitals do not count)")
        seen.add(name.casefold())
        labels.append(name)
    return tuple(labels), notes
