"""Suggest a type, labels and a priority for GitHub issues."""

from .comment import render_comment
from .model import Issue, Outcome, Suggestion
from .sort import sort_issue

__version__ = "0.1.0"
__all__ = ["Issue", "Suggestion", "Outcome", "sort_issue", "render_comment",
           "__version__"]
