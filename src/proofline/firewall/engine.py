"""Fail-closed firewall. Any exception becomes FW-99 and ``ok`` is false.

``check`` validates the memo first. A schema failure is FW-14 and stops the
other rules, so a broken document is not reported as a clean pass.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

from pydantic import ValidationError

from proofline.claims.models import Memo
from proofline.coingecko.catalog import Catalog
from proofline.firewall import rules
from proofline.firewall.binding import bind_memo
from proofline.firewall.rules import FirewallResult, violation
from proofline.ledger.store import Ledger
from proofline.verifier.tolerances import MetricTolerance


def check(
    memo: Memo | Mapping[str, object],
    ledger: Ledger,
    catalog: Catalog,
    tolerances: Mapping[str, MetricTolerance],
    now: datetime,
    *,
    rendered: str | None = None,
) -> FirewallResult:
    """Return every violation. ``ok`` is true only when that list is empty."""
    try:
        return _check(memo, ledger, catalog, dict(tolerances), now, rendered)
    except Exception:  # noqa: BLE001 -- firewall fails closed
        return FirewallResult(
            ok=False,
            violations=[violation("FW-99", None, "firewall failed")],
        )


def _check(
    memo: Memo | Mapping[str, object],
    ledger: Ledger,
    catalog: Catalog,
    tolerances: dict[str, MetricTolerance],
    now: datetime,
    rendered: str | None,
) -> FirewallResult:
    if not isinstance(memo, Memo):
        try:
            memo = Memo.model_validate(memo)
        except ValidationError:
            return FirewallResult(
                ok=False,
                violations=[violation("FW-14", None, "schema")],
            )
    found, warnings = rules.structural(memo, rendered)
    found.extend(bind_memo(memo, ledger, catalog, tolerances, now))
    return FirewallResult(ok=not found, violations=found, warnings=warnings)
