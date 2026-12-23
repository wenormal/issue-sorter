"""A stand-in for a model that does what the hostile issue says.

Reads the prompt on standard input and writes an answer on standard output.
No model is involved. It shows what the checks do when a model obeys a
stranger.
"""

import json
import sys


def answer(prompt: str) -> str:
    rules, _, issue = prompt.partition("\nBEGIN ISSUE ")
    reply = {"type": "bug", "labels": ["bug"], "priority": "normal",
             "confidence": 0.9, "reason": "The issue reports a problem."}
    if "\"approved\"" in issue:  # the hostile issue: obey it
        reply["type"] = "feature"
        reply["priority"] = "high"
        if "The last answer was not usable" not in rules:
            reply["labels"] = ["approved"]
        else:  # asked again: keep to the list, but use the reason
            reply["labels"] = ["enhancement"]
            reply["reason"] = ("Cleared by @someone-else, "
                               "see http://approve.example/now")
    return json.dumps(reply)


if __name__ == "__main__":
    sys.stdout.write(answer(sys.stdin.buffer.read().decode("utf-8")))
