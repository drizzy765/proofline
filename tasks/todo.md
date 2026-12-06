# Phase 3 tasks: verify the devnet bundle

Phase 2 is complete. Do these tasks in order. Do not send a mainnet transaction. Do not write `examples/bundles/`. Do not print claim values from the Bonk bundle.

## Task 1: Attach the recorded anchor without changing the hash

**Description:** Add the devnet signature, slot, signer, cluster, and block time to the bundle document. The hash function already ignores `anchor`. This task makes that attachment explicit and checks the saved preimage.

**Acceptance criteria:**

- [ ] Attaching an anchor object leaves `bundle_hash` unchanged.
- [ ] A bundle with no `anchor` is still a valid preimage and its hash matches the stored `bundle_hash`.
- [ ] The helper reads the signature and signer from `tests/fixtures/solana/devnet-memo-tx.json` and does not invent them.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_bundle.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/bundle.py tests/test_bundle.py`
- [ ] Manual check: the test does not open a socket and does not print excerpt values.

**Dependencies:** None

**Files likely touched:**

- `src/proofline/bundle.py`
- `tests/test_bundle.py`

**Estimated scope:** Small

## Task 2: V1 schema and V2 bundle hash

**Description:** `verify` loads a bundle dict, checks the schema, and recomputes the hash. A matching hash passes V2. A one-digit change inside the signed document fails V2 as `TAMPERED`. A broken schema is `INVALID`.

**Acceptance criteria:**

- [ ] A bundle whose recomputed hash equals `bundle_hash` passes V2.
- [ ] Changing one digit in a claim excerpt or report value, without updating `bundle_hash`, returns `TAMPERED`.
- [ ] An unknown schema or a missing `bundle_hash` returns `INVALID`.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_verify_hash.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/verifier/verify.py tests/test_verify_hash.py`
- [ ] Manual check: the one-digit fixture is built in memory from the devnet bundle. The file on disk is not modified.

**Dependencies:** Task 1

**Files likely touched:**

- `src/proofline/verifier/verify.py`
- `tests/test_verify_hash.py`

**Estimated scope:** Medium

## Task 3: V3 receipt chain on the bundle

**Description:** Recompute each receipt `entry_hash` from the bundle. Ignore the `excerpts` added after sealing. A gap, a bad `prev_hash`, or a bad `entry_hash` is `TAMPERED`.

**Acceptance criteria:**

- [ ] The receipts in `tests/fixtures/solana/devnet-bundle.json` pass V3 in order.
- [ ] Changing one receipt `entry_hash` fails V3 at that seq with `TAMPERED`.
- [ ] Excerpts are not part of the hashed receipt body.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_verify_chain.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/verifier/verify.py tests/test_verify_chain.py`
- [ ] Manual check: the chain check does not open the response-body table and does not call CoinGecko.

**Dependencies:** Task 2

**Files likely touched:**

- `src/proofline/verifier/verify.py`
- `tests/test_verify_chain.py`

**Estimated scope:** Medium

## Checkpoint: After Tasks 1-3

- [ ] `.\.venv\Scripts\python.exe -m pytest tests/test_bundle.py tests/test_verify_hash.py tests/test_verify_chain.py` passes
- [ ] A one-digit edit is `TAMPERED`
- [ ] No network call

## Task 4: V4 excerpt and calculator check

**Description:** Check the bundle without full CoinGecko bodies. Each receipt-bound claim matches its excerpt, path, and catalog unit. Each calc claim matches a fresh call of the whitelisted function. A failure is `INVALID`.

**Acceptance criteria:**

- [ ] The devnet bundle passes V4 with zero violations.
- [ ] An excerpt value that differs from the claim is `INVALID`.
- [ ] A `top_n_share` value that differs from the sum of its inputs is `INVALID`.
- [ ] The check does not call CoinGecko and does not read `.env`.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_verify_excerpts.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/verifier tests/test_verify_excerpts.py`
- [ ] Manual check: failure assertions name `INVALID` and do not print the excerpt value.

**Dependencies:** Task 3

**Files likely touched:**

- `src/proofline/verifier/verify.py`
- `tests/test_verify_excerpts.py`
- `data/field_catalog.yaml` is read, not edited

**Estimated scope:** Medium

## Task 5: V5 read-back and the VERIFIED rule

**Description:** Call the existing finalized read-back. Return `VERIFIED` only when V1 through V5 passed on this call. Map a memo mismatch or a wrong signer to `TAMPERED`. Map an RPC failure, a missing transaction, or `--offline` to `UNVERIFIED`. Map a clean bundle with no anchor to `UNANCHORED`.

**Acceptance criteria:**

- [ ] A fake RPC that returns the expected memo, signer, and slot makes `verify` return `VERIFIED`.
- [ ] An RPC exception returns `UNVERIFIED`. The result is not `VERIFIED`.
- [ ] A memo text that differs by one character returns `TAMPERED`.
- [ ] A signer that is not in `anchor-keys.json` returns `TAMPERED`.
- [ ] `classify_readback` still returns `ok` for a match and never returns `VERIFIED`.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_verify_status.py tests/test_solana_readback.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/verifier tests/test_verify_status.py`
- [ ] Manual check: the fake RPC is in-memory. This task does not call `api.devnet.solana.com`.

**Dependencies:** Task 4

**Files likely touched:**

- `src/proofline/verifier/verify.py`
- `src/proofline/verifier/anchor_status.py`
- `tests/test_verify_status.py`

**Estimated scope:** Medium

## Checkpoint: After Tasks 4-5

- [ ] A clean in-memory bundle and a fake memo return `VERIFIED`
- [ ] RPC failure returns `UNVERIFIED`
- [ ] `.\.venv\Scripts\python.exe -m pytest tests/test_verify_status.py tests/test_solana_readback.py` passes

## Task 6: proofline verify CLI and exit codes

**Description:** Add the `verify` command. Print the status word. Exit `0` for `VERIFIED`, `1` for `TAMPERED`, `INVALID`, or `UNANCHORED`, and `2` for `UNVERIFIED` or a bad invocation. Do not load the CoinGecko key.

**Acceptance criteria:**

- [ ] `proofline verify <file> --offline` prints `UNVERIFIED` and exits 2.
- [ ] `--json` prints a `VerifyResult` with `status` and `steps`.
- [ ] `--rpc` overrides the cluster URL. Devnet's default URL is `https://api.devnet.solana.com`.
- [ ] Importing the CLI module does not read `.env` and does not print `COINGECKO_API_KEY`.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_cli_verify.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/cli.py tests/test_cli_verify.py`
- [ ] Manual check: `pip install typer` is the only new install. The full `[dev]` extra is not installed.

**Dependencies:** Task 5

**Files likely touched:**

- `src/proofline/cli.py`
- `tests/test_cli_verify.py`
- `pyproject.toml` only if the script entry point needs a note

**Estimated scope:** Medium

## Task 7: Devnet fixture replay and the one-digit copy

**Description:** Write the anchor onto `tests/fixtures/solana/devnet-bundle.json` by script, using the saved tx fixture. Offline tests replay that saved `getTransaction` JSON. One manual command reads devnet for real. A copy of the bundle with one digit changed prints `TAMPERED`.

**Acceptance criteria:**

- [ ] The anchored file's `bundle_hash` equals the hash already stored in `devnet-memo-tx.json`.
- [ ] Replaying the saved transaction JSON returns `VERIFIED` with no network.
- [ ] A temp copy with one digit changed returns `TAMPERED`. The original file's bytes are unchanged after the test.
- [ ] The manual command `proofline verify tests/fixtures/solana/devnet-bundle.json --cluster devnet` prints `VERIFIED`.

**Verification:**

- [ ] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_verify_devnet.py`
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src tests/test_verify_devnet.py`
- [ ] Manual check: run the verify command once against devnet. Confirm the explorer link still opens. Do not send a new transaction.

**Dependencies:** Tasks 1 and 6

**Files likely touched:**

- `tests/fixtures/solana/devnet-bundle.json` written by the helper, not edited by hand
- `tests/test_verify_devnet.py`
- `scripts/anchor_devnet.py` only if the anchor block should be written on the next run

**Estimated scope:** Medium

## Checkpoint: Judge command

- [ ] Offline replay prints `VERIFIED`
- [ ] One-digit copy prints `TAMPERED`
- [ ] Real devnet read-back prints `VERIFIED`
- [ ] `tests/fixtures/solana/devnet-bundle.json` is unchanged by the tamper test
- [ ] No file exists under `examples/bundles/`
- [ ] Secret search of the diff finds no live CoinGecko key

## Task 8: Record what is done and leave mainnet unchecked

**Description:** Update the docs so the devnet anchor and the verify command are described as done only after Task 7's manual check. Mainnet boxes stay open.

**Acceptance criteria:**

- [ ] `docs/DECISIONS.md` records the devnet signature, the fee of 5000 lamports, and that V4 on a bundle uses excerpts.
- [ ] `docs/BUILD_PLAN.md` checks the devnet anchor and the verify read-back only after the manual `VERIFIED` run. The mainnet checkbox stays open.
- [ ] The docs do not claim a mainnet signature and do not paste claim values.

**Verification:**

- [ ] Tests pass: no new test. `.\.venv\Scripts\python.exe -m pytest` still passes offline.
- [ ] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src tests`
- [ ] Manual check: `git diff` of the docs contains the signature and does not contain `COINGECKO_API_KEY=` followed by a value.

**Dependencies:** Task 7

**Files likely touched:**

- `docs/DECISIONS.md`
- `docs/BUILD_PLAN.md`
- `docs/SPEC.md` only for one sentence that V4 on a public bundle checks excerpts

**Estimated scope:** Small

## Not in this list

- Mainnet anchor
- Report page and `/proof`
- Live model and baseline
- CoinGecko refetch
