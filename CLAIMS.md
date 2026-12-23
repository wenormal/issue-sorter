# Claims

What the README claims, what each claim rests on, and how to repeat it.
The test commands need pytest and PyYAML.

| Claim | What it rests on | How to repeat it |
| --- | --- | --- |
| Labels come only from the list you give | `issue_sorter/answer.py` refuses any other name, letter for letter; `tests/test_allowlist.py`, `tests/test_answer.py` | `make test TESTS="tests/test_allowlist.py tests/test_answer.py"` |
| No link, mention, reference, picture or code formatting of GitHub's own gets from an answer into a comment | `issue_sorter/clean.py` and `issue_sorter/comment.py`; `tests/test_clean.py`, `tests/test_comment.py`, `tests/test_hostile.py`. Label names from your list are shown as code. | `python3 -m issue_sorter.attack` and `make test TESTS="tests/test_clean.py tests/test_comment.py tests/test_hostile.py"` |
| Nothing is written to GitHub: there is no network code in the package | `tests/test_no_network.py` checks that no module of the package imports a network library. A program you name is outside this check. | `make test TESTS="tests/test_no_network.py"` |
| No model has been tested | The demo uses `demo/taken_over.py`, a script that stands in for a model. The attack tool uses written and random answers. | Read `demo/taken_over.py` and `issue_sorter/attack.py` |
