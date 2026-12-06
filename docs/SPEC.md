# SPEC: schemas, rules and interfaces (v1, proposal)

Status: design, narrowed on 2026-12-05 to the Long Tail memo (D-23). Everything here is a contract the code should implement. Change it deliberately and log the change in `DECISIONS.md`. Placeholders like `<64 hex>` mean "computed value". Never paste invented hashes, signatures, or field paths into docs or tests.

The Long Tail product is one memo. There is no free-form question. Proofline's own MCP server is not in this submission; its deferred tool list is in `DECISIONS.md` under Later / v2.

Sections: 1 Conventions, 2 Receipt, 3 Ledger chain, 4 Memo, 5 Firewall rules, 6 Verifier, 7 Bundle and anchoring, 8 CoinGecko endpoints, 9 CLI, 10 HTTP API, 11 Field catalog and tolerances files.

## 1. Conventions

- **Canonical JSON v1** (`canonical.py`): UTF-8, no insignificant whitespace, object keys sorted by Unicode code point, arrays keep order, strings escaped minimally (`ensure_ascii=False`), numbers written as shortest exact decimal (no exponent, no trailing zeros, `-0` becomes `0`). Parse input JSON with `parse_float=Decimal`, `parse_int=int`. NaN/Infinity are rejected. Golden test vectors are mandatory.
- `sha256_hex(bytes) -> 64 lowercase hex`.
- Timestamps: RFC 3339 UTC with `Z`, second precision unless the provider gives more.
- Decimal values in claims are JSON **strings** (`"123.45"`) to avoid float drift.
- **Subject** object: `{"type": "coingecko_id" | "solana_mint" | "solana_pool", "id": "<string>"}`. A ticker is never a valid subject.
- IDs: `run_id` is a ULID or UUIDv7; `receipt_id = "<run_id>:<seq>"`; `claim_id` is `c<N>` unique within a memo.
- The user-visible sentence for a missing line is exactly `not available from CoinGecko`. No other wording. No estimate.

### Ticker and mint resolution

The CLI takes `--mint` or `--ticker`. The caller states which. On the single UI input, a string that parses as a Solana pubkey (`solders`) is a mint. Any other string is a ticker.

- **Mint.** Look the address up. The lookup is a receipt. The memo subject is `{type: solana_mint, id: <that address>}`.
- **Ticker.** Call search and store the receipt. Count the candidates that receipt returns.
  - One candidate that includes a Solana mint: that mint is the subject. The search receipt stays in the chain.
  - More than one candidate: status `ambiguous`. Show each candidate's name, symbol, coin id, and Solana mint when the receipt has that field. Show no market figures. Emit no claims. Never take the first row.
  - No candidate, a failed search, or one candidate with no Solana mint in the receipt: status `unresolved`. Emit no claims. Do not invent a mint.
- `ambiguous` and `unresolved` are not `BLOCK` and not `VERIFIED`.

## 2. Receipt (`proofline.receipt/v1`)

```json
{
  "schema": "proofline.receipt/v1",
  "receipt_id": "<run_id>:<seq>",
  "run_id": "<ulid>",
  "seq": 0,
  "prev_hash": "<64 hex>",
  "source": "mcp",
  "endpoint_key": "<catalog key>",
  "method": "GET",
  "url_path": "<path or MCP tool name>",
  "params": {},
  "subject": { "type": "solana_mint", "id": "<mint>" },
  "plan": "demo",
  "fetched_at": "<RFC3339>",
  "latency_ms": 0,
  "http_status": 200,
  "response_sha256": "<64 hex>",
  "response_bytes": 0,
  "provider_timestamp": null,
  "error": null,
  "entry_hash": "<64 hex>"
}
```

- `source` is `mcp` or `rest`. Long Tail prefers `mcp`. REST is the fallback when the MCP call errors. For MCP, `endpoint_key` and `params` come from the tool name and arguments, and `url_path` is the tool name. Both sources append a receipt before the model sees the result.
- `response_sha256 = sha256_hex(canonical_json(parsed_response_body))`.
- The key, auth headers, and cookies are never present. `url_path` has no host and no query string. Query params go in `params`. The key is not a param and not a tool argument stored on the receipt.
- Failures also get receipts (`http_status` not 2xx, `http_status` null, or `error` set). A failed receipt cannot back a claim (FW-12).
- `http_status` is an integer, or JSON `null` when the transport failed before an HTTP status arrived. The example above is a completed response (`200`).
- The full response body is stored locally in the append-only SQLite table `responses` (`response_sha256`, `body_json`), written in the same transaction as the receipt. Public bundles carry cited excerpts only (section 7 and D-09).

Paths in examples elsewhere in this file are shapes. Copy a path into the catalog only from a recorded response.

## 3. Ledger chain

- One **chain per run** (`run_id`). `seq` starts at 0. `prev_hash` of seq 0 is `sha256_hex(b"proofline:genesis:" + run_id)`.
- `entry_hash = sha256_hex(canonical_json(receipt without "entry_hash"))`. `prev_hash` of seq N+1 equals `entry_hash` of seq N.
- Storage is SQLite with triggers that `RAISE(ABORT)` on UPDATE and DELETE of the `receipts` table. Append only.
- `verify_chain(run_id)` recomputes every `entry_hash`, checks continuity, checks that `seq` has no gaps, and returns the first failing seq.
- `head_hash` of a run is the `entry_hash` of the last receipt. It goes into the bundle.

## 4. Memo (`proofline.memo/v1`)

The runner produces this object. The model does not write the template and does not write numbers in prose. The system renders each line from its claim, or renders the unavailable sentence.

Fixed lines, in this order:

| line_id | What the reader sees | When it is bound |
|---|---|---|
| `price_usd` | Price in USD | the catalog has a price field on a receipt for this mint |
| `market_cap_usd` | Market cap in USD | the catalog has a market-cap field on a receipt for this mint. A different path from `fdv_usd` |
| `fdv_usd` | FDV in USD | the catalog has an FDV field on a receipt for this mint, or calc `fdv` (below) |
| `pool_liquidity_usd` | Liquidity of the best pool | the pools receipt contains at least one liquidity figure (below) |
| `top_holder_concentration` | Top-holder concentration | the 5 Dec probe recorded holder rows for this key, and those rows are bound. Otherwise unavailable, and no holder path is invented |
| `security_flag` | One security flag | the 5 Dec probe recorded a security endpoint and one field for this key. Otherwise unavailable, and no flag name is invented |

`fdv` is allowed on `fdv_usd` only when the recorded response has no FDV field and both price and supply are bound claims for the same subject. Market cap is never an input to FDV.

Best pool: among pools in that one receipt, the pool whose liquidity figure is the greatest. The system does the comparison. The claim subject is `{type: solana_pool, id: <that pool>}` when the receipt identifies the pool, otherwise the mint, with the path the catalog recorded. No pools, or no liquidity figure: the line is unavailable.

`top_n_share` is the binding for `top_holder_concentration` when holder-share claims exist. N and the input claim ids are part of the calc binding. `liquidity_to_mcap` is in the registry and has tests. It is not a memo line and must not appear as an extra headline.

A security value that the catalog types as boolean or enum is an entity binding, not a numeric claim. The system renders the catalog's label for that value. A numeric security field is a normal claim. Either way it is bound to the recorded path.

A bound line carries exactly one of `claim_id` or `entity_id`. An unavailable line carries neither. When the flag is an enum, the bound line is `{"line_id": "security_flag", "status": "bound", "claim_id": null, "entity_id": "e1"}`. The example below shows the unavailable shape, which is what the memo uses when the probe did not return that line.

```json
{
  "schema": "proofline.memo/v1",
  "report_id": "<ulid>",
  "run_id": "<ulid>",
  "created_at": "<RFC3339>",
  "input": { "kind": "solana_mint", "raw": "<as pasted>" },
  "resolution": {
    "status": "mint_given",
    "search_receipt_id": null,
    "candidates": []
  },
  "subject": { "type": "solana_mint", "id": "<mint>" },
  "model": { "name": "<model id>", "provider": "<host>" },
  "lines": [
    { "line_id": "price_usd", "status": "bound", "claim_id": "c1" },
    { "line_id": "market_cap_usd", "status": "bound", "claim_id": "c2" },
    { "line_id": "fdv_usd", "status": "bound", "claim_id": "c3" },
    { "line_id": "pool_liquidity_usd", "status": "bound", "claim_id": "c4" },
    { "line_id": "top_holder_concentration", "status": "unavailable", "claim_id": null },
    { "line_id": "security_flag", "status": "unavailable", "claim_id": null }
  ],
  "claims": [
    {
      "claim_id": "c1",
      "metric": "price_usd",
      "value": "<decimal string>",
      "unit": "usd",
      "subject": { "type": "solana_mint", "id": "<mint>" },
      "as_of": "<RFC3339>",
      "binding": {
        "kind": "receipt",
        "receipt_id": "<run_id>:<seq>",
        "field_path": "<JSON pointer copied from the catalog>"
      }
    }
  ],
  "entities": [],
  "unavailable": [
    { "line_id": "top_holder_concentration", "text": "not available from CoinGecko" },
    { "line_id": "security_flag", "text": "not available from CoinGecko" }
  ]
}
```

`resolution.status` is `mint_given`, `resolved`, `ambiguous`, or `unresolved`. For `ambiguous` and `unresolved`, `lines`, `claims`, and `unavailable` are empty, and `subject` is null. `candidates` carry display fields from the search receipt only.

- `field_path` is a JSON Pointer (RFC 6901) into the parsed body of that receipt.
- Display strings are not stored on the claim. `render.py` formats them from `value` and `unit` and does not write the formatted text back onto the claim. Percent values use two decimal places and a `%` suffix. USD amounts at or above 1000 use a `K`, `M`, `B`, or `T` suffix with two decimal places. Smaller USD amounts use two decimal places. Token amounts use thousands separators. Rounding is `ROUND_HALF_EVEN` and applies only to display text.
- FW-01 scans that template while `{{claim:id}}` and `{{entity:id}}` are still unreplaced. Digits inside a placeholder are not prose. When the caller supplies a rendered string, FW-13 requires it to equal `display(memo)`. Unused claims are warnings. A warning does not make the firewall fail.
- `{{entity:ID}}` may insert a bound name so a name that contains digits stays legal. Entities are not metrics.
- The system template is the six lines in order and nothing else. The model cannot add a line.

### Whitelisted calculators (`claims/calc.py`)

Pure, deterministic, `Decimal`, versioned. The registry is exactly these three. Any other name is rejected. Formulas for the deferred calculators are in `DECISIONS.md` under Later / v2.

| fn (v1) | inputs (claim ids) | output | formula |
|---|---|---|---|
| `fdv` | `price` (price_usd, usd), `max_supply` or `total_supply` (supply, tokens), same subject | fdv_usd, usd | price x supply. Used on the FDV line only when the FDV field itself is absent |
| `top_n_share` | N holder-share claims (holder_share_pct, percent, same subject) | top_n_share_pct, percent | sum of the shares. N and the source claim ids are stored on the binding |
| `liquidity_to_mcap` | `liquidity` (pool_liquidity_usd, usd), `mcap` (market_cap_usd, usd) | ratio, ratio | liquidity / mcap. mcap must be non-zero. Not a memo line |

Calculators return the exact `Decimal` the formula produces. Declared `quantize` places are part of the version. A new calculator needs tests, a row here, and a `DECISIONS.md` entry. Long Tail does not add one.

## 5. Firewall rules

`check(memo, ledger, catalog, tolerances, now) -> FirewallResult{ok: bool, violations: [{rule, claim_id|null, detail}]}`. `ok` is true only when there are zero violations. Any exception is FW-99.

A released memo has passed this check and then passed on-chain read-back (section 6). The user-facing block names the rule id.

| Rule | Check | Blocks |
|---|---|---|
| FW-01 | The memo template, outside claim and entity placeholders, contains no numeric token. Detect ASCII and Unicode digits, separators (`1,234.5`, `1 234`, `1.234,5`), magnitude suffixes (`1.5M`, `2k`, `3bn`), percent and currency forms, ranges, and number words (`one`..`ninety`, `hundred`, `thousand`, `million`, `billion`, `trillion`, `half`, `double`, `triple`). Numbered list markers are disallowed. Placeholders may contain digits. | invention in prose |
| FW-02 | Every placeholder resolves to a claim or entity that exists. No claim is rendered twice with different values. Unused claims are a warning only. | dangling references |
| FW-03 | `receipt_id` exists in this run's chain and `verify_chain` passes through it. | fake or altered receipt |
| FW-04 | `field_path` resolves in the stored response (or the bundle excerpt) and the node is a number, or a string the catalog says is numeric. | wrong or invented path |
| FW-05 | `claim.value` equals the resolved value after the catalog's declared conversion (identity, or x100 for ratio-to-percent). No rounding in claims. | altered value |
| FW-06 | `(endpoint_key, path pattern)` is in the catalog and its `metric` equals `claim.metric`. A path that is not in the catalog is blocked. Market cap and FDV must not share a path. | real number, wrong field |
| FW-07 | `claim.unit` equals the catalog unit. Only listed conversions are allowed. | wrong unit |
| FW-08 | For a non-pool claim, `claim.subject` equals the receipt's subject. Where that catalog entry gives `subject_echo_path`, the resolved echo equals `claim.subject.id`. A pool claim's subject is `solana_pool` and its id equals the row echo (`subject_echo_path` with `{index}` filled). The pools receipt subject stays the queried mint. Holder entries omit `subject_echo_path` when no field equals the bare mint. A ticker is rejected as a subject. | wrong token |
| FW-09 | `as_of` is not after `receipt.fetched_at`. For a live metric it equals the provider timestamp if the catalog names one, otherwise `fetched_at`. Age at memo time (`now - as_of`) is within `max_age_s`. | stale data, time travel |
| FW-10 | Calc binding: `fn` is one of the three names and `fn_version` matches. Every input is a claim in this memo that itself passes FW-03..09 or FW-10. Metrics, units, and subjects match the signature. The recomputed output equals `claim.value`. `fdv` is rejected when an FDV field for this subject is already bound. `liquidity_to_mcap` is rejected if it is attached to a memo line. | unverifiable math, or a calc used to relabel a field |
| FW-11 | A null, missing, or unreturned source field has no claim. The line is in `unavailable` and its `text` is exactly `not available from CoinGecko`. | estimated numbers, or a softened gap |
| FW-12 | A receipt with a non-2xx status, `error` set, or an incomplete body cannot back a claim. | backing by a failed call |
| FW-13 | When a rendered string is supplied, it equals `display(memo)`. The model cannot supply display text the system did not render. Omitting the string skips this comparison. | smuggled display |
| FW-14 | Strict schema. Unknown fields are rejected. `value` is a decimal string. `claim_id` is unique. `resolution.status` matches the claims: `ambiguous` and `unresolved` have zero claims. | schema abuse, guessed ticker |
| FW-15 | `lines` is exactly the six ids in section 4, in that order, each `bound` or `unavailable`. No extra line. A bound line has one claim of the metric in the table. An unavailable line has no claim and the exact sentence. | a free-form answer, or a seventh figure |
| FW-99 | Any exception inside the firewall. | everything (fail closed) |

Because numbers enter only through claims, and claims must pass these rules, text in a token description can change wording and cannot add a figure. That text is passed to the model inside a data-only envelope.

## 6. Verifier

`verify(bundle, rpc, refetch=False, now=...) -> VerifyResult{status, steps[], freshness[]}`.

`proofline verify <bundle>` needs no CoinGecko key. `--refetch` needs a key and is a separate freshness check. It does not change the rule for printing `VERIFIED`.

Steps (each is `ok`, `fail`, or `skipped`):

| Step | Meaning |
|---|---|
| V1 schema | bundle matches `proofline.bundle/v1` |
| V2 bundle_hash | recomputed bundle hash equals `bundle_hash` |
| V3 chain | each receipt's `entry_hash` recomputes, the chain is contiguous, `head_hash` matches |
| V4 excerpts | on a public bundle, each receipt-bound claim matches its excerpt, path, and catalog unit, and each calc claim matches its calculator; a local memo that still has the ledger can replay the firewall |
| V5 anchor | read the Memo transaction from chain at `finalized`. The program is Memo, the transaction has no error, the memo text equals `proofline:v1:<bundle_hash>`, the fee payer equals `anchor.signer` and is in the published anchor-key list, and `blockTime` is not before the latest `fetched_at` |
| V6 drift | only with `--refetch`. Re-fetch each cited endpoint and compare using the tolerance table |

**Status:**

| Status | Condition |
|---|---|
| `VERIFIED` | V1 through V5 are ok on this run. V5 is an actual chain read-back. |
| `UNANCHORED` | V1 through V4 are ok and no anchor is present. |
| `UNVERIFIED` | the chain or RPC is unreachable or timed out, or `--offline` was set. Never `VERIFIED`. |
| `TAMPERED` | V2 or V3 fails, or V5 reads a memo that differs from the bundle hash. A one-digit edit of the bundle file is `TAMPERED`. |
| `INVALID` | V1 or V4 fails. |

Changing one digit inside the signed content makes the recomputed hash differ from `bundle_hash` (V2) or, if that hash was also rewritten, differ from the memo on chain (V5). Both are `TAMPERED`.

Drift is reported per claim in `freshness[]`: `fresh`, `stale`, `drifted`, or `not_checked`. It is not part of the top-level status. At generation time, FW-09 blocks a stale claim.

This sentence is the definition of `VERIFIED`. The report page, the README, and the demo video show it verbatim:

VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.

### Tolerances (proposed defaults, `data/tolerances.yaml`)

`max_age_s` is the maximum age of a receipt when a claim is made. `drift` is the gap between the claimed value and a fresh re-fetch before the claim is flagged `drifted` (relative unless marked abs). Tune them from real data and record the change in `DECISIONS.md`. The memo emits only the metrics in section 4. Other rows exist so a stray claim of that metric still has a limit.

| Metric | max_age_s | drift |
|---|---|---|
| price_usd | 300 | 1.0% |
| market_cap_usd, fdv_usd | 900 | 1.5% |
| pool_liquidity_usd | 600 | 5% |
| holder_share_pct, top_n_share_pct | 3600 | 0.5 percentage points (abs) |
| supply (circulating, total, max) | 3600 | 0.5% |
| security flags (boolean) | 86400 | exact |
| volume_24h_usd | 900 | 10% |
| holder_count | 3600 | 2% |
| historical price point | 86400 (receipt age) | 0.1% (provider revisions) |

`volume_24h_usd`, `holder_count`, and historical price are not memo lines.

## 7. Evidence bundle and anchoring

```json
{
  "schema": "proofline.bundle/v1",
  "bundle_id": "<ulid>",
  "created_at": "<ts>",
  "report": { "schema": "proofline.memo/v1" },
  "receipts": [
    {
      "schema": "proofline.receipt/v1",
      "excerpts": [ { "path": "<JSON pointer>", "value": "<decimal string or text>" } ]
    }
  ],
  "chain": { "run_id": "<ulid>", "first_seq": 0, "last_seq": 0, "head_hash": "<64 hex>" },
  "catalog_sha256": "<64 hex>",
  "tolerances_sha256": "<64 hex>",
  "software": { "name": "proofline", "version": "<semver>", "git_commit": "<sha>" },
  "bundle_hash": "<64 hex>",
  "anchor": {
    "cluster": "mainnet-beta",
    "signature": "<base58 tx signature from a real run>",
    "slot": 0,
    "block_time": "<ts>",
    "signer": "<base58 pubkey>"
  }
}
```

- `bundle_hash = sha256_hex(canonical_json(bundle without "bundle_hash" and "anchor"))`. The anchor is excluded because it exists only after the hash is anchored.
- Receipts in a bundle are the contiguous chain for the run, so continuity is checkable from the file. Full bodies stay local. `excerpts` contain the fields the claims cite. `response_sha256` commits to the full body. A third party without the body checks the excerpts, the chain, and the on-chain hash. Refetch is the freshness check (D-09, section 6).
- **Memo format:** UTF-8 `proofline:v1:<bundle_hash>` in a single Memo program instruction. Memo program id to confirm against Solana docs before coding: `MemoSq4gqABAXKb96qnH8TysNcWxMyWCqXgDLGmfcHr`. The fee payer is the anchor wallet.
- **Anchor keys:** `anchor-keys.json` at the repo root lists the public keys that may anchor. The file is created after the wallet exists. The verifier checks the signer against it.
- **Read-back:** `getTransaction(signature, {encoding: "jsonParsed", commitment: "finalized", maxSupportedTransactionVersion: 0})`. Parse the memo instruction. Trust the bundle's `anchor` for the signature and the cluster only. Slot, time, and signer come from the chain.
- Devnet anchors are for 7 Dec development and are marked `cluster: "devnet"`. The judge check uses the mainnet-beta bundle in `examples/bundles/`.
- If the bonus hold-out is sealed, its hash is anchored as `proofline:holdout:v1:<sha256>` before any tuning (`BENCHMARK.md`).

## 8. CoinGecko endpoints (confirm before coding)

The paths below are expectations, not confirmed responses. Before a path is coded or entered in the catalog, confirm it with the CoinGecko Docs MCP (`https://docs.coingecko.com/mcp`) or the docs, then probe it once and record the body with the key removed. The 5 Dec probe is the source for the first catalog. Do not guess a field path.

| endpoint_key | Expected path | Memo line | Plan note |
|---|---|---|---|
| `search` | `/search` | ticker resolution | Demo |
| `onchain_token` | `/onchain/networks/solana/tokens/{address}` | price, market cap, FDV when those fields are in the recording | check Demo access |
| `onchain_token_pools` | `/onchain/networks/solana/tokens/{address}/pools` | best-pool liquidity | check |
| `onchain_pool` | `/onchain/networks/solana/pools/{address}` | pool detail if the pools list does not carry liquidity | check |
| `onchain_top_holders` | `/onchain/networks/solana/tokens/{address}/top_holders` | holder line, only if the 5 Dec probe returns rows | may need the Analyst key |
| `onchain_token_info` | `/onchain/networks/solana/tokens/{address}/info` | security line, only if the probe shows a flag field | check |
| `coins_by_id` | `/coins/{id}` | fallback for price, market cap, FDV, or supply when the onchain recording lacks that field | Demo |
| `simple_price` | `/simple/price` | fallback for price only | Demo |

`coins_market_chart` is not a memo line. Do not call it for this submission.

- **Auth.** The Demo plan uses the Demo base URL and the demo-key header. Paid plans, including the hackathon Analyst key, use the Pro base URL and the pro-key header. Confirm the header names and hosts in the docs. The key is sent only by `coingecko/client.py`.
- **MCP.** Runtime prefers the CoinGecko MCP server (`https://mcp.pro-api.coingecko.com/mcp` on the Long Tail listing; confirm before coding). REST is the fallback. Both write receipts of the same schema. The Docs MCP is for the coding agent, not for memo evidence.
- Rate limits: obey `Retry-After`. Cache inside a run. Do not loop without a bound.

## 9. CLI (`proofline`, typer)

Long Tail commands:

```
proofline verify <bundle.json> [--rpc URL] [--cluster mainnet-beta|devnet]
                 [--refetch] [--offline] [--json]
proofline report --mint <solana-mint> | --ticker <symbol> [--anchor] [--out PATH]
proofline serve [--host 127.0.0.1] [--port 8000]
proofline ledger verify <run_id>
```

`proofline mcp` is not a Long Tail command.

Bonus, only after the judge path works:

```
proofline bench run --suite public|holdout --system proofline|baseline --model NAME
proofline bench report <run_id...>
```

`verify` exit codes: `0` `VERIFIED`; `1` `TAMPERED`, `INVALID`, or `UNANCHORED`; `2` `UNVERIFIED` or a usage error. It prints `VERIFIED` only after V5 reads the memo back. A one-digit change prints `TAMPERED`. `--refetch` is optional and needs a CoinGecko key. `--json` prints the `VerifyResult`. The judge check does not pass `--refetch`.

`report` returns a verified memo, `{blocked: true, rule, claim_id, detail}`, `{ambiguous: true, candidates}`, or `{unresolved: true}`. It does not take a free-form query.

## 10. HTTP API (FastAPI)

Local use. No hosted deployment in this submission.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | liveness and plan name. Never the key |
| `POST /api/reports` | body `{mint}` or `{ticker}`, plus optional `anchor`. Runs the memo. Returns the memo, a block with the rule id, `ambiguous` with candidates, or `unresolved` |
| `GET /api/reports/{id}` | memo, rendered lines, claims |
| `GET /api/reports/{id}/bundle` | evidence bundle JSON, excerpts only |
| `POST /api/reports/{id}/verify` | server-side convenience. The CLI is the judge route |
| `GET /api/receipts/{id}` | receipt plus cited excerpts, for click-to-receipt |
| `GET /api/proof` | anchored memos: id, subject, bundle hash, signature, cluster, explorer URL |
| `GET /proof` | the same list as HTML |
| `GET /r/{id}` | the memo. Every number links to its receipt. The VERIFIED sentence from section 6 is on the page. Unavailable lines use the exact sentence |
| `POST /api/demo/tamper` | only when `PROOFLINE_ENABLE_TAMPER_DEMO=true`. Body `{report_id}`. Edits one digit in a copy and returns the failing `VerifyResult`. Does not mutate the stored bundle |

Every HTML page that shows CoinGecko data includes CoinGecko attribution.

## 11. Data files

`data/field_catalog.yaml` maps a confirmed endpoint and path to a metric and a unit. Version 1 has six entries copied from the 5 Dec Bonk recordings: `price_usd`, `market_cap_usd`, `fdv_usd`, `pool_liquidity_usd`, `holder_share_pct`, and `is_honeypot`. Market cap and FDV do not share a path. `is_honeypot` is an enum entity whose catalog label for the recorded word is `unknown`. A new path is added only when `recordings_cover` resolves it in a recorded body.

`data/tolerances.yaml`: the table in section 6, keyed by metric.
