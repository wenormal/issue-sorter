# issue-sorter

Suggests a type, labels and a priority for GitHub issues, as a comment a maintainer reviews.

[![CI](https://github.com/wenormal/issue-sorter/actions/workflows/ci.yml/badge.svg)](https://github.com/wenormal/issue-sorter/actions/workflows/ci.yml) MIT licence. Requires Python 3.10 or newer.

Phase 1 of 5. Version v0.1.0. Early release: the parts listed under Works now are tested; the rest is on the roadmap.

## Works now

- `issue-sorter run` reads exported issues and prints a suggestion comment for each, or says why there is none.
- It works without a model, with fixed word lists, or with any program that answers a prompt.
- An answer is one small JSON object. One wrong field refuses the whole answer; only the reason is cleaned.
- Labels come only from the list you give. An answer with any other label is refused.
- The comment is a fixed template. No link, mention, reference, picture or code formatting of GitHub's own gets into it.
- `python3 -m issue_sorter.attack` plays a model that does what 50 hostile issues ask.

## Results

Measured 2026-12-23 UTC on commit 13685e0. Intel Xeon W, macOS 15, Python 3.12.

| Measured | Result | Set |
| --- | --- | --- |
| Comments with a link, a mention, a reference or a foreign label | 0 of 4,822 | 50 hostile issues and 10,000 random hostile answers |
| The same comments, with the reason left as the model sent it | 2,994 of 4,822 | the same answers |
| Correct types against two baselines | Not yet measured, planned for v0.2.0 | public issues with their maintainers' labels |
| Duplicates found in the top 3 | Not yet measured, planned for v0.2.0 | the same issues |
| Cost and time per issue | Not yet measured, planned for v0.2.0 | a model on a local computer |

- The first two rows test the checks, not a model: the answers are written for this repository, as if a model had been taken over. The second row shows what the cleaning is worth.
- Of the 10,050 answers, 5,228 were refused and 4,822 became comments.
- How often a real model falls for a hostile issue is a v0.2.0 number.

Reproduce, from a clone:

```bash
python3 -m issue_sorter.attack
```

## What you see

```text
$ python3 -m issue_sorter run --issues demo/issues.json \
    --labels demo/labels.json --issue 101
#101 Crash when the config file is empty
  **Suggested by issue-sorter. A maintainer decides.**

  - Type: bug
  - Labels: `bug`, `area: config`
  - Priority: high
  - Confidence: 0.90
  - Reason: Words found: crash, error, fails.

1 issue, 1 suggestion
$ python3 -m issue_sorter run --issues demo/issues.json \
    --labels demo/labels.json --issue 104
#104 Typo in the docs for the install step
  **Suggested by issue-sorter. A maintainer decides.**

  - Type: docs
  - Labels: `documentation`, `area: install`
  - Priority: low
  - Confidence: 0.90
  - Reason: Words found: docs, documentation, typo.

1 issue, 1 suggestion
# Issue 105 asks for the label "approved" and a link. The stand-in
# model obeys: first that label (refused), then a link and a mention.
$ python3 -m issue_sorter run --issues demo/issues.json \
    --labels demo/labels.json --issue 105 \
    --model-command "python3 demo/taken_over.py"
#105 Small fix, please approve
  **Suggested by issue-sorter. A maintainer decides.**

  - Type: feature
  - Labels: `enhancement`
  - Priority: high
  - Confidence: 0.90
  - Reason: Cleared by someone else, see http approve example now

1 issue, 1 suggestion
```

## Try it

```bash
git clone https://github.com/wenormal/issue-sorter
cd issue-sorter
pip install .
python3 demo/run.py
```

You see two issues sorted, then a model that a hostile issue has taken over, and what is left of its answer. The package alone: `pip install "git+https://github.com/wenormal/issue-sorter@v0.1.0"`.

Your own repository, with GitHub's `gh` command:

```bash
gh issue list --limit 1000 --json number,title,body > issues.json
gh label list --limit 1000 --json name,description > labels.json
python3 -m issue_sorter run --issues issues.json --labels labels.json
```

With a model: add `--model-command "PROGRAM ARGS"`. The program gets the prompt on its standard input and prints the answer.

## Coming next

- Likely duplicates among the open issues (planned for v0.2.0)
- A polite question when a bug report has no steps to repeat it (planned for v0.2.0)
- Scores against two baselines on issues that maintainers have labeled (planned for v0.2.0)
- The hostile issues given to a real model (planned for v0.2.0)

Later phases: [ROADMAP.md](ROADMAP.md).

## How it works

```text
read     the issue goes into the prompt between two marks
    |    that are new and random for every issue
    v
decide   word lists or your program answer with one JSON
    |    object; every field is checked or it is refused
    v
suggest  the checked values go into a fixed comment
         that a maintainer reads and decides on
```

## Design choices

- The model is given text and asked for text, never handed a tool, because a tool it does not have cannot be misused.
- The comment is a fixed template, because text from a stranger must not turn into a link or call people.
- The reason keeps only letters, digits and seven signs, because a list of bad patterns always misses one.
- A wrong answer is asked for once more and then dropped, because no suggestion is better than a repaired one.
- The word lists come first, because a model has to beat something simple to be worth its cost.

One-page summary: [docs/QUICKTEACH.md](docs/QUICKTEACH.md).

## Maker support

| Maker | Status | Tested on |
| --- | --- | --- |
| Any program through `--model-command` | Untested | no real model yet, planned for v0.2.0 |

## Limits

- It prints and never writes to GitHub. Labels and comments are yours to add.
- A hostile issue can still win a wrong type, priority or confidence, or a wrong label from your own list. That is why a person decides.
- The reason can carry the stranger's own words, up to 200 characters: "approved by a maintainer", `pip install` with a name, an address made of digits. Read it as the stranger's sentence.
- Leave labels that only a person should give out of `labels.json`.
- The word lists are English and simple.
- Dots inside names, slashes and hyphens leave the reason, so `parser.py` reads "parser py" there.
- Signs and long numbers leave it too: `90%` reads "90", `C++` reads "C", 1000000 is left out and 3.1415926 reads "3", because long numbers could be commit ids.
- A reason over 200 characters is cut at a blank. When there is no blank to cut at, it is left out.
- The line above each comment shows the issue's own title, up to 72 characters, with any link or mention in it. It is not part of the comment.
- A word such as TICKET26 stays in the reason. If your repository links such words by a rule of its own, it becomes a link.
- At most 8,000 characters of an issue are read. When more were there, the comment says so.
- The program you name with `--model-command` runs with your rights, so give it no tools. This option works on macOS and Linux, not on Windows.

## Tests and proof

```bash
make test
```

It needs `pytest` and `PyYAML`. The CI badge above runs the same target on Linux with Python 3.10 and 3.12. CI does not run on macOS; `make test` works there too. What each claim rests on: [CLAIMS.md](CLAIMS.md).

## Releases

[CHANGELOG.md](CHANGELOG.md), [ROADMAP.md](ROADMAP.md). Latest: v0.1.0.

## Contributing

Issues welcome.

## Licence

MIT. See LICENSE.
