"""Shared test setup. The read-back cache is process-global, so each test starts clean."""

from __future__ import annotations

import pytest

from proofline.solana import readback_cache


@pytest.fixture(autouse=True)
def _clear_readback_cache() -> None:
    readback_cache.clear()
    yield
    readback_cache.clear()
