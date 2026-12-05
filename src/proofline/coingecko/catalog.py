"""Field catalog loaded from ``data/field_catalog.yaml``.

Each entry is a path that was present in a recorded CoinGecko body. A pattern
path may contain ``{index}`` for one array position. Market cap and FDV must
not share a path.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from proofline.canonical import loads

_INDEX = re.compile(r"0|[1-9][0-9]*")
_ROOT = Path(__file__).resolve().parents[3]


class CatalogError(Exception):
    """The catalog is empty of a required path, or a path is not in a recording."""


class PointerError(Exception):
    """A JSON pointer does not resolve in the body."""


class CatalogEntry(BaseModel):
    """One cited endpoint path."""

    model_config = ConfigDict(extra="forbid")

    endpoint_key: str
    path: str
    metric: str
    unit: str
    value_type: Literal["numeric_string", "number", "enum"]
    conversion: Literal["identity", "ratio_to_percent"] = "identity"
    subject_type: Literal["coingecko_id", "solana_mint", "solana_pool"]
    subject_echo_path: str | None = None
    live: bool = True
    provider_timestamp_path: str | None = None
    binding: Literal["claim", "entity"] = "claim"
    labels: dict[str, str] = Field(default_factory=dict)


class Catalog(BaseModel):
    """Versioned list of cited paths."""

    model_config = ConfigDict(extra="forbid")

    version: Literal[1]
    entries: list[CatalogEntry]


def default_catalog_path() -> Path:
    """Path to the repo catalog file."""
    return _ROOT / "data" / "field_catalog.yaml"


def load_catalog(path: Path | None = None) -> Catalog:
    """Load the catalog. Raises ``CatalogError`` when market cap and FDV share a path."""
    import yaml

    catalog_path = default_catalog_path() if path is None else path
    loaded = yaml.safe_load(catalog_path.read_text(encoding="utf-8"))
    catalog = Catalog.model_validate(loaded)
    _reject_shared_paths(catalog)
    return catalog


def recordings_cover(catalog: Catalog, recorded_dir: Path) -> None:
    """Raise ``CatalogError`` when an entry path is absent from the recorded bodies.

    Pattern paths are checked at index ``0``.
    """
    bodies = _recorded_bodies(recorded_dir)
    for entry in catalog.entries:
        if entry.endpoint_key not in bodies:
            raise CatalogError(f"no recording for {entry.endpoint_key}")
        concrete = entry.path.replace("{index}", "0")
        try:
            node = resolve_pointer(bodies[entry.endpoint_key], concrete)
        except PointerError as exc:
            raise CatalogError(f"missing path {entry.path}") from exc
        _require_node_type(entry, node)


def find_entry(catalog: Catalog, endpoint_key: str, concrete_path: str) -> CatalogEntry | None:
    """Return the entry whose path or ``{index}`` pattern matches."""
    for entry in catalog.entries:
        if entry.endpoint_key != endpoint_key:
            continue
        if match_pattern(entry.path, concrete_path) is not None:
            return entry
    return None


def match_pattern(pattern: str, concrete: str) -> dict[str, str] | None:
    """Match ``concrete`` against ``pattern``. ``{index}`` is one array index.

    An exact path returns an empty dict. A mismatch returns ``None``.
    """
    pattern_parts = pattern.split("/")
    concrete_parts = concrete.split("/")
    if len(pattern_parts) != len(concrete_parts):
        return None
    found: dict[str, str] = {}
    for pattern_part, concrete_part in zip(pattern_parts, concrete_parts, strict=True):
        if pattern_part == "{index}":
            if _INDEX.fullmatch(concrete_part) is None:
                return None
            previous = found.get("index")
            if previous is not None and previous != concrete_part:
                return None
            found["index"] = concrete_part
        elif pattern_part != concrete_part:
            return None
    return found


def echo_path(entry: CatalogEntry, concrete_path: str) -> str | None:
    """Fill ``subject_echo_path`` with the index taken from ``concrete_path``."""
    if entry.subject_echo_path is None:
        return None
    found = match_pattern(entry.path, concrete_path)
    if found is None:
        return None
    echo = entry.subject_echo_path
    if "index" in found:
        echo = echo.replace("{index}", found["index"])
    return echo


def resolve_pointer(document: object, pointer: str) -> object:
    """Resolve an RFC 6901 JSON pointer. ``""`` returns ``document``."""
    if pointer == "":
        return document
    if not pointer.startswith("/"):
        raise PointerError("pointer must start with /")
    current = document
    for raw_part in pointer.split("/")[1:]:
        part = raw_part.replace("~1", "/").replace("~0", "~")
        if isinstance(current, dict):
            if part not in current:
                raise PointerError(f"missing object key in {pointer}")
            current = current[part]
            continue
        if isinstance(current, list):
            if _INDEX.fullmatch(part) is None:
                raise PointerError(f"list index is not an integer in {pointer}")
            index = int(part)
            if index >= len(current):
                raise PointerError(f"list index is out of range in {pointer}")
            current = current[index]
            continue
        raise PointerError(f"cannot descend into {pointer}")
    return current


def _reject_shared_paths(catalog: Catalog) -> None:
    seen: set[tuple[str, str]] = set()
    by_metric: dict[str, set[tuple[str, str]]] = {}
    for entry in catalog.entries:
        key = (entry.endpoint_key, entry.path)
        if key in seen:
            raise CatalogError("duplicate catalog path")
        seen.add(key)
        by_metric.setdefault(entry.metric, set()).add(key)
    shared = by_metric.get("market_cap_usd", set()) & by_metric.get("fdv_usd", set())
    if shared:
        raise CatalogError("market cap and FDV share a path")


def _recorded_bodies(recorded_dir: Path) -> dict[str, object]:
    bodies: dict[str, object] = {}
    for path in sorted(recorded_dir.glob("*.json")):
        document = loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise CatalogError("recorded file is not an object")
        endpoint = document.get("endpoint_key")
        if not isinstance(endpoint, str):
            raise CatalogError("recorded file has no endpoint_key")
        bodies[endpoint] = document.get("body")
    return bodies


def _require_node_type(entry: CatalogEntry, node: object) -> None:
    if entry.value_type == "enum":
        if not isinstance(node, str) or node not in entry.labels:
            raise CatalogError(f"enum path {entry.path} is not a catalogued label")
        return
    if entry.value_type == "numeric_string":
        if not isinstance(node, str):
            raise CatalogError(f"path {entry.path} is not a numeric string")
        _parse_decimal(node, entry.path)
        return
    if isinstance(node, bool) or not isinstance(node, (int, Decimal)):
        raise CatalogError(f"path {entry.path} is not a number")


def _parse_decimal(node: str, path: str) -> None:
    try:
        parsed = Decimal(node)
    except InvalidOperation as exc:
        raise CatalogError(f"path {path} is not a numeric string") from exc
    if not parsed.is_finite():
        raise CatalogError(f"path {path} is not a numeric string")
