"""Build /proof rows from saved bundle files.

The function reads the files. It does not call Solana, and it does not copy
memo figures into the row.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from proofline.api.recorded import display_title, name_symbol
from proofline.solana import messages
from proofline.timestamps import iso_from_epoch


class UnknownClusterError(Exception):
    """The anchor names a cluster with no Explorer URL."""


class ProofPageError(Exception):
    """A bundle file cannot be listed. The message has no claim values."""


class ProofRow(BaseModel):
    """One anchored memo on the proof page."""

    model_config = ConfigDict(extra="forbid")

    report_id: str
    subject_id: str
    name: str | None = None
    symbol: str | None = None
    title: str | None = None
    bundle_hash: str
    signature: str
    cluster: str
    slot: int | None = None
    block_time: int | None = None
    block_time_text: str | None = None
    block_time_iso: str | None = None
    explorer_url: str
    verify_command: str


def proof_rows(directory: Path) -> list[ProofRow]:
    """Return one row per bundle file that contains an anchor object.

    A file with no anchor is skipped. An unknown cluster raises
    ``UnknownClusterError``. A file that is not JSON, or an anchor that is
    not an object, raises ``ProofPageError``.
    """
    if not directory.is_dir():
        return []
    rows: list[ProofRow] = []
    for path in sorted(directory.glob("*.json")):
        document = _load(path)
        anchor = document.get("anchor")
        if anchor is None:
            continue
        if not isinstance(anchor, dict):
            raise ProofPageError("anchor is not an object")
        rows.append(_row(document, anchor, path.name))
    return rows


def load_document(report_id: str, directory: Path) -> dict[str, object]:
    """Return the bundle whose ``bundle_id`` is ``report_id``.

    Raises ``ProofPageError`` when no file matches, more than one matches,
    or a file is not JSON.
    """
    if not directory.is_dir():
        raise ProofPageError("bundle is missing")
    found: dict[str, object] | None = None
    for path in sorted(directory.glob("*.json")):
        document = _load(path)
        if document.get("bundle_id") != report_id:
            continue
        if found is not None:
            raise ProofPageError("more than one bundle uses this report id")
        found = document
    if found is None:
        raise ProofPageError("bundle is missing")
    return found


def explorer_url(cluster: str, signature: str) -> str:
    """Return the Explorer URL used by the anchor scripts.

    Mainnet has no cluster query. Devnet adds ``?cluster=devnet``.
    """
    if cluster == "mainnet-beta":
        return f"https://explorer.solana.com/tx/{signature}"
    if cluster == "devnet":
        return f"https://explorer.solana.com/tx/{signature}?cluster=devnet"
    raise UnknownClusterError("cluster is unknown")


def _row(document: dict[str, object], anchor: dict[str, object], filename: str) -> ProofRow:
    cluster = _text(anchor, "cluster")
    signature = _text(anchor, "signature")
    subject_id = _subject_id(document)
    named = name_symbol(subject_id)
    slot = anchor.get("slot")
    block_time = anchor.get("block_time")
    block_time_value = (
        block_time if isinstance(block_time, int) and not isinstance(block_time, bool) else None
    )
    return ProofRow(
        report_id=_text(document, "bundle_id"),
        subject_id=subject_id,
        name=named[0] if named is not None else None,
        symbol=named[1] if named is not None else None,
        title=display_title(named[0], named[1]) if named is not None else None,
        bundle_hash=_text(document, "bundle_hash"),
        signature=signature,
        cluster=cluster,
        slot=slot if isinstance(slot, int) and not isinstance(slot, bool) else None,
        block_time=block_time_value,
        block_time_text=messages.format_block_time(block_time_value)
        if block_time_value is not None
        else None,
        block_time_iso=iso_from_epoch(block_time_value) if block_time_value is not None else None,
        explorer_url=explorer_url(cluster, signature),
        verify_command=f"proofline verify examples/bundles/{filename} --cluster {cluster}",
    )


def _subject_id(document: dict[str, object]) -> str:
    report = document.get("report")
    if not isinstance(report, dict):
        raise ProofPageError("subject is missing")
    subject = report.get("subject")
    if not isinstance(subject, dict):
        raise ProofPageError("subject is missing")
    return _text(subject, "id")


def _load(path: Path) -> dict[str, object]:
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ProofPageError("bundle file is not JSON") from None
    if not isinstance(parsed, dict):
        raise ProofPageError("bundle is not an object")
    return parsed


def _text(document: dict[str, object], key: str) -> str:
    value = document.get(key)
    if not isinstance(value, str) or value == "":
        raise ProofPageError("bundle field is missing")
    return value
