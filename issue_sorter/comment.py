"""The comment is a fixed template. Only five checked values go into it."""

from .clean import clean_reason


def _safe_reason(reason: str) -> str:
    """Clean once more, so that this file is safe to read on its own."""
    if reason.endswith("..."):  # the mark of a cut reason
        return clean_reason(reason[:-3]) + "..."
    return clean_reason(reason)


def render_comment(suggestion, truncated=False) -> str:
    # A label holds no backtick and no line break (see load_labels), so it
    # cannot leave its code span.
    labels = ", ".join(f"`{name}`" for name in suggestion.labels)
    lines = [
        "**Suggested by issue-sorter. A maintainer decides.**",
        "",
        f"- Type: {suggestion.type}",
        f"- Labels: {labels or 'none'}",
        f"- Priority: {suggestion.priority}",
        f"- Confidence: {suggestion.confidence:.2f}",
        f"- Reason: {_safe_reason(suggestion.reason) or 'none given'}",
    ]
    if truncated:
        lines.append("- Only a part of the issue was read.")
    return "\n".join(lines)
