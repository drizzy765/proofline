"""Plain-agent baseline. Returns the model text and does not check it.

The later demo pair uses this path. This function does not write a log file.
"""

from __future__ import annotations


def run_baseline(text_from_model: str) -> str:
    """Return ``text_from_model`` unchanged."""
    return text_from_model
