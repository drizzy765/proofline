"""Find numeric tokens in memo template text.

Placeholders ``{{claim:id}}`` and ``{{entity:id}}`` are ignored, including the
digits inside them. Every other Unicode digit, number word, and numbered list
marker is a hit. The scanner does not look at substituted display text.
"""

from __future__ import annotations

import re
import unicodedata

_PLACEHOLDER = re.compile(r"\{\{(?:claim|entity):[A-Za-z0-9_]+\}\}")
_NUMBER_WORDS = (
    "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|"
    "fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|"
    "fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|"
    "trillion|half|double|triple"
)
_WORD = re.compile(rf"\b(?:{_NUMBER_WORDS})\b", re.IGNORECASE)


def find_numeric_tokens(text: str) -> list[str]:
    """Return each numeric token outside placeholders, in reading order."""
    masked = _PLACEHOLDER.sub(" ", text)
    hits = [match.group(0) for match in _WORD.finditer(masked)]
    hits.extend(char for char in masked if unicodedata.category(char) == "Nd")
    return hits
