import json

import pytest

from issue_sorter.model import InputError, Issue, load_issues, load_labels


def write(tmp_path, data):
    path = tmp_path / "in.json"
    path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return path


def test_array_and_lines_and_bom(tmp_path):
    want = [Issue(1, "a", ""), Issue(2, "b\u2028c", "d")]
    records = [{"number": 1, "title": "a", "body": None, "other": 5},
               {"number": 2, "title": "b\u2028c", "body": "d"}]
    lines = "\n".join(json.dumps(r, ensure_ascii=False) for r in records)
    for text in (json.dumps(records), lines, "\ufeff" + lines + "\r\n\n"):
        assert load_issues(write(tmp_path, text)) == want
    assert load_issues(write(tmp_path, "[]")) == []


@pytest.mark.parametrize("data", [
    '[{"number": true, "title": "a"}]', '[{"number": 0, "title": "a"}]',
    '[{"number": 1.5, "title": "a"}]', '[{"number": 1}]', '[{"number": 1, "title": 3}]',
    '[{"number": 1, "title": "a", "body": 3}]', '[1]', '[', '{"number": 1',
    '[{"number": 1, "title": "a"}, {"number": 1, "title": "b"}]',
    "[" * 100000, b'[{"number": 1, "title": "\xff"}]',
])
def test_bad_issues(tmp_path, data):
    with pytest.raises(InputError, match="in.json"):
        load_issues(write(tmp_path, data))


def test_too_large(tmp_path, monkeypatch):
    monkeypatch.setattr("issue_sorter.model.MAX_FILE_BYTES", 10)
    with pytest.raises(InputError, match="larger"):
        load_issues(write(tmp_path, "[" + " " * 20 + "]"))


def test_labels(tmp_path):
    bad = ["a`b", "a\nb", "a\u200bb", "a\u2028b", "a\u2029", "\ue000", "\u0378",
           "\ud800", "", "x" * 101]
    entries = [{"name": "bug", "description": "d"}, "x" * 100] + bad
    labels, notes = load_labels(write(tmp_path, json.dumps(entries)))
    assert labels == ("bug", "x" * 100)
    assert len(notes) == len(bad)
    assert "entry 3 " in notes[0]


@pytest.mark.parametrize("data", [
    '["Bug", "bug"]', '["bug", "bug"]', '[{"title": "x"}]', '[1]', '{}', 'no'])
def test_bad_labels(tmp_path, data):
    with pytest.raises(InputError, match="in.json"):
        load_labels(write(tmp_path, data))


@pytest.mark.parametrize("data", [b"", b"  \n\r\n\t\n", b"\xef\xbb\xbf", b"\xef\xbb\xbf\n"])
def test_empty_file_is_refused(tmp_path, data):
    path = tmp_path / "issues.json"
    path.write_bytes(data)
    with pytest.raises(InputError) as caught:
        load_issues(path)
    assert str(caught.value) == f"{path}: the file is empty"
    path.write_text("[]\n", "utf-8")  # an empty list stays right
    assert load_issues(path) == []
