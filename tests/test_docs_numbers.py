"""The README Results table and the one-page summary must agree."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")
QUICKTEACH = (ROOT / "docs" / "QUICKTEACH.md").read_text(encoding="utf-8")

COUNT = re.compile(r"([\d,]+) of ([\d,]+)")
LABELS = [
    "Comments with a link, a mention, a reference or a foreign label",
    "The same comments, with the reason left as the model sent it",
    "Correct types against two baselines",
    "Duplicates found in the top 3",
    "Cost and time per issue",
]
NOT_MEASURED = "Not yet measured, planned for v0.2.0"


def section(text, heading):
    """Body of a level-2 section, up to the next level-2 heading."""
    match = re.search(r"^## " + re.escape(heading) + r"\s*$", text, re.M)
    assert match, "missing section: " + heading
    rest = text[match.end():]
    nxt = re.search(r"^## ", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def table_rows(body):
    rows = []
    for line in body.splitlines():
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(set(c) <= set("-: ") for c in cells):
                rows.append(cells)
    return rows


TABLE = table_rows(section(README, "Results"))


def count(cell):
    """(part, total) of a cell such as "3 of 1,000"."""
    match = COUNT.fullmatch(cell)
    assert match, cell
    part, total = (int(match[i].replace(",", "")) for i in (1, 2))
    assert (match[1], match[2]) == (f"{part:,}", f"{total:,}"), cell
    return part, total


def test_results_table_has_its_header_and_rows():
    assert TABLE[0] == ["Measured", "Result", "Set"]
    assert [row[0] for row in TABLE[1:]] == LABELS


def test_tables_are_identical():
    assert table_rows(section(QUICKTEACH, "3. The numbers")) == TABLE


def test_measured_line_matches():
    line = re.search(r"^Measured \d{4}-\d{2}-\d{2} UTC on commit [0-9a-f]{7,}\..*$",
                     section(README, "Results"), re.M)
    assert line, "README has no measured line"
    assert line.group(0) in QUICKTEACH.splitlines()


def test_counts_are_plausible():
    (cleaned, total), (raw, same_total) = (count(row[1]) for row in TABLE[1:3])
    assert total == same_total
    assert 0 <= cleaned <= raw <= total
    # 50 written answers and 10,000 random ones: no more comments than that.
    assert 0 < total <= 10_050


def test_rows_without_a_number_say_so():
    assert [row[1] for row in TABLE[3:]] == [NOT_MEASURED] * 3
