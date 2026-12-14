# Phase 5 tasks: the offline memo agent

Phase 4 is complete. This phase does not call CoinGecko, a model host, or Solana. Do not edit `examples/bundles/bonk-2026-12-05.json`. Do not write a demo log.

## Task 1: Result types and ids

- [x] `Blocked`, `Ambiguous`, and `Unresolved` reject unknown fields.
- [x] A candidate with `market_cap_rank` is rejected.
- [x] `new_id()` is a UUIDv7 string and two calls differ.

## Task 2: Classify a search body

- [x] Empty `coins`, a missing list, or one coin returns `unresolved`.
- [x] Two coins return `ambiguous` in body order, with `solana_mint` null.
- [x] `market_cap_rank` is not copied onto the candidate.
- [x] Synthetic fixtures are labelled `synthetic`.

## Task 3: Model client

- [x] The request JSON has `model` and `messages` only.
- [x] Status 500, a body with no content, and a transport failure raise `LlmError` without the body.
- [x] The module source does not call `load_settings`, `dotenv`, or `httpx`.

## Task 4: Fixed-memo prompt

- [x] The six line ids appear in order. `liquidity_to_mcap` does not.
- [x] A supplied key string is stripped.
- [x] A retry quotes the rule id and claim id and omits the claim value.

## Task 5: Mint run

- [x] A fake model returning the assembled draft passes the firewall.
- [x] `resolution.status` is `mint_given`, the six lines stay in order, and `model.name` is the injected id.
- [x] The dummy key is absent from the captured prompt.

## Task 6: Retry, then block

- [x] A flipped price claim blocks after three attempts with rule `FW-05` and claim id `c1`.
- [x] The log has the attempt index and the rule id, and does not have the claim value or the dummy key.
- [x] A second-attempt success returns a memo and logs the first rule id.

## Task 7: Ticker stops

- [x] Two synthetic coins return `Ambiguous` and the transport saw only `/search`.
- [x] One coin and empty `coins` return `Unresolved`. The model is not called.
- [x] A search transport error appends a failure receipt and returns `Unresolved`.

## Task 8: Baseline

- [x] `run_baseline` returns the scripted sentence unchanged.
- [x] `999999.01` is absent from the recorded Bonk fixtures.
- [x] `firewall.check` is not called. The baseline module does not mention the firewall.

## Task 9: Decisions

- [x] `docs/DECISIONS.md` records `MAX_ATTEMPTS = 3` and the search-schema limit.
- [x] `docs/BUILD_PLAN.md` live-run boxes stay open.
- [x] The README still says `STATUS: SCAFFOLD`.

## Checkpoint

- [x] Full offline `pytest` passes (169 passed)
- [x] `ruff check src tests` passes
- [x] `examples/bundles/bonk-2026-12-05.json` is unchanged
