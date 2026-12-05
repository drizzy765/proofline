"""Typer entry point for verify, report, serve, and ledger.

Commands are not implemented. Importing this module does not read .env.
"""

from __future__ import annotations

import typer

app = typer.Typer(
    add_completion=False,
    no_args_is_help=True,
    help="Solana token due-diligence memo. Commands are not implemented yet.",
)
