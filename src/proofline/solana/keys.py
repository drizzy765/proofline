"""Load the anchor keypair from a file outside the repo.

The Solana CLI writes a JSON array of 64 bytes. This module returns a keypair
and its public key. It does not log the file contents.
"""

from __future__ import annotations

import json
from pathlib import Path

from solders.keypair import Keypair


class KeyLoadError(Exception):
    """The anchor keypair file cannot be used. The message has no key material."""


def load_keypair(path: Path) -> Keypair:
    """Load a CLI keypair file.

    Raises ``KeyLoadError`` when the file is missing, not JSON, or not 64 bytes.
    The underlying parse error is discarded so a bad file cannot leak into logs.
    """
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise KeyLoadError("anchor keypair file is not readable") from None
    if (
        not isinstance(parsed, list)
        or len(parsed) != 64
        or any(isinstance(item, bool) or not isinstance(item, int) for item in parsed)
        or any(item < 0 or item > 255 for item in parsed)
    ):
        raise KeyLoadError("anchor keypair file is not a 64-byte key")
    return Keypair.from_bytes(bytes(parsed))


def public_key(keypair: Keypair) -> str:
    """Base58 public key. This is the value that may be published."""
    return str(keypair.pubkey())
