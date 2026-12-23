import issue_sorter


def test_exports():
    for name in issue_sorter.__all__:
        assert hasattr(issue_sorter, name)
    assert issue_sorter.__version__ == "0.1.0"
