# Phase 1 tasks

Source: `tasks/plan.md`. Do not start Phase 2 from this list.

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
- [ ] Stop. Phase 2 is the client, the catalog rows, and the firewall.
