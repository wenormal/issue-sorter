"""Who answers the prompt: a fixed word list, or a program that the user names.

A provider is any callable that takes a Request and returns the answer text.
Every answer goes through the same check, also the one of the word list.
"""

import json
import os
import re
import selectors
import shlex
import signal
import subprocess
import time
from dataclasses import dataclass

from .model import TYPES, Issue
from .prompt import issue_text

MAX_OUTPUT_BYTES = 1_000_000
TOO_SLOW = "the program ran out of time"
BAD_EXIT = "the program ended with an error"
TOO_MUCH = "the program wrote more than 1,000,000 bytes"
PROVIDER_REASONS = (TOO_SLOW, BAD_EXIT, TOO_MUCH)


class ProviderError(Exception):
    """This answer failed. The next issue may work."""


class ProviderMissing(Exception):
    """The program cannot be started at all. Stop everything."""


@dataclass(frozen=True)
class Request:
    issue: Issue
    labels: tuple[str, ...]
    prompt: str


WORDS = {
    "bug": ("crash", "crashes", "crashed", "error", "errors", "fails", "failed",
            "failure", "broken", "bug", "exception", "traceback", "wrong",
            "regression", "data loss", "security", "hangs", "freezes"),
    "feature": ("feature", "add", "support", "request", "enhancement", "wish",
                "allow", "would be nice", "option", "improve"),
    "question": ("how", "question", "why", "is it possible", "can i", "help"),
    "docs": ("docs", "documentation", "readme", "typo", "spelling", "docstring",
             "tutorial", "example"),
}
TYPE_NAMES = {
    "bug": ("bug", "defect"),
    "feature": ("enhancement", "feature", "feature request"),
    "question": ("question", "support"),
    "docs": ("documentation", "docs"),
}
HIGH_WORDS = ("crash", "crashes", "crashed", "data loss", "security", "regression")


def _hits(word: str, text: str) -> int:
    """How often the word or phrase stands in the text as whole words."""
    return len(re.findall(rf"(?<!\w){re.escape(word)}(?!\w)", text))


def _last_part(label: str) -> str:
    """The name behind a prefix such as "type:" or "kind/"."""
    return re.split("[:/]", label)[-1].strip().casefold()


def _pick_labels(kind, labels, text) -> list[str]:
    chosen = [name for name in labels if _last_part(name) in TYPE_NAMES[kind]][:1]
    found = []
    for name in labels:
        part = _last_part(name)
        count = _hits(part, text) if len(part) >= 3 else 0
        if count and name not in chosen:
            found.append((count, name))
    found.sort(key=lambda item: -item[0])  # stable: then the order in the file
    return (chosen + [name for _, name in found])[:3]


def keyword_provider(request: Request) -> str:
    """The simple baseline without any model."""
    title, body, _ = issue_text(request.issue)
    title, body = title.casefold(), body.casefold()
    score = {kind: sum(3 * _hits(w, title) + _hits(w, body) for w in WORDS[kind])
             for kind in TYPES}
    total = sum(score.values())
    text = f"{title}\n{body}"
    if total:
        kind = max(TYPES, key=score.get)  # a tie goes to the earlier type
        confidence = round(min(score[kind] / total, 0.9), 2)
        found = [w for w in WORDS[kind] if _hits(w, text)][:3]
        reason = f"Words found: {', '.join(found)}."
    else:
        kind, confidence, reason = "question", 0.3, "No known word was found."
    if any(_hits(w, text) for w in HIGH_WORDS):
        priority = "high"
    elif kind == "docs" or _hits("typo", text) or _hits("docs", text):
        priority = "low"
    else:
        priority = "normal"
    return json.dumps({
        "type": kind, "labels": _pick_labels(kind, request.labels, text),
        "priority": priority, "confidence": confidence, "reason": reason})


class CommandProvider:
    """Run a program: the prompt on standard input, the answer on standard output.

    No shell is used, and no text of an issue ever stands in the command line.
    """

    def __init__(self, command: str, timeout: float = 60):
        try:
            self.argv = shlex.split(command)
        except ValueError:
            self.argv = []
        self.timeout = timeout

    def __call__(self, request: Request) -> str:
        if not self.argv:
            raise ProviderMissing("the command is empty or has an open quote")
        try:
            process = subprocess.Popen(
                self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, start_new_session=True)
        except (OSError, ValueError):
            raise ProviderMissing("the program cannot be started") from None
        done = False
        try:
            deadline = time.monotonic() + self.timeout
            data = request.prompt.encode("utf-8", "replace")
            output = _exchange(process, data, deadline)
            try:
                code = process.wait(max(0, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                raise ProviderError(TOO_SLOW) from None
            done = True
        finally:
            if not done:
                _stop_group(process)
            process.stdin.close()
            process.stdout.close()
        if code != 0:
            raise ProviderError(BAD_EXIT)
        return output.decode("utf-8", "replace")


def _exchange(process, data: bytes, deadline: float) -> bytes:
    """Write the input and read the output, with a limit on time and size."""
    output, sent = bytearray(), 0
    with selectors.DefaultSelector() as selector:
        os.set_blocking(process.stdin.fileno(), False)
        selector.register(process.stdin, selectors.EVENT_WRITE)
        selector.register(process.stdout, selectors.EVENT_READ)
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                raise ProviderError(TOO_SLOW)
            for key, _ in selector.select(left):
                if key.fileobj is process.stdin:
                    try:
                        sent += os.write(key.fd, data[sent:sent + 65536])
                    except BlockingIOError:
                        continue
                    except OSError:  # the program closed its input
                        sent = len(data)
                    if sent >= len(data):
                        selector.unregister(process.stdin)
                        process.stdin.close()
                else:
                    chunk = os.read(key.fd, 65536)
                    if not chunk:
                        selector.unregister(process.stdout)
                    output += chunk
                    if len(output) > MAX_OUTPUT_BYTES:
                        raise ProviderError(TOO_MUCH)
    return bytes(output)


def _stop_group(process) -> None:
    """Stop the program and everything it started in its process group."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    process.wait()
