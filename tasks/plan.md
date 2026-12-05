# Implementation Plan: Phase 2, receipts, catalog, and the firewall

## Status

Phase 1 is complete. Commit `b3e8069` on `phase-1-receipts` is pull request [#1](https://github.com/drizzy765/proofline/pull/1), open against `main`. `main` is still `f856013` and does not contain the ledger. This phase branches from `phase-1-receipts` when implementation starts. Do not merge the pull request from this plan.

Phase 1 delivered settings, canonical hashing, the receipt hash chain, the append-only SQLite ledger, confirmed path templates, and five recorded Bonk responses (HTTP 200, `2026-12-05T13:24:50Z`). `fetch` does not append a receipt.

This plan is implemented in the working tree on `phase-1-receipts` and is not committed. `call()` appends receipts. The catalog has the six cited rows. The hand-built Bonk memo passes the firewall. `mcp_client.py` is still a stub.

This phase is the 6 Dec slice in `docs/BUILD_PLAN.md`: a receipt-producing REST client, catalog rows copied from those recordings, the memo models, the three calculators, and firewall rules FW-01 through FW-15 plus FW-99. Done when a hand-built memo from the recorded Bonk data passes, and the same memo with one invented or mislabeled figure is blocked with the rule id.

## Overview

The hand-built memo is for mint `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`. Resolution status is `mint_given`. Search by that mint returned empty lists, so the search receipt is stored and cited by nothing. The six lines are all bound. No line uses the sentence `not available from CoinGecko` on this mint.

Cited paths, copied from the recorded bodies:

| Endpoint | JSON pointer | Metric | Notes |
|---|---|---|---|
| `onchain_token` | `/data/attributes/price_usd` | `price_usd` | numeric string. Subject echo `/data/attributes/address` equals the mint |
| `onchain_token` | `/data/attributes/market_cap_usd` | `market_cap_usd` | numeric string. Different path and different text from FDV |
| `onchain_token` | `/data/attributes/fdv_usd` | `fdv_usd` | numeric string. The `fdv` calculator is not used on this memo |
| `onchain_token_pools` | `/data/{index}/attributes/reserve_in_usd` | `pool_liquidity_usd` | numeric string on all 20 pools. The memo cites the index whose value is the greatest. On this file that index is not 0 |
| `onchain_top_holders` | `/data/attributes/holders/{index}/percentage` | `holder_share_pct` | 10 rows. Values sit on a 0–100 scale, so conversion is identity |
| `onchain_token_info` | `/data/attributes/is_honeypot` | entity `is_honeypot` | 7-character boolean word, no digits. The word is `unknown`. The line stays bound |

`top_holder_concentration` is one `top_n_share` claim over those ten holder-share claims. `liquidity_to_mcap` is tested and is not a memo line. Supply fields exist on the token body and are not catalogued, because FDV is already a field.

## Architecture Decisions

- `call` is the only new way to record a CoinGecko response. It uses the existing `fetch`, parses the body with `canonical.loads`, stores `canonical_json` of that value, and appends a receipt. `source` is `rest`. The key stays in the header inside `fetch`.
- Transport failures need `http_status: null`. `ReceiptDraft.http_status` becomes `int | None`. The SPEC example stays `200`. The same task updates `docs/SPEC.md` section 2 and adds a `DECISIONS.md` line. Empty raw body is stored as JSON `null`. A 2xx body that is not JSON sets `error` to `response was not JSON` and stores the raw text as a JSON string. The error string does not include the body or the key.
- Response bodies live in a new append-only table `responses(response_sha256, body_json)`, written in the same transaction as the receipt. The receipt JSON stays free of the body. `response_sha256` is `sha256_hex(canonical_json(parsed_body))`.
- Retries: at most 3 attempts, and only when the status is 429. Honour `Retry-After` through an injected sleeper. Each attempt appends its own receipt. A later success is a new receipt. Within one `run_id`, a 2xx receipt with the same endpoint and canonical params is returned without a second transport call.
- The receipt subject is the queried mint (`solana_mint`). A pool claim's subject is `solana_pool` whose id is the row's `address`. FW-08 allows that when the catalog `subject_type` is `solana_pool` and the row echo path equals the claim subject. Holder claims use the mint. Holders have no field equal to the bare mint (`/data/id` only contains it), so those entries omit `subject_echo_path`. This reconciliation is written into `docs/SPEC.md` section 5 in the FW-08 task.
- Catalog entries are the six rows in the table above. No supply, volume, GT score, or holder-distribution path. Market cap and FDV do not share a pointer.
- The security line is an entity, not a numeric claim. The line carries `entity_id` and a null `claim_id`. The rendered label is the recorded word `unknown`. Task 5 adds `entity_id` to the line schema in `docs/SPEC.md` section 4.
- Holder claims set `as_of` from `/data/attributes/last_updated_at`, which is 24 characters and shaped like RFC3339. Price, market cap, FDV, pool, and the honeypot entity use the fixture `recorded_at` as `fetched_at`, because those bodies have no provider timestamp on the cited object. Tests inject `now`. They do not call `datetime.now()`.
- Calculators return the exact `Decimal`. Version `v1` has no quantize. Display rounding lives only in `render.py`.
- Display rules, written into SPEC section 4 with the renderer: percent is two decimal places plus `%`; USD at or above 1000 uses a K/M/B/T suffix with two decimals; smaller USD amounts use two decimals; token amounts use grouping. Rounding mode is `ROUND_HALF_EVEN` and is display-only.
- FW-01 scans the template, where claim and entity placeholders are still unreplaced. Substituted digits are checked by FW-13 against a fresh render. Unused input claims are warnings. Warnings do not make `ok` false.
- Fixture numbers are loaded only inside tests. Docs, the plan, and commit messages do not gain response values. New public bundle files are not created.
- CoinGecko MCP stays a stub. Task 14 confirms tool names or records that they are still unconfirmed. The `mcp` package is not installed in this phase. The receipt schema already allows `source: mcp`.

## Dependency graph

```
Task 1 body store ──► Task 2 call() ──► Task 3 retry and cache ─┐
Task 4 catalog ─────────────────────────────────────────────────┤
Task 5 memo models ──► Task 7 render ──► Task 9 line rules ─────┤
Task 6 calculators ─────────────────────────────────────────────┤
Task 8 scanner (FW-01) ─────────────────────────────────────────┤
                                                                │
                         Task 10 value binding (FW-03..05, 12) ◄┘
                                    │
                         Task 11 catalog binding (FW-06..09)
                                    │
                         Task 12 calc and fail-closed (FW-10, 99)
                                    │
                         Task 13 hand-built Bonk memo
Task 14 MCP names (does not block Task 13)
```

One session runs the tasks in numeric order. Tasks 1, 4, 5, 6, and 8 share no files and can run in parallel. Tasks 9 through 13 all edit `firewall/engine.py` and stay sequential.

## Not in this phase

Solana anchor, `proofline verify`, the report page, `/proof`, the live model, the baseline agent, ticker search beyond the empty recorded search, the CoinGecko MCP client, Guard, and the Proofline MCP server. Those are 7 Dec onward in `docs/BUILD_PLAN.md`. `pip install -e ".[dev]"` stays unused. The earlier full install stalled on `solders`.

## Task List

### Phase 1 (complete)

- [x] Tasks 1–7 in `tasks/todo.md`, through the recorded Bonk probe
- [x] Checkpoint: one mint recorded. Default `pytest` was 32 passed. `ruff check src tests scripts` passed

### Receipts

- [ ] Task 1: Store response bodies and allow a null HTTP status
- [ ] Task 2: `call` appends a receipt for success and failure
- [ ] Task 3: Bounded 429 retry and a per-run cache

### Checkpoint: Receipts

- [ ] Offline `pytest` for the client and the ledger passes
- [ ] A fake key is absent from the receipt, the stored body, `repr`, and the exception text
- [ ] `data/field_catalog.yaml` is still empty at this checkpoint

### Catalog, claims, and math

- [ ] Task 4: Catalog rows from the Bonk recordings
- [ ] Task 5: Memo, claim, and entity models
- [ ] Task 6: Three calculators
- [ ] Task 7: System render

### Checkpoint: Types

- [ ] Catalog loader rejects a pointer that is not in a recorded body
- [ ] Unknown calculator names are rejected
- [ ] Render tests use synthetic decimals, not fixture prices

### Firewall

- [ ] Task 8: Scanner FW-01
- [ ] Task 9: Line rules FW-02, FW-11, FW-13, FW-14, FW-15
- [ ] Task 10: Value binding FW-03, FW-04, FW-05, FW-12
- [ ] Task 11: Catalog binding FW-06, FW-07, FW-08, FW-09
- [ ] Task 12: Calc rule FW-10 and fail-closed FW-99

### Checkpoint: Every rule has a failing test

- [ ] Each of FW-01..FW-15 and FW-99 has a test that is blocked with that id
- [ ] A thrown exception inside a rule becomes FW-99
- [ ] `pytest` does not open a socket

### Hand-built memo

- [ ] Task 13: Bonk memo passes, and invented or mislabeled figures are blocked

### Checkpoint: 6 Dec done

- [ ] The hand-built memo from the five recorded files passes with zero violations
- [ ] FW-01, FW-05, and FW-06 each block one mutation of that memo
- [ ] The FDV line cites `/data/attributes/fdv_usd`
- [ ] The pool line cites the greatest `reserve_in_usd`
- [ ] No new file under `examples/bundles/`

### Later the same week, not required for the checkpoint

- [ ] Task 14: Confirm CoinGecko MCP tool names, and leave the client unimplemented

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Code treats pool index 0 as the best pool | High | The recorded maximum is not index 0. Task 13 computes the max and fails a hard-coded 0 |
| `fdv` calculator relabels market cap | High | This mint already has `fdv_usd`. Task 12 rejects `fdv` when that claim exists |
| `is_honeypot: unknown` is coded as unavailable | High | Task 4 binds it as an entity whose label is `unknown` |
| Parsing a fixture with `json.loads` turns JSON numbers into floats | High | Load cited bodies with `canonical.loads` |
| FW-01 scans the substituted sentence and blocks every price | High | Task 8 scans the template. Task 9 checks display text with FW-13 |
| FW-08 requires the pool claim subject to equal the mint receipt subject | High | Task 11 writes the row-echo exception into SPEC and tests it |
| Retry loop or a sleep in tests | Med | Cap 3. Inject the sleeper. Tests record the delay and do not sleep |
| Full `.[dev]` install stalls on `solders` again | Med | Install `pyyaml` alone when Task 4 starts. Leave Solana, FastAPI, mcp, and mypy uninstalled |
| Fixture prices land in docs or the commit message | High | Tests assert rule ids and paths. They do not print values |
| Merging PR #1 publishes the five bodies while D-09 is open | High | This phase does not merge and does not add bundle files |
| MCP tool names get guessed | Med | Task 14 stops when the docs page does not name the tools |

## Open Questions

- The security flag in this plan is `is_honeypot`. Override it before implementation if a different recorded field should be the one flag. Candidates that were present are listed in `docs/DECISIONS.md` under Probe 2026-12-05.
- D-09 (publishing full CoinGecko bodies), anchor-wallet funding, D-12, and the Bittensor reuse question stay open. None of them blocks Tasks 1–13.
- CoinGecko MCP tool names are unconfirmed. Task 14 records the answer and does not implement the transport.

## Verification commands

```powershell
.\.venv\Scripts\python.exe -m pip install pyyaml
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

Focused tests use `.\.venv\Scripts\python.exe -m pytest tests/test_<name>.py`. The default pytest run excludes `@pytest.mark.live`. This phase adds no live test.

## Phase 1 record

The previous plan in this file was "Phase 1, record one mint". Its tasks are checked in `tasks/todo.md`. Settings, canonical JSON, the hash chain, the SQLite ledger, the five path templates, and `scripts/record_mint.py` are in `b3e8069`. The field catalog was left empty on purpose.
