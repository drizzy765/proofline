# Implementation Plan: Phase 4, the report page

## Status

Phase 3 is complete and merged. The mainnet Bonk memo is on chain and recorded locally. Pull request #5 is open and not merged: https://github.com/drizzy765/proofline/pull/5

This plan replaces the finished Phase 3 task list. It does not send a transaction, does not spend SOL, and does not edit `examples/bundles/hand-built.json`.

Recorded mainnet run, written by `scripts/anchor_mainnet.py`:

- Bundle: `examples/bundles/hand-built.json`
- Report id: `hand-built` (the bundle's `bundle_id`)
- Signature: `pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR`
- Explorer: https://explorer.solana.com/tx/pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR
- Slot: `478345387`
- Block time: `2026-12-06T22:11:02Z`
- Fee: 5000 lamports
- Chain response: `tests/fixtures/solana/mainnet-memo-tx.json`

`proofline verify examples/bundles/hand-built.json --cluster mainnet-beta` already printed `VERIFIED`. This phase does not call that command from the page.

## Overview

`proofline serve` opens the saved Bonk memo at `http://127.0.0.1:8000/r/hand-built`. The six lines are in order. Each bound line is a button that opens its receipt: endpoint, field, unit, token, and as-of time. A missing line reads exactly `not available from CoinGecko`. The page shows the VERIFIED sentence verbatim and one CoinGecko attribution line. The page reads the bundle file. It does not call CoinGecko and it does not call Solana.

## Already built

- The bundle file, the catalog, and `format_value` in `claims/render.py`. Display rounding stays in the renderer. Claim values stay exact decimal strings.
- `proofline verify` and the Typer callback. A second command can be added without collapsing `verify` into the root command.
- `src/proofline/api/app.py`, `routes_reports.py`, and `routes_proof.py` are stubs. `templates/` and `static/` are empty.
- FastAPI, Jinja2, and uvicorn are declared in `pyproject.toml` and are not installed. `mcp` and the PyPI `solana` package are also declared and stay uninstalled.

## Architecture decisions

- The page source is `examples/bundles/hand-built.json`. No new SQLite table. An unknown id is a 404 with no market figures.
- Numbers on the line use `format_value`. The receipt panel shows the unrounded claim value, the excerpt path, the catalog unit, the subject, `as_of`, `endpoint_key`, and `fetched_at`.
- `top_holder_concentration` is `top_n_share`, version `v1`. Its panel lists the calculator and each input claim's receipt. It does not pretend the sum is one CoinGecko field.
- `security_flag` is an entity. Its button opens the honeypot receipt the same way a number does.
- The page shows this sentence and does not add a live `VERIFIED` badge. A badge would claim a read-back this request did not do:

  VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.

- Attribution, copied from the CoinGecko attribution guide's on-chain section on 2026-12-06, option 4. The cited Bonk fields came from the on-chain endpoints. Visible text is `Powered by Coingecko API`, linked to `https://www.coingecko.com/en/api/`. The guide spells it `Coingecko`. One line, next to the memo. No logo file and no sample image. No partnership wording.
- `proofline serve` does not construct `Settings` and does not read `.env` or `COINGECKO_API_KEY`.
- Jinja2 autoescape is on. HTMX is one file under `static/`, so the page does not depend on a CDN.
- Install `fastapi`, `jinja2`, and `uvicorn` only. Do not run `pip install -e ".[dev]"`. Do not install `mcp` or `solana`.

## Out of this phase

- `/proof`, the tamper control, and `POST /api/demo/tamper`. Those are 10 Dec.
- `POST /api/reports`, `proofline report`, and any live model call. Those are 9 Dec.
- A second mainnet memo, any edit under `examples/bundles/` or `bench/runs/`, and any read of `bench/cases/holdout.sealed.json`.
- Charts, a hosted demo, wallet connect, and the Proofline MCP server.
- README present tense for `proofline serve`. The scaffold banner stays.

## Dependency graph

```text
bundle file + catalog + format_value
        |
        v
report view model
        |
        +--> GET /r/{id} HTML (sentence, attribution, six lines)
        |
        +--> receipt fragment (endpoint, field, unit, token, as-of)
                    |
                    v
             proofline serve
                    |
                    v
             browser check, then docs
```

## Task list

### Phase A: View model

- [ ] Task 1: Build the report view from the bundle file

### Phase B: Page

- [ ] Task 2: Render `/r/{id}` with the sentence, the six lines, and attribution
- [ ] Task 3: Open a receipt from each bound line

### Checkpoint: Page contract

- [ ] Offline tests pass
- [ ] The Bonk bundle file is byte-for-byte unchanged
- [ ] Review with the owner before the server command

### Phase C: Serve

- [ ] Task 4: Add `proofline serve` on `127.0.0.1:8000`
- [ ] Task 5: Click through the page, then record the attribution sentence

### Checkpoint: Complete

- [ ] A local page opens a receipt for each bound line on the recorded memo
- [ ] No CoinGecko call and no Solana call were added
- [ ] Ready for review

## Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| `pip install` pulls `mcp` or compiles `solders` | High | Install only `fastapi`, `jinja2`, and `uvicorn`. Stop if the resolver selects `mcp` or `solana`. |
| The page prints `VERIFIED` without a read-back | High | Show the definition sentence. Do not print the status word as a result. |
| A test or log prints Bonk figures into docs | Med | Tests compare structure. Docs keep the signature and do not paste claim values. |
| The calc line is given one fake receipt | Med | The panel lists `top_n_share` `v1` and the input receipts. |
| HTMX from a CDN fails offline | Low | Vendor the script under `static/`. |
| Work starts on `main` before PR #5 is present | High | Stop if `examples/bundles/hand-built.json` is missing. Do not generate a replacement bundle. |

## Open questions

- None for this page. PR #5 can stay open while the page is built on a branch that already contains the bundle file. Do not merge it unless the owner asks.
- Which two models to use is still D-12. That decision is for 9 Dec, not this phase.
