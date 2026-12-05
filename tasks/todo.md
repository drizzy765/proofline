# Phase 1 tasks (complete)

Source of Phase 2: `tasks/plan.md`. Phase 1 is done. Start at Task 1 under Phase 2.

## Task 1: Settings that cannot leak the key

**Description:** Implement `config.py` so the process reads `COINGECKO_API_KEY` and `COINGECKO_PLAN` from the environment. Plan `analyst` selects the Pro base URL and the `x-cg-pro-api-key` header. The key is available to the CoinGecko client and invisible everywhere else.

**Acceptance criteria:**

- [x] `analyst` resolves to `https://pro-api.coingecko.com/api/v3` and header name `x-cg-pro-api-key`.
- [x] An empty key or an unknown plan raises a typed error whose message does not contain the key.
- [x] `str`, `repr`, and any log helper on the settings object do not contain the key.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_config.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/config.py tests/test_config.py`
- [x] Manual check: the test key is a fake value such as `test-key-not-real`, never the value in `.env`.

**Dependencies:** None

**Files likely touched:**

- `src/proofline/config.py`
- `tests/test_config.py`

**Estimated scope:** Small

## Task 2: Canonical JSON and sha256

**Description:** Implement `canonical_json` and `sha256_hex` as specified in `docs/SPEC.md` section 1. All later hashing goes through these two functions.

**Acceptance criteria:**

- [x] Object keys sort by Unicode code point. Arrays keep their order. Output is UTF-8 with no insignificant whitespace.
- [x] Decimals have no exponent and no trailing zeros. `-0` becomes `0`. NaN and Infinity raise.
- [x] The same input produces the same bytes on a second run. Golden vectors cover key order, unicode, a big integer, a `Decimal`, and a nested array.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_canonical.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/canonical.py tests/test_canonical.py`
- [x] Manual check: no other module defines a sha256 helper.

**Dependencies:** None. May run beside Task 1.

**Files likely touched:**

- `src/proofline/canonical.py`
- `tests/test_canonical.py`

**Estimated scope:** Medium

## Checkpoint: After Tasks 1–2

- [x] `pytest tests/test_config.py tests/test_canonical.py` passes
- [x] Neither test opens a socket
- [x] Review the redaction test before any live call

## Task 3: Pure receipt hash chain

**Description:** Add the receipt model and the pure chain rules from `docs/SPEC.md` sections 2 and 3: genesis `prev_hash`, `entry_hash` over the receipt without that field, and continuity checks. No database yet.

**Acceptance criteria:**

- [x] Seq 0 `prev_hash` is `sha256_hex` of `proofline:genesis:` plus the `run_id`.
- [x] Changing any signed field changes `entry_hash`. `entry_hash` itself is not part of the hashed body.
- [x] A gap in `seq`, or a `prev_hash` that does not match the previous `entry_hash`, fails the check at that seq.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_ledger_chain.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/ledger tests/test_ledger_chain.py`
- [x] Manual check: tests build receipts in memory and do not import httpx or solders.

**Dependencies:** Task 2

**Files likely touched:**

- `src/proofline/ledger/models.py`
- `src/proofline/ledger/store.py` (chain helpers only, if that is where they live)
- `tests/test_ledger_chain.py`

**Estimated scope:** Medium

## Task 4: SQLite append-only store

**Description:** Persist the chain. `append` assigns `seq`, `prev_hash`, and `entry_hash`. `get` and `verify_chain` read them back. Triggers abort UPDATE and DELETE.

**Acceptance criteria:**

- [x] Two appends on one `run_id` return seq 0 then seq 1, and `verify_chain` succeeds.
- [x] An UPDATE and a DELETE through raw SQL both raise. The row is unchanged after the failed UPDATE.
- [x] A test corrupts one stored `entry_hash` with a connection that has the triggers dropped for that test only. `verify_chain` then fails at that seq. The production connection still has the triggers.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_ledger_store.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/ledger tests/test_ledger_store.py`
- [x] Manual check: the test database is a temp file and is not in the repo.

**Dependencies:** Task 3

**Files likely touched:**

- `src/proofline/ledger/store.py`
- `src/proofline/ledger/migrations/` (one SQL file for the table and triggers)
- `tests/test_ledger_store.py`

**Estimated scope:** Medium

## Checkpoint: Offline foundation

- [x] `.\.venv\Scripts\python.exe -m pytest` passes
- [x] `.\.venv\Scripts\python.exe -m ruff check src tests` passes
- [x] No file under `tests/fixtures/recorded/` was added by these tasks

## Task 5: Confirm CoinGecko paths before any call

**Description:** Open the current CoinGecko docs for search, the Solana onchain token, that token's pools, top holders, and token info. Write only the confirmed path templates into `endpoints.py`. Do not copy the unverified table in `docs/SPEC.md` section 8 into code.

**Acceptance criteria:**

- [x] Each constant names the doc it was taken from (URL in a comment).
- [x] Paths contain no API key and no host. The host comes from Task 1.
- [x] A path that cannot be confirmed is left absent, not guessed. The record script will skip it and Task 7 will mark that line unavailable.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_endpoints.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/coingecko/endpoints.py tests/test_endpoints.py`
- [x] Manual check: `data/field_catalog.yaml` is still `entries: []`.

**Dependencies:** None. May run beside Tasks 1 and 2.

**Files likely touched:**

- `src/proofline/coingecko/endpoints.py`
- `tests/test_endpoints.py`

**Estimated scope:** Small

## Task 6: Record one mint

**Description:** A script performs one live call per confirmed endpoint for the owner-supplied mint: token lookup (price, market cap, FDV if present), pools, holders, and security or token info. Search is included when the docs path was confirmed. Responses are stored without the key.

**Acceptance criteria:**

- [x] The script refuses to run when no `--mint` is given. It does not pick a default mint.
- [x] Each output file under `tests/fixtures/recorded/` has `"label": "recorded"`, the endpoint key, the HTTP status, the UTC time, and the body. Request headers are not stored.
- [x] A 4xx or 5xx for holders or security is saved the same way. The script does not retry into a guessed path.
- [x] Stdout shows the endpoint key and status code only.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest` still excludes this run (`-m 'not live'`).
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check scripts/record_mint.py`
- [x] Manual check: the owner runs `scripts/record_mint.py --mint <MINT>` once, then `Select-String` on `tests/fixtures/recorded` for `x-cg-` and `COINGECKO_API_KEY` returns nothing.

**Dependencies:** Tasks 1 and 5, plus the mint address from the owner.

**Files likely touched:**

- `scripts/record_mint.py`
- `tests/fixtures/recorded/` (generated JSON only)

**Estimated scope:** Medium

## Task 7: Write the holders and security result

**Description:** From the files Task 6 wrote, record in `DECISIONS.md` whether holder rows came back and whether a security field exists. Name the fields that were present. Do not paste response bodies or the key. Leave the field catalog empty for Phase 2.

**Acceptance criteria:**

- [x] `DECISIONS.md` states holders returned or not, and security field present or not, with the date of the recording.
- [x] Absent data is mapped to the sentence `not available from CoinGecko` for that memo line.
- [x] No fixture body is copied into the doc. No new catalog path is added.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_scaffold.py`
- [x] Build succeeds: not a code change. `ruff` is unchanged.
- [x] Manual check: `git diff` of `DECISIONS.md` contains no `CG-` token and no `x-cg-` header.

**Dependencies:** Task 6

**Files likely touched:**

- `docs/DECISIONS.md`

**Estimated scope:** Small

## Checkpoint: One mint recorded

- [x] Recorded fixtures exist and are labelled `recorded`
- [x] Secret search of `tests/fixtures/recorded/` is clean
- [x] `DECISIONS.md` has the holders and security answer
- [x] `data/field_catalog.yaml` still has `entries: []`
- [x] Default `pytest` passes without the network
- [x] Phase 1 stopped here. Phase 2 tasks start below.

# Phase 2 tasks

Source: `tasks/plan.md`. Branch from `phase-1-receipts` (`b3e8069`) when implementation starts. Do not merge pull request #1.

## Task 1: Store response bodies and allow a null HTTP status

**Description:** The ledger stores the canonical response body in an append-only table keyed by `response_sha256`, in the same transaction as the receipt. `ReceiptDraft.http_status` accepts `null` so a transport failure can be sealed. `docs/SPEC.md` section 2 and `docs/DECISIONS.md` record the null status.

**Acceptance criteria:**

- [x] `append` writes the body and the receipt together. `get_body(response_sha256)` returns that canonical JSON.
- [x] UPDATE and DELETE on `responses` abort. A missing hash raises a typed error.
- [x] A draft with `http_status=None` and `error` set seals. A draft with a 2xx status still seals. `docs/SPEC.md` section 2 shows that null status.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_ledger_store.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/ledger tests/test_ledger_store.py`
- [x] Manual check: the new migration is loaded from `Path(__file__)`, and the test database is a temp file.

**Dependencies:** None

**Files likely touched:**

- `src/proofline/ledger/models.py`
- `src/proofline/ledger/store.py`
- `src/proofline/ledger/migrations/002_responses.sql`
- `tests/test_ledger_store.py`
- `docs/SPEC.md`

**Estimated scope:** Medium

## Task 2: `call` appends a receipt for success and failure

**Description:** Add `call` beside `fetch`. It parses the body with `canonical.loads`, stores it, and appends one receipt. Success and failure both append. The key is not a param, not in `url_path`, and not in the stored body.

**Acceptance criteria:**

- [x] A 200 JSON body produces `source="rest"`, `response_sha256` of `canonical_json(parsed)`, and a body row that parses back to the same value.
- [x] A transport failure appends a receipt with `http_status=None`, `error="request failed"`, and body JSON `null`. The original exception text is discarded.
- [x] A 200 body that is not JSON appends a receipt whose `error` is `response was not JSON`. A 4xx JSON body appends a receipt with that status and `error=None`.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_client_call.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/coingecko/client.py tests/test_client_call.py`
- [x] Manual check: the test key is `test-key-not-real`, settings use `_env_file=None`, and the key is absent from the receipt dump and the stored body.

**Dependencies:** Task 1

**Files likely touched:**

- `src/proofline/coingecko/client.py`
- `tests/test_client_call.py`

**Estimated scope:** Medium

## Task 3: Bounded 429 retry and a per-run cache

**Description:** `call` retries a 429 at most three times, waits via an injected sleeper using `Retry-After`, and appends a receipt for every attempt. A cached 2xx for the same run, endpoint, and canonical params does not call the transport again.

**Acceptance criteria:**

- [x] Three 429 responses produce three receipts and no fourth attempt. The sleeper records the delays and the test does not sleep.
- [x] A 429 followed by a 200 returns the 200 receipt. The 429 receipt remains in the chain and is not the returned id.
- [x] A second `call` with the same run, endpoint, and params returns the existing 2xx receipt and the transport send count stays the same.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_client_call.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/coingecko/client.py tests/test_client_call.py`
- [x] Manual check: a 500 is not retried. Only 429 is retried.

**Dependencies:** Task 2

**Files likely touched:**

- `src/proofline/coingecko/client.py`
- `tests/test_client_call.py`

**Estimated scope:** Medium

## Checkpoint: Receipts

- [x] `.\.venv\Scripts\python.exe -m pytest tests/test_ledger_store.py tests/test_client_call.py` passes
- [x] The fake key is absent from receipts, stored bodies, and exception text
- [x] Task 4 filled `data/field_catalog.yaml`. The empty file was only the pre-catalog checkpoint.
- [x] No socket is opened

## Task 4: Catalog rows from the Bonk recordings

**Description:** Install `pyyaml` alone. Fill `data/field_catalog.yaml` with the six cited paths from `tasks/plan.md`, and load them in `catalog.py`. Every pointer must resolve in the matching recorded body when the file is parsed with `canonical.loads`.

**Acceptance criteria:**

- [x] The file has six entries: price, market cap, FDV, pool `reserve_in_usd` pattern, holder `percentage` pattern, and `is_honeypot`.
- [x] Market cap and FDV use different pointers. Holder conversion is `identity`. `is_honeypot` is an enum entity whose label is `unknown`.
- [x] The loader rejects an entry whose pointer is absent from the recorded body for that endpoint. Supply, volume, GT score, and holder distribution are absent from the file.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_catalog.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/coingecko/catalog.py tests/test_catalog.py`
- [x] Manual check: `docs/DECISIONS.md` names `is_honeypot` as the one flag and does not paste a response body. `pip install pyyaml` is the only new install.

**Dependencies:** None. May run beside Tasks 1, 5, 6, and 8.

**Files likely touched:**

- `data/field_catalog.yaml`
- `src/proofline/coingecko/catalog.py`
- `tests/test_catalog.py`
- `docs/DECISIONS.md`

**Estimated scope:** Medium

## Task 5: Memo, claim, and entity models

**Description:** Implement the `proofline.memo/v1` pydantic models from `docs/SPEC.md` section 4. A bound security line uses `entity_id` and a null `claim_id`. `ambiguous` and `unresolved` memos have an empty `lines` list, no claims, and a null subject. Update the spec line schema in the same change.

**Acceptance criteria:**

- [x] Extra fields are rejected. `value` is a decimal string. `claim_id` values are unique.
- [x] A memo with `resolution.status="ambiguous"` and one claim fails validation.
- [x] A bound `security_flag` line with an entity and no claim validates. A line with both `claim_id` and `entity_id` set fails validation.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_claims_models.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/claims/models.py tests/test_claims_models.py`
- [x] Manual check: the models do not import httpx, the ledger, or the CoinGecko client.

**Dependencies:** None. May run beside Tasks 1, 4, 6, and 8.

**Files likely touched:**

- `src/proofline/claims/models.py`
- `tests/test_claims_models.py`
- `docs/SPEC.md`

**Estimated scope:** Medium

## Task 6: Three calculators

**Description:** Implement `fdv`, `top_n_share`, and `liquidity_to_mcap` as pure `Decimal` functions, version `v1`, with no quantize. The registry rejects any other name. Inputs are decimals and metric tags. The firewall, in a later task, is what checks claim ids.

**Acceptance criteria:**

- [x] `fdv` is price times supply. It rejects a missing input. A zero price returns zero. A negative price returns a negative FDV.
- [x] `top_n_share` sums the given shares and records N. An empty input list is rejected.
- [x] `liquidity_to_mcap` divides liquidity by market cap and rejects a zero market cap. An unknown function name is rejected.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_calc.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/claims/calc.py tests/test_calc.py`
- [x] Manual check: the tests use synthetic decimals such as `0`, `1`, and `-2`, not numbers copied from the Bonk fixtures.

**Dependencies:** None. May run beside Tasks 1, 4, 5, and 8.

**Files likely touched:**

- `src/proofline/claims/calc.py`
- `tests/test_calc.py`

**Estimated scope:** Medium

## Task 7: System render

**Description:** `render.py` turns a memo into the six-line template and into the display string. Placeholders are `{{claim:cN}}` and `{{entity:eN}}`. Display rules are the ones in `tasks/plan.md` and are copied into `docs/SPEC.md` section 4 in this task. Claim values are not rewritten.

**Acceptance criteria:**

- [x] The template lists the six line ids in order and contains no digit outside a placeholder.
- [x] Percent renders with two decimals and `%`. USD at or above 1000 uses K/M/B/T with two decimals and `ROUND_HALF_EVEN`. The claim `value` string is unchanged after render.
- [x] An entity placeholder renders the catalog label. A missing claim id or entity id raises a typed error.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_render.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/claims/render.py tests/test_render.py`
- [x] Manual check: render tests build claims in memory and do not read `tests/fixtures/recorded/`.

**Dependencies:** Task 5

**Files likely touched:**

- `src/proofline/claims/render.py`
- `tests/test_render.py`
- `docs/SPEC.md`

**Estimated scope:** Medium

## Checkpoint: Types

- [x] `.\.venv\Scripts\python.exe -m pytest tests/test_catalog.py tests/test_claims_models.py tests/test_calc.py tests/test_render.py` passes
- [x] The catalog has six entries and both market-cap and FDV pointers
- [x] Render fixtures are synthetic

## Task 8: Scanner FW-01

**Description:** The scanner finds numeric tokens in template text outside `{{claim:...}}` and `{{entity:...}}` placeholders. It covers the forms named in `docs/SPEC.md` FW-01. A hit is a violation. The scanner does not see substituted display text.

**Acceptance criteria:**

- [x] ASCII digits, Unicode digits, `1,234.5`, `1 234`, `1.234,5`, `1.5M`, `2k`, `3bn`, percents, currency forms, and ranges are hits.
- [x] Number words `one` through `ninety`, plus `hundred`, `thousand`, `million`, `billion`, `trillion`, `half`, `double`, and `triple`, are hits. A numbered list marker is a hit.
- [x] A placeholder that itself contains digits is not a hit. Text with no numeric token is clean.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_firewall_scanner.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/firewall/scanner.py tests/test_firewall_scanner.py`
- [x] Manual check: each SPEC example form has one test, using short synthetic samples.

**Dependencies:** None. May run beside Tasks 1, 4, 5, and 6.

**Files likely touched:**

- `src/proofline/firewall/scanner.py`
- `tests/test_firewall_scanner.py`

**Estimated scope:** Medium

## Task 9: Line rules FW-02, FW-11, FW-13, FW-14, FW-15

**Description:** `engine.check` runs the structural rules and wraps them so a raised exception becomes FW-99. These rules use the memo and the renderer. They do not read response bodies.

**Acceptance criteria:**

- [x] FW-02 blocks a placeholder whose claim or entity is missing, and blocks one claim rendered twice with two values. An unreferenced input claim is a warning and `ok` stays true.
- [x] FW-11 blocks any wording other than `not available from CoinGecko`, and blocks a claim on an unavailable line. FW-13 blocks a display string that differs from a fresh render.
- [x] FW-14 blocks an unknown field, a non-decimal `value`, a duplicate `claim_id`, and any claim on an `ambiguous` or `unresolved` memo. FW-15 blocks a missing, reordered, or extra line, and a bound line whose metric does not match the line id.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_firewall_lines.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/firewall tests/test_firewall_lines.py`
- [x] Manual check: each of those five rule ids has one failing test. The tests build memos in memory.

**Dependencies:** Tasks 5, 7, and 8

**Files likely touched:**

- `src/proofline/firewall/engine.py`
- `src/proofline/firewall/rules.py`
- `tests/test_firewall_lines.py`

**Estimated scope:** Medium

## Task 10: Value binding FW-03, FW-04, FW-05, FW-12

**Description:** Binding checks the receipt chain, the stored body, and the claim value. Paths resolve in the body saved by Task 1. Numeric strings become `Decimal`. No rounding.

**Acceptance criteria:**

- [x] FW-03 blocks a `receipt_id` missing from the run, and a chain whose `verify_chain` fails at or before that receipt.
- [x] FW-04 blocks a pointer that does not resolve, and a resolved node that is neither a number nor a catalog numeric string. FW-05 blocks a `claim.value` that differs from that node.
- [x] FW-12 blocks a claim whose receipt has a non-2xx status, a null status, or `error` set.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_firewall_binding.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/firewall tests/test_firewall_binding.py`
- [x] Manual check: bodies are small synthetic JSON parsed with `canonical.loads`. The Bonk files are not required yet.

**Dependencies:** Tasks 1 and 5. Catalog metric checks wait for Task 11.

**Files likely touched:**

- `src/proofline/firewall/binding.py`
- `src/proofline/firewall/engine.py`
- `tests/test_firewall_binding.py`

**Estimated scope:** Medium

## Task 11: Catalog binding FW-06, FW-07, FW-08, FW-09

**Description:** A claim's metric, unit, subject, and age must match the catalog and `data/tolerances.yaml`. Load tolerances in `verifier/tolerances.py`. Write the pool-row subject rule into `docs/SPEC.md` FW-08. Tests inject `now`.

**Acceptance criteria:**

- [x] FW-06 blocks a pointer that is not in the catalog, a metric that does not match the entry, and a market-cap claim that uses the FDV pointer.
- [x] FW-07 blocks a unit that differs from the catalog. FW-08 blocks a ticker subject, a subject that differs from the receipt, and a pool claim whose row echo differs from the pool id. A pool claim whose echo matches is allowed while the receipt subject stays the mint.
- [x] FW-09 blocks `as_of` after `fetched_at`, a live claim whose `as_of` differs from `fetched_at` when no provider timestamp is catalogued, and an age greater than `max_age_s`.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_firewall_catalog.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/firewall src/proofline/verifier/tolerances.py tests/test_firewall_catalog.py`
- [x] Manual check: the age test uses a frozen `now`. Tolerances are the existing YAML values, not new numbers.

**Dependencies:** Tasks 4, 5, and 10

**Files likely touched:**

- `src/proofline/firewall/binding.py`
- `src/proofline/firewall/engine.py`
- `src/proofline/verifier/tolerances.py`
- `tests/test_firewall_catalog.py`
- `docs/SPEC.md`

**Estimated scope:** Medium

## Task 12: Calc rule FW-10 and fail-closed FW-99

**Description:** Calc claims recompute through the Task 6 registry. `fdv` is rejected when an `fdv_usd` field claim for the same subject is already in the memo. `liquidity_to_mcap` is rejected when a memo line points at it. Any exception inside the firewall becomes FW-99 and `ok` is false.

**Acceptance criteria:**

- [x] A `top_n_share` claim whose value differs from the sum of its input claims is blocked with FW-10. A matching sum passes.
- [x] `fdv` on a memo that already has a bound `fdv_usd` field is FW-10. A line bound to `liquidity_to_mcap` is FW-10.
- [x] A rule function that raises is reported as FW-99. The engine does not return `ok=true` after an exception.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_firewall_calc.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/firewall tests/test_firewall_calc.py`
- [x] Manual check: the FW-99 test raises a test-only error from a stubbed rule and asserts the rule id.

**Dependencies:** Tasks 6, 9, and 11

**Files likely touched:**

- `src/proofline/firewall/engine.py`
- `src/proofline/firewall/rules.py`
- `tests/test_firewall_calc.py`

**Estimated scope:** Medium

## Checkpoint: Every rule has a failing test

- [x] `.\.venv\Scripts\python.exe -m pytest tests/test_firewall_scanner.py tests/test_firewall_lines.py tests/test_firewall_binding.py tests/test_firewall_catalog.py tests/test_firewall_calc.py` passes
- [x] The test names or assertion details include FW-01 through FW-15 and FW-99
- [x] `.\.venv\Scripts\python.exe -m pytest` still passes offline

## Task 13: Bonk memo passes, and invented or mislabeled figures are blocked

**Description:** `claims/assemble.py` builds one memo from the five recorded Bonk files and a temp ledger. It selects the pool with the greatest `reserve_in_usd`, sums the ten holder percentages with `top_n_share`, and binds `is_honeypot` as an entity. The firewall returns ok. Three mutations of that memo are blocked with named rules.

**Acceptance criteria:**

- [x] The assembled memo passes with zero violations. Lines are price, market cap, FDV, best-pool liquidity, top-holder concentration, and the honeypot entity. FDV cites `/data/attributes/fdv_usd`. The pool pointer is the max reserve, and that index is not 0 on this file.
- [x] Adding a digit outside a placeholder is FW-01. Changing one digit of a claim value is FW-05. Pointing the market-cap claim at the FDV pointer is FW-06.
- [x] The assembler reads fixture `recorded_at` as `fetched_at` and parses bodies with `canonical.loads`. It does not call the network.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_memo_bonk.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/claims/assemble.py tests/test_memo_bonk.py`
- [x] Manual check: the test output prints rule ids and paths. It does not print claim values. No file is written under `examples/bundles/`.

**Dependencies:** Tasks 2, 4, 6, 7, and 12

**Files likely touched:**

- `src/proofline/claims/assemble.py`
- `tests/test_memo_bonk.py`
- `docs/DECISIONS.md`

**Estimated scope:** Medium

## Checkpoint: 6 Dec done

- [x] The hand-built Bonk memo passes
- [x] FW-01, FW-05, and FW-06 each block one mutation
- [x] `.\.venv\Scripts\python.exe -m pytest` passes
- [x] `.\.venv\Scripts\python.exe -m ruff check src tests` passes
- [x] Secret search of the diff finds no live key

## Task 14: Confirm CoinGecko MCP tool names, and leave the client unimplemented

**Description:** Open the current CoinGecko MCP docs and list the tool names that match the five recorded endpoints, if the page actually names them. Record the names, or record that they are still unconfirmed, in `docs/DECISIONS.md`. Leave `mcp_client.py` as a stub.

**Acceptance criteria:**

- [x] `docs/DECISIONS.md` either quotes the tool names with the doc URL and the date, or says the names were not on the page.
- [x] `src/proofline/coingecko/mcp_client.py` still raises or remains an unimplemented stub. The `mcp` package is not installed.
- [x] No live MCP call is made.

**Verification:**

- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_scaffold.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/coingecko/mcp_client.py`
- [x] Manual check: the decision text contains no API key and no response body.

**Dependencies:** None. It does not block Task 13.

**Files likely touched:**

- `docs/DECISIONS.md`

**Estimated scope:** Small

