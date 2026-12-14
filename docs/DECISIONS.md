# DECISIONS (proposals Timi can change)

Format: ID, decision, why, alternatives, status. Status: `proposed` (default, change freely), `accepted`, `open` (needs an answer). When you change something, edit the row and add a dated line at the bottom.

| ID | Decision | Why | Alternatives | Status |
|---|---|---|---|---|
| D-01 | **Language**: Python 3.11 | fast to build, strong typing with pydantic, `Decimal`, good Solana/MCP SDKs, Timi's existing tooling | TypeScript (better UI story, weaker Decimal) | proposed |
| D-02 | **API/UI**: Render FastAPI is the JSON API. Next.js on Vercel is the judge UI (landing, memo, proof, compare). HTML/HTMX stays as fallback until cutover | owner override 2026-12-11: build the strongest product; HTML-only is not the submit UI | FastAPI HTML only | accepted |
| D-03 | **HTTP**: `httpx` (async); **models**: pydantic v2 | standard, easy to mock with `respx` | `requests`, dataclasses | proposed |
| D-04 | **Solana**: `solders` plus a small `httpx` JSON-RPC client; Memo program for anchoring. The PyPI `solana` package is not used on this path | Python-native, no on-chain program to write or audit; Memo is simple and verifiable by anyone | custom Anchor program (more "Solana use", much more risk in the days left); SPL attestation; `solana-py` | proposed |
| D-05 | **Storage**: SQLite with append-only triggers | zero-ops, file-based, ships with Python | Postgres, plain JSONL files | proposed |
| D-06 | **Hash chains are per run** (`run_id`), not one global chain | a bundle can carry its full contiguous chain, so a judge can verify continuity from the file alone | single global chain (bundles would only hold a subset) | proposed |
| D-07 | **Canonical JSON**: own "Canonical JSON v1" (sorted keys, no whitespace, exact decimals) | `Decimal`-exact numbers, simple, golden-testable | RFC 8785 JCS (float-based number rules) | proposed |
| D-08 | **Anchor format**: Memo text `proofline:v1:<bundle_hash>` | human-readable on Explorer, tiny, versioned | binary payload | proposed |
| D-09 | **Public bundles carry cited excerpts + full-response hash, not full CoinGecko responses** | the hackathon key terms forbid reselling CoinGecko data; republishing complete raw responses may be redistribution. Excerpts of cited fields are the minimum needed for verification | publish full responses (stronger verifiability, higher terms risk) | **open: ask CoinGecko (support@coingecko.com or the builders Telegram group) before publishing full bodies** |
| D-10 | **Typed claims + system rendering**: the model never writes numbers in prose | closes the prose loophole; makes FW-01 mechanical | post-hoc extraction of numbers from free text | proposed |
| D-11 | **LLM access**: any OpenAI-compatible endpoint via `LLM_BASE_URL`/`LLM_MODEL` | model-agnostic; the benchmark models are swappable | provider SDKs | proposed |
| D-12 | **Benchmark models**: 2, names TBD | the third model is cut from Long Tail. Pick two and record exact ids if the bonus benchmark runs | 3 models | open |
| D-13 | **Proofline MCP server**: `proofline mcp` stdio in `src/proofline/mcp.py` (not `mcp_server/`). Tools: `generate_verified_memo`, `verify_bundle`, `get_receipt` | owner asked for it on 2026-12-11 after mainnet `VERIFIED` existed | skip until v2 | accepted |
| D-14 | **CoinGecko transport**: CoinGecko MCP is the preferred runtime source. REST is the fallback. Both write the same receipts. The Docs MCP is how the coding agent confirms fields before they are coded | the listing points builders at the CoinGecko MCP, and the receipts still exist either way | REST-only; MCP-only with no REST fallback | accepted |
| D-15 | **Keys**: Demo key first, Analyst key later via env; header auth only (MCP auth stays inside the CoinGecko client) | the Analyst key may arrive late; never block on it | | proposed |
| D-16 | **Cluster**: mainnet-beta for published demo reports. Ten unique anchored mints (Bonk, dogwifhat, SLERF, POPCAT, MEW, PNUT, BOME, Fartcoin, GIGA, PONKE) plus one Bonk freshness re-read | judges can read more than one long-tail mint | one bundle only; devnet only | accepted |
| D-17 | **Tests**: `pytest`, offline by default, `live` marker; `ruff`, `mypy` | | | proposed |
| D-18 | **Hosting**: Render (`proofline serve`) is the API + bundle files. Vercel Next.js is the live judge app. CORS allowlist `PROOFLINE_CORS_ORIGINS` (default `http://localhost:3000`) plus `https://*.vercel.app`. Live mint still needs `PROOFLINE_JUDGE_PASSCODE` on Render. No secrets in Next.js. Mainnet anchoring is CLI-only. Next.js omits `sharp` (no `next/image`) so LGPL libvips stays out of the lockfile | owner override 2026-12-11 | HTML-only Render | accepted |
| D-19 | **Guard / `check_swap`**: not in the Long Tail submission | the submission is the memo. Guard is Later / v2 | ship Guard as the backup product | accepted for Long Tail; deferred |
| D-20 | **Dependency/versions** are unpinned in the starter `pyproject.toml` | pin after first green run | | proposed |
| D-21 | **Benchmark**: bonus, only after the judge path works. Keep 10 sealed cases. Do not lead the demo with mutation tests. Two models. Report the completion count beside the grounding rate | a self-authored mutation table is a weak demo. The required pair is one live memo and one baseline that states a number the receipt does not contain | 40-case table as the hero; 3 models | accepted |
| D-22 | **Licence**: MIT | listing requires a public repo; permissive | | accepted |
| D-23 | **Long Tail scope is a Solana token due-diligence memo** with the fixed lines in `docs/SPEC.md` section 4. See the note below | a person can paste a mint and get one memo. The earlier "trust layer for any question" does not fit the days before the 11 Dec video | open-ended Q&A; one of the other listing prompts; Guard as the submission | accepted |
| D-24 | **Judge and user UX** accepted 2026-12-11, refined the same day. Long Tail: `/health`; home one-click recorded Bonk memo; copyable `/r/{id}` and `/proof` links; download bundle on the memo page; `/proof` "Check chain now" (read-only V5); README passcode note for organizers; ambiguous-ticker page (candidates, no figures); refetch/freshness as a separate control, never mixed with `VERIFIED`; compare two saved bundles (disk only, Next.js `/compare`). v2: report history, watchlist. Still cut: Guard, wallet, portfolio, Telegram, charts, extra calculators | owner accepted the recommended list, then asked for a Next.js UI with compare | skip UX polish; HTML-only Render | accepted |

## D-23 note (2026-12-05)

The user pastes a Solana mint, or a ticker. Proofline gathers CoinGecko evidence on its own, writes one memo, and returns a `VERIFIED` memo or a `BLOCK` that names the firewall rule. A ticker is resolved through a search receipt. More than one candidate: show the candidates and stop. Never guess.

Fixed lines: price in USD; market cap and FDV, each bound to its own field; best-pool liquidity; top-holder concentration only if the 5 Dec key probe returns it; one security flag only if that probe shows an endpoint for this key. Missing data is rendered exactly `not available from CoinGecko`. No estimates.

VERIFIED, shown on the report page, in the README, and in the video: "VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check."

Registry for this submission: `fdv`, `top_n_share`, `liquidity_to_mcap`. The FDV line uses the FDV field when the recorded response has one. It may use `fdv` only when that field is missing and price and supply are both bound on the same subject. It never reuses the market-cap field. `liquidity_to_mcap` is tested and is not a memo headline. `top_n_share` fills the holder line only from holder rows the key actually returned.

An input that parses as a Solana pubkey is a mint. Anything else is a ticker. The CLI takes `--mint` or `--ticker` so the caller states which.

## Later / v2 (Bittensor)

Cut from the Long Tail submission on 2026-12-05, except the 2026-12-11 owner override: hosted judge web app, `proofline mcp`, extra mainnet memos, attack-gallery runs, and `proofline bench`. Keep Guard, wallet connect, portfolio, Telegram, a third model, charts, extra calculators, and open-ended Q&A out of this submission.

Bittensor Track 3 work stays as in `BUILD_PLAN.md`: a verifier quorum over distinct subnets, a fresh comparison if a benchmark is run, and a README that says what is new. Ask the organizers about reuse before relying on it (`SUBMISSION.md` section 7).

**Proofline Guard / `check_swap`.** Pre-trade check over the same receipts and firewall. Input: input mint, output mint, amount, and a caller-supplied swap quote price (fetching a DEX aggregator quote is optional). Evidence: CoinGecko onchain price, pool liquidity, and token security flags, each a receipt and a bound claim. Calculators: `price_gap_pct` and `liquidity_to_mcap`. Output: `allow` or `block`, and every figure in the reasons is a claim. Any error blocks. An optional later log can compare blocked trades with realized prices and must be marked experimental.

**Wallet connect and portfolio reports.** A connected wallet's holdings turned into a verified portfolio report. Not part of the memo.

**Telegram briefs.** A daily or alert brief. Not part of the memo.

**Third benchmark model.** Long Tail stops at two models if the bonus benchmark runs.

**Charts.** No chart on the report page.

**Large attack-gallery UI.** No separate gallery site. The README attack table links captured runs (demo-pair FW-14, one-digit tamper, ticker stop, firewall tests). Do not build a second product around the gallery.

**Hosted demo.** Owner override 2026-12-11, refined the same day: Render hosts the whole FastAPI+HTMX app. Optional Vercel landing only (static). Live web runs need `PROOFLINE_JUDGE_PASSCODE` and are rate-limited. Mainnet anchoring stays CLI-only. Judge/user extras are D-24.

**Extra calculators.** Not in the Long Tail registry:

| fn | inputs | output | formula |
|---|---|---|---|
| `pct_change` | `from`, `to` (same metric, unit, subject) | change_pct, percent | (to - from) / from x 100; `from` must be non-zero |
| `hhi` | holder-share claims | hhi, points (0 to 10,000) | sum of share^2 (shares in percent) |
| `price_gap_pct` | `quote_price`, `ref_price` (price_usd, usd, same subject) | price_gap_pct, percent | (quote - ref) / ref x 100 |
| `runway_months` | `balance` (usd), `monthly_burn` (usd) | runway, months | balance / burn; burn > 0 |

**Open-ended "ask anything" agent.** The Long Tail runner accepts a mint or a ticker and emits the fixed memo. It does not accept a free-form question.

**Proofline MCP server** shipped for Long Tail on 2026-12-11 as `src/proofline/mcp.py` (`proofline mcp`, stdio) with `generate_verified_memo`, `verify_bundle`, and `get_receipt`. Do not create `src/proofline/mcp_server/`. The earlier v2 tool list below is design notes only:

| Tool | Input | Output |
|---|---|---|
| `get_verified_metric` | `subject {type,id}`, `metric`, `max_age_s?` | `{claim, receipt (without body), freshness, firewall: ok}` or an error. Never an unbound number |
| `build_report` | `subject`, `sections?`, `anchor?: bool` | the memo result, or `{blocked: true, violations[]}` |
| `verify_report` | `report_id` or `bundle`, `refetch?: bool` | `VerifyResult` |
| `get_receipt` | `receipt_id` | receipt plus cited excerpts |
| `list_metrics` | none | catalog metrics with unit, endpoint, and max age |
| `check_swap` | Guard inputs above | `{verdict: allow\|block, reasons[], claims[], receipts[]}` |

Example shape, not a live call: `{"subject":{"type":"solana_mint","id":"<mint>"},"metric":"price_usd","max_age_s":300}`.

## Open questions that need the owner

1. D-09: ask CoinGecko about publishing raw response bodies. The attribution wording is recorded below.
2. D-12: which 2 models, and their cost, if the bonus benchmark is reached.
3. Anchor wallet: the devnet memo fee was 5000 lamports (0.000005 SOL). `proofline verify` printed `VERIFIED` for devnet signature `3M97HHTf7cHpNSHgCu4CdHUSVnjZq4i3cygyaz68n9A568hWDRfVWyKviYksqBjmFWoiroqnXZye46auVZW6arsy` on 2026-12-06. The same command printed `VERIFIED` for mainnet-beta signature `pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR` the same day. Fee 5000 lamports. Bundle file: `examples/bundles/bonk-2026-12-05.json`. A one-digit copy printed `TAMPERED`. The keypair stays outside the repo. Do not send 0.5 or 2 SOL.
4. Holders and security: answered by the 5 Dec probe below. Both came back for the recorded mint.
5. Bittensor: confirm with organizers that reuse is allowed (draft question in `SUBMISSION.md` section 7).
6. First recorded mint: Bonk, `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`. Chosen by the owner on 5 Dec 2026.

## Probe 2026-12-05

Recorded at `2026-12-05T13:24:50Z` by `scripts/record_mint.py` for mint `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`. Five calls, each HTTP 200. Files are under `tests/fixtures/recorded/` and are labelled `recorded`. No response values are copied here. `data/field_catalog.yaml` has the six cited paths from those files. Supply, volume, GT score, and holder-distribution paths stay out of the catalog.

- **Token.** `onchain_token` returned `data.attributes.price_usd`, `data.attributes.market_cap_usd`, and `data.attributes.fdv_usd`, each present and separate. The hand-built memo binds FDV to `/data/attributes/fdv_usd`. The `fdv` calculator is not used on this memo.
- **Pools.** `onchain_token_pools` returned a list of pools. Each cited row has `attributes.reserve_in_usd`. The best pool is the unique greatest `reserve_in_usd`. On this file that row is not index 0. The call omitted optional query params, so CoinGecko's documented default sort applies, and that sort is not a liquidity sort. The pool claim subject is `solana_pool`. The receipt subject stays the queried mint.
- **Holders.** `onchain_top_holders` returned 10 holder rows. Each row includes `rank`, `address`, `amount`, `percentage`, and `value`. `label` is null on the first row. Percentages are on a 0–100 scale, so conversion is identity. `top_holder_concentration` is `top_n_share` of those ten claims. `as_of` is `/data/attributes/last_updated_at`. The holder catalog entry omits `subject_echo_path`.
- **Security.** `onchain_token_info` returned non-null `mint_authority`, `freeze_authority`, `is_honeypot`, `gt_score`, `gt_score_details` (`pool`, `transaction`, `creation`, `info`, `holders`), `is_nsfw`, `developer_address`, `developer_holding_percentage`, and `holders.distribution_percentage` (`top_10`, `11_20`, `21_40`, `rest`). The one security flag is `is_honeypot`, bound as an entity. The catalog label for the recorded word is `unknown`. The line stays bound.
- **Search.** `GET /search` with `query` set to the mint returned empty `coins`, `rwas`, `exchanges`, `icos`, `categories`, and `nfts` lists. A mint is resolved with `onchain_token`. The search receipt is stored and cited by nothing. Resolution status is `mint_given`.

The holders endpoint is documented as Analyst plan and above, and this call returned 200. The configured key was accepted for that endpoint.

`ReceiptDraft.http_status` is an integer or null. Null means the transport failed before a status arrived. The SPEC example stays `200`.

## CoinGecko MCP tool names (2026-12-05)

Checked [CoinGecko MCP tools](https://docs.coingecko.com/ai-integration/mcp-tools) on 2026-12-05. The page names two tools, `search_docs` and `execute`. The five recorded calls appear there as SDK methods the `execute` tool can run:

| Recorded endpoint | SDK method |
|---|---|
| `search` | `search.get()` |
| `onchain_token` | `onchain.networks.tokens.getAddress()` |
| `onchain_token_pools` | `onchain.networks.tokens.pools.get()` |
| `onchain_top_holders` | `onchain.networks.tokens.topHolders.get()` |
| `onchain_token_info` | `onchain.networks.tokens.info.get()` |

`PreferMcpThenRest` in `src/proofline/coingecko/mcp_client.py` tries CoinGecko MCP `execute` first and falls back to REST. The API key stays in the request header. It is never an `execute` argument. Offline tests inject the MCP sender.

## Attribution (2026-12-07)

Every data screen shows the official CoinGecko combination-mark logo from the CoinGecko Brand Kit next to the wording `Data powered by`, linked to `https://www.coingecko.com/`. It appears next to the six-figure memo card and in the site footer on every data page, following the CoinGecko Attribution Guide at `https://brand.coingecko.com/resources/attribution-guide`. None of the words partner, collaboration, recommends, or endorsed are used. Opening the page does not re-read the chain, so the page shows the VERIFIED sentence and does not show a live VERIFIED badge.

The page uses FastAPI 0.165.2 (MIT), Jinja2 3.1.6 (BSD-3-Clause from the installed `LICENSE.txt`; the package metadata License field is empty), and uvicorn 0.56.0 (BSD-3-Clause). HTMX 2.0.4 is the file `src/proofline/api/static/htmx.min.js`. Its license file starts `Zero-Clause BSD`. The `mcp` package and the PyPI `solana` package are not installed.

## Tamper control (2026-12-10)

`/proof` lists each saved bundle that has an anchor: report id, subject, bundle hash, signature, cluster, the Solana Explorer link, and `proofline verify examples/bundles/<file> --cluster <cluster>`. A mainnet Explorer URL has no cluster query. A devnet URL adds `?cluster=devnet`.

The tamper button is rendered only when the process environment variable `PROOFLINE_ENABLE_TAMPER_DEMO` is the string `true`. `proofline serve` reads that variable from the process environment. It does not read `.env` and it does not load the CoinGecko key. With the flag off, `POST /api/demo/tamper` returns 404 and does not call an RPC.

The control edits a copy. It flips one digit in the first receipt-bound claim whose metric is not `holder_share_pct`, and the excerpt with the same receipt id and field path, then recomputes that copy's bundle hash. The anchor is unchanged, so the on-screen result is `TAMPERED` at step V5 with detail `memo mismatch`, checked against the saved mainnet transaction in `tests/fixtures/solana/mainnet-memo-tx.json`. `examples/bundles/bonk-2026-12-05.json` is not written. An RPC failure stays `UNVERIFIED`.

## Change log

- 2026-12-05: initial proposals written before any code existed.
- 2026-12-05: D-23 accepted. Long Tail narrowed to the fixed Solana token due-diligence memo. Cuts listed under Later / v2 and not deleted. D-12, D-13, D-14, D-16, D-18, D-19, and D-21 updated to match. Hosted-demo question closed (local-only).
- 2026-12-05: Recorded Bonk. Holders and the token-info security fields came back. Search by mint did not. Catalog still empty.
- 2026-12-05: Phase 2 filled the six catalog rows, the receipt-producing REST client, and the firewall. The security flag is `is_honeypot`. MCP tool names are recorded above. `mcp_client.py` is still a stub.
- 2026-12-06: One Bonk bundle hash was anchored on devnet and read back. Fee 5000 lamports. Signer public key is in `anchor-keys.json`. D-04 now records `solders` plus `httpx`, not `solana-py`. `proofline verify` is not built. No mainnet transaction was sent.
- 2026-12-06: `proofline verify` printed `VERIFIED` for devnet signature `3M97HHTf7cHpNSHgCu4CdHUSVnjZq4i3cygyaz68n9A568hWDRfVWyKviYksqBjmFWoiroqnXZye46auVZW6arsy`. Fee 5000 lamports. V4 on a public bundle checks excerpts, the catalog, and the calculators. A one-digit copy printed `TAMPERED`. No mainnet transaction was sent.
- 2026-12-06: One Bonk bundle hash was anchored on mainnet-beta and read back. Signature `pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR`. Slot `478345387`. Block time `2026-12-06T22:11:02Z`. Fee 5000 lamports. `proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta` printed `VERIFIED`. A one-digit copy printed `TAMPERED`.
- 2026-12-07: The local report page reads `examples/bundles/bonk-2026-12-05.json`. Each bound line opens its receipt. Attribution wording is recorded above. The README scaffold banner stays.
- 2026-12-09: The offline memo runner uses `MAX_ATTEMPTS = 3`. The CoinGecko search schema read on this day has no Solana mint on a coin (`id`, `name`, `api_symbol`, `symbol`, `market_cap_rank`, `thumb`, `large`), so a ticker returns `ambiguous` or `unresolved` and does not call the model. A ticker search receipt uses subject `{type: coingecko_id, id: search}` because a ticker is not a subject and the memo subject stays null. No live model call was made.
- 2026-12-10: `/proof` lists the anchored memo, the Explorer link, and the verify command. The tamper flag is `PROOFLINE_ENABLE_TAMPER_DEMO`. The on-screen failure is V5 against the saved mainnet transaction. The stored bundle is not edited. The README scaffold banner stays.
- 2026-12-10: Demo pair logs are `logs/demo/proofline.jsonl` and `logs/demo/baseline.jsonl`. Model `openai/gpt-oss-120b`. The text sent to the model keeps each pool row's address and reserve and drops the other pool fields. The stored receipts stay the full recorded bodies. The proofline log is a firewall block. No new CoinGecko call and no new memo transaction were made.
- 2026-12-11: Screenshots from the local server are `docs/media/report-receipt.png`, `docs/media/tamper-mismatch.png`, and `docs/media/proof-explorer.png`. The tamper shot is `TAMPERED` at V5 with detail `memo mismatch`, from a read of the existing mainnet memo. `examples/bundles/bonk-2026-12-05.json` was not edited.
- 2026-12-11: Owner overrode D-13 and D-18. CLI `report`/`tamper`/`verify`/`mcp`/`bench` and the home page shipped. Two new mainnet Memo txs: SLERF `5A6b9f9fZB7dK8AN93VdiaZMfUDKZENwiGA4a8m1ia4jKBJyczo2q5VXXvxTCHKCpdz7hYaF1w85Pt8c6X3PiUrR` slot `480278641`; dogwifhat `dVE6rjdrbv1KvGaCCmcr6X3PbtavxmpzKdBP5q2GSdA9gFqKAGLy78Q86kDchnmwERp1ZCmwhp8k3xv4Ge9yY5i` slot `480278776`. Both printed `VERIFIED` on read-back. Bench run `bench/runs/20261211T170212Z`. Render URL and YouTube demo remain unset.
- 2026-12-11: Owner merged PR #11 (`edaea16` on `origin/main`). Winning-version commit `4b1b5d6` is still local on `demo-pair` and is not on `origin/main`. Owner accepted D-02 (keep one FastAPI process), D-18 (Render for the app, optional Vercel landing only), and D-24 (judge/user UX list). CLI roles logged: judge runs `verify` with no keys; analyst runs `report` then `--anchor`; agents use `proofline mcp`. No more Solana txs unless asked.
- 2026-12-11: Owner approved L0–L4. Local `demo-pair` merged `origin/main` at `4859d37` (ort, no force). L1 and L4 shipped: `GET /health`; home link `/r/hand-built`; copyable share paths; download bundle; Check chain now (`POST /api/proof/verify`, read-only); Check freshness (`POST /api/reports/{id}/freshness`) stays a separate control and reports `not_checked` because public bundles have excerpts and `--refetch` does not call CoinGecko; ambiguous ticker is HTTP 409 with names and symbols only. Pushed as `02930c3`. PR #12. Render URL still unset. No Solana tx sent.
- 2026-12-11: Owner overrode D-02 and D-18. Render is the JSON API. Next.js on Vercel is the judge UI. HTML/HTMX stays until cutover. JSON routes: `/api/meta`, `/api/reports/{id}`, line receipts, freshness, verify, tamper, `/api/compare`. CORS default `http://localhost:3000`. No Solana tx sent. No secrets in the frontend.
- 2026-12-11: Next.js App Router lives in `web/`. Landing, `/r/[id]`, `/proof`, `/compare`. D-24 compare of two saved bundles is Long Tail. No CoinGecko key in Next.js.
- 2026-12-11: Sourcery PR #13 flagged LGPL `sharp`/`libvips` optional Next image packages. Dropped `sharp` (`images.unoptimized`, npm `overrides`). CORS regex allows `*.vercel.app`. JSON error paths match `Accept: application/json`. Compare requires two saved memos. Vercel requires `NEXT_PUBLIC_API_URL`.
- 2026-12-13: Recaptured README screenshots from the live restyled Next.js UI at https://proofline-gray-sigma.vercel.app. Same three scenes: report+receipt, one-digit tamper (`TAMPERED` at V5, memo mismatch), `/proof` with Explorer. `examples/bundles/bonk-2026-12-05.json` was not edited. No new Solana tx.
- 2026-12-13: D-16: ten unique mainnet-anchored mints plus one Bonk freshness re-read. README judge path recaptured (`pytest` 298 passed). Video URL still `TBD after real run`.
