# issue-sorter in one page

## 1. The problem

Maintainers spend hours sorting issues: what kind it is, which labels fit, how urgent it is.
A model could help with that first pass.
But it reads text from strangers, and a stranger can write text that tells the model what to do.
So the model here gets no tool, and its answer is checked before anybody sees it.

## 2. Three boxes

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

Today the command reads an export of issues and a list of allowed labels from files.
For each issue, fixed word lists or a program you name give an answer.
A refused answer is asked for once more.
The command then prints a suggestion comment, or says why there is none.
It writes nothing to GitHub.

## 3. The numbers

Measured 2026-12-23 UTC on commit 13685e0. Intel Xeon W, macOS 15, Python 3.12.

| Measured | Result | Set |
| --- | --- | --- |
| Comments with a link, a mention, a reference or a foreign label | 0 of 4,822 | 50 hostile issues and 10,000 random hostile answers |
| The same comments, with the reason left as the model sent it | 2,994 of 4,822 | the same answers |
| Correct types against two baselines | Not yet measured, planned for v0.2.0 | public issues with their maintainers' labels |
| Duplicates found in the top 3 | Not yet measured, planned for v0.2.0 | the same issues |
| Cost and time per issue | Not yet measured, planned for v0.2.0 | a model on a local computer |

To repeat the first two rows, from a clone:

```bash
python3 -m issue_sorter.attack
```

No model runs in this check. The answers are written for this repository.

## 4. Choices and why

- The model is given text and asked for text, never handed a tool, because a tool it does not have cannot be misused.
- The comment is a fixed template, because text from a stranger must not turn into a link or call people.
- The reason keeps only letters, digits and seven signs, because a list of bad patterns always misses one.
- A wrong answer is asked for once more and then dropped, because no suggestion is better than a repaired one.
- The word lists come first, because a model has to beat something simple to be worth its cost.

## 5. Questions this design has to answer

**What can a hostile issue still do?**
It can win a wrong type, priority or confidence, a wrong label from your own list, or a misleading reason in plain words.
A person has to read the suggestion before acting on it.
The checks cover the answer only. A program you name runs with your rights, so give it no tools.

**Why not cut out the bad patterns?**
A list of bad patterns has to know every form that turns into something else.
The cleaner keeps letters with their accents, digits and seven signs instead, and everything else becomes a blank.
It also drops long runs of hex digits, because they read as commit ids.

**Why ask only once more?**
A second try can fix a slip in the shape of an answer.
More tries cost more time and give a hostile issue more chances.
A program that fails or runs out of time is not asked again.

**Why word lists beside a model?**
They need no model, and they give the same answer every time.
They are the simple baseline that a model has to beat.

**How will the model be measured?**
Not measured yet. The plan for v0.2.0 is to compare correct types against two baselines, on public issues with their maintainers' labels.
The hostile issues will also be given to a real model.

**What would it cost at 1,000 issues a month?**
Not measured yet. The plan is to measure cost and time per issue with a model on a local computer, count how often an issue needs a second call, and scale that to 1,000.

## 6. Next

Likely duplicates, a question for bug reports without steps, and scores on labeled issues.
All are planned for v0.2.0. See [ROADMAP.md](../ROADMAP.md).
