# Implementation Plan: Phase 5, the memo agent (offline)

## Status

Implemented on 2026-12-09. Tests use the recorded Bonk files and a fake model. No CoinGecko call, no model-host call, and no Solana transaction were made.

The live model run, the baseline log, screenshots, and the demo video stay later. `docs/BUILD_PLAN.md` leaves those boxes unchecked.

## Decisions recorded

- `MAX_ATTEMPTS = 3` in `src/proofline/agent/runner.py`.
- The CoinGecko search schema read on 2026-12-09 has no Solana mint on a coin. A ticker returns `ambiguous` or `unresolved`. The model is not called. `resolved` is not produced.
- A ticker search receipt uses subject `{type: coingecko_id, id: search}`. The memo subject stays null.

## Out of this phase

- `proofline report`, `POST /api/reports`, `/proof`, and the tamper control.
- Wiring `coingecko/mcp_client.py`.
- A new bundle file or any edit under `examples/bundles/`.
- README present tense. The scaffold banner stays.
