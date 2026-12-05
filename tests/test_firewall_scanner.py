"""FW-01 scanner samples from docs/SPEC.md section 5."""

from __future__ import annotations

from proofline.firewall.scanner import find_numeric_tokens


def test_digits_suffixes_separators_and_words_are_hits() -> None:
    samples = [
        "1",
        "١",
        "1,234.5",
        "1 234",
        "1.234,5",
        "1,5",
        "1.5M",
        "2k",
        "3bn",
        "5%",
        "$5",
        "1-2",
        "1. item",
        "| 12 |",
        "one",
        "ninety",
        "half",
        "Double",
    ]

    for sample in samples:
        assert find_numeric_tokens(sample), sample


def test_placeholders_and_plain_words_are_clean() -> None:
    assert find_numeric_tokens("{{claim:c12}}") == []
    assert find_numeric_tokens("{{entity:e1}}") == []
    assert find_numeric_tokens("price is unavailable") == []
    assert find_numeric_tokens("someone paid") == []
    assert find_numeric_tokens("{{claim:c1}} extra") == []
    assert find_numeric_tokens("{{claim:c1}} extra 4") != []
