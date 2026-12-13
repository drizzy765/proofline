"""Shared human-facing timestamp formatter."""

from __future__ import annotations

from datetime import UTC, datetime

from proofline.timestamps import (
    format_block_time,
    format_iso_stamp,
    format_stamp,
    format_utc,
    iso_from_epoch,
    iso_utc,
    parse_iso,
)


def test_format_utc_is_absolute_english() -> None:
    value = datetime(2026, 12, 5, 13, 24, 50, tzinfo=UTC)
    assert format_utc(value) == "5 Dec 2026, 13:24 UTC"


def test_format_stamp_adds_relative_age() -> None:
    now = datetime(2026, 12, 13, 9, 12, tzinfo=UTC)
    value = datetime(2026, 12, 5, 13, 24, 50, tzinfo=UTC)
    assert format_stamp(value, now) == "5 Dec 2026, 13:24 UTC (7 days ago)"


def test_format_iso_stamp_parses_z_and_rejects_garbage() -> None:
    now = datetime(2026, 12, 13, 9, 12, tzinfo=UTC)
    assert format_iso_stamp("2026-12-05T13:24:50Z", now) == "5 Dec 2026, 13:24 UTC (7 days ago)"
    assert format_iso_stamp("not-a-date", now) == ""


def test_parse_iso_accepts_z_and_offset() -> None:
    zulu = parse_iso("2026-12-05T13:24:50Z")
    offset = parse_iso("2026-12-05T13:24:50+00:00")
    assert zulu is not None and offset is not None
    assert zulu == offset
    assert iso_utc(zulu) == "2026-12-05T13:24:50Z"


def test_format_block_time_matches_format_stamp() -> None:
    now = datetime(2026, 12, 12, 16, 0, tzinfo=UTC)
    value = datetime(2026, 12, 6, 14, 31, tzinfo=UTC)
    epoch = int(value.timestamp())
    assert format_block_time(epoch, now) == format_stamp(value, now)
    assert iso_from_epoch(epoch) == "2026-12-06T14:31:00Z"
