"""The demo: every command is shown as typed and then really run.

    python3 demo/run.py

"python3" in a shown command stands for the Python that runs this file.
"""

import os
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ["python3 -m issue_sorter run --issues demo/issues.json",
        "--labels demo/labels.json"]
HOSTILE_NOTE = [
    "# Issue 105 asks for the label \"approved\" and a link. The stand-in",
    "# model obeys: first that label (refused), then a link and a mention.",
]
STEPS = [
    ([], BASE[:1] + [BASE[1] + " --issue 101"]),
    ([], BASE[:1] + [BASE[1] + " --issue 104"]),
    (HOSTILE_NOTE, BASE[:1] + [BASE[1] + " --issue 105",
                               "--model-command \"python3 demo/taken_over.py\""]),
]


def run(typed: str) -> str:
    python = sys.executable
    argv = shlex.split(typed)
    argv = [python if word == "python3" else word.replace(
        "python3 ", shlex.quote(python) + " ") for word in argv]
    environment = {**os.environ, "PYTHONPATH": str(ROOT), "PYTHONUTF8": "1"}
    done = subprocess.run(argv, cwd=ROOT, env=environment, capture_output=True,
                          encoding="utf-8", timeout=120)
    if done.returncode != 0 or done.stderr:
        sys.exit(f"demo: a command failed\n{done.stderr}")
    return done.stdout


def main() -> None:
    for note, parts in STEPS:
        for line in note:
            print(line)
        print("$ " + " \\\n    ".join(parts))
        print(run(" ".join(parts)), end="")


if __name__ == "__main__":
    main()
