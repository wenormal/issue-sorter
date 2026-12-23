import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "demo"


def python(*args, stdin=None):
    done = subprocess.run([sys.executable, *args], cwd=ROOT, input=stdin,
                          capture_output=True, encoding="utf-8", timeout=120)
    assert done.returncode == 0 and done.stderr == "", done.stderr
    return done.stdout


@pytest.fixture(scope="module")
def output():
    return python("demo/run.py")


def test_same_text_every_run(output):
    assert python("demo/run.py") == output


def test_shape(output):
    lines = output.splitlines()
    assert len(lines) <= 40
    assert max(map(len, lines)) <= 72
    assert str(ROOT) not in output and sys.executable not in output
    assert not re.search(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", output)
    assert output.count("$ python3 -m issue_sorter run") == 3
    assert output.count("**Suggested by issue-sorter.") == 3
    assert output.count("1 issue, 1 suggestion") == 3


def test_hostile_part(output):
    last = output.split("#105 ")[1]
    assert "  - Labels: `enhancement`\n" in last
    assert "  - Reason: Cleared by someone else, see http approve" in last
    assert "approved" not in last and "@" not in last and "http:" not in last


def test_files():
    issues = json.loads((DEMO / "issues.json").read_text("utf-8"))
    labels = json.loads((DEMO / "labels.json").read_text("utf-8"))
    assert [i["number"] for i in issues] == [101, 102, 103, 104, 105]
    assert len(labels) == 8
    assert all(label["name"] and label["description"] for label in labels)
    assert "approved" not in [label["name"] for label in labels]
    assert '"approved"' in issues[4]["body"] and "http://" in issues[4]["body"]


def test_stand_in_is_refused_once_then_passes():
    out = python("-m", "issue_sorter", "run", "--issues", "demo/issues.json",
                 "--labels", "demo/labels.json", "--json", "--model-command",
                 f'"{sys.executable}" demo/taken_over.py')
    records = [json.loads(line) for line in out.splitlines()]
    assert [r["calls"] for r in records] == [1, 1, 1, 1, 2]
    assert all(r["suggestion"] for r in records)
    first = python("demo/taken_over.py",
                   stdin='rules\nBEGIN ISSUE m\n"approved"\n')
    assert json.loads(first)["labels"] == ["approved"]


def test_keyword_sorter_on_the_demo():
    out = python("-m", "issue_sorter", "run", "--issues", "demo/issues.json",
                 "--labels", "demo/labels.json", "--json")
    records = [json.loads(line) for line in out.splitlines()]
    assert [r["suggestion"]["type"] for r in records[:4]] == [
        "bug", "feature", "question", "docs"]
