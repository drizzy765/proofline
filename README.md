# Proofline

**What it is:** A Solana token due-diligence agent that turns a mint or a ticker into one six-line memo. Every figure is bound to a saved CoinGecko receipt or a whitelisted calculator, and the bundle hash is anchored in a Solana Memo you can read back from chain.

**Who it is for:** Anyone who has to hand a token number to someone else and carry the risk — a KOL writing a call, a small-fund analyst, a Discord mod, or another agent calling the MCP server.

> **PRE-SUBMIT BANNER:** The demo video is not recorded yet, so its link stays `TBD after real run`. Do not delete this banner until the video exists. Never commit `.env` or keys.

## Judge path

```bash
git clone https://github.com/drizzy765/proofline.git && cd proofline && pip install -e .
cp .env.example .env                  # optional for verify; keep keys empty
proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta
# expected: V1–V5 [ok], then VERIFIED
proofline report --mint DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 --replay
# expected: a bundle path and report_id
proofline tamper examples/bundles/bonk-2026-12-05.json --out tampered.json; proofline verify tampered.json
# expected: [fail] memo mismatch, then TAMPERED (exit 1)
```

Hosted: https://proofline-gray-sigma.vercel.app · https://proofline-55q3.onrender.com

Data powered by [![CoinGecko](web/public/coingecko-lockup.svg)](https://www.coingecko.com/)

**CLI-only vs hosted:** Anchoring is CLI-only (`proofline report --anchor`). The hosted app never spends SOL. Replay is public. A live CoinGecko fetch on a recorded mint needs no passcode; any other mint needs the organizer passcode. Both are rate-limited (5/hour/IP).

**Six lines:** Price (USD), Market cap, FDV, Best-pool liquidity, Top-holder concentration, Security flag. A missing field is rendered exactly `not available from CoinGecko` — never a dash, 0, estimate, or N/A.

**Known limits:** 10 recorded mints in replay. Live runs on those recorded mints are public and rate-limited; other mints need the passcode. A live memo is unanchored: it shows `UNANCHORED` and no Verify block; anchoring stays on the CLI. Freshness exists only on the refreshed Bonk memo. `/batch` is the ten-mint table. No trading, no wallet.

**Tests:** `pytest` — 318 passed (14 Dec 2026). `ruff check src tests scripts` reports 3 TRY004 in `src/proofline/refresh.py`. mypy was not run.

Captured 13 Dec 2026, public mainnet RPC:

```text
[ok]   schema
[ok]   bundle hash matches
[ok]   receipt chain intact (5 receipts)
[ok]   15/15 claims bound
[ok]   on-chain memo matches (cluster=mainnet-beta, sig=pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR)
[ok]  read-back (slot=478345387, commitment=finalized, block_time=6 Dec 2026, 22:11 UTC (6 days ago), endpoint=mainnet-beta (public))
VERIFIED
```

```text
examples/bundles/01a26f97-4a89-708e-a620-cb7d9e1e7b57.json
report_id 01a26f97-4a89-708e-a620-cb7d9e1e7b57
```

```text
[ok]   schema
[ok]   bundle hash matches
[ok]   receipt chain intact (5 receipts)
[ok]   15/15 claims bound
[fail] memo mismatch
TAMPERED
```

| Surface | What judges can do | Link / command |
|---|---|---|
| **Demo video (3 min)** | Watch a plain agent fail the firewall and a 1-digit tamper fail against Solana mainnet | `TBD after real run` |
| **Live judge web app** | Replay the recorded memos, click any number for its CoinGecko receipt, Try it: change one digit, open `/proof` and `/compare` | https://proofline-gray-sigma.vercel.app (API: https://proofline-55q3.onrender.com) |
| **Public proof list** | Mainnet-anchored memos with Solscan links and slot/block time | https://proofline-55q3.onrender.com/proof |
| **60-second CLI check** | Verify an anchored bundle against Solana mainnet (no API key, no wallet) | `proofline verify examples/bundles/bonk-2026-12-05.json` |
| **MCP server** | `generate_verified_memo`, `verify_bundle`, `get_receipt` | `proofline mcp` |

**Judging axes**

1. **Usefulness.** Paste a mint or ticker; get a six-line memo or a named BLOCK. Artifact: https://proofline-gray-sigma.vercel.app/r/bonk-2026-12-05
2. **CoinGecko data at work.** Every figure is a bound CoinGecko receipt or a whitelisted calculator. Artifact: click any row; `data/field_catalog.yaml`
3. **Execution.** Fresh clone, no key, no wallet: `proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta` prints `VERIFIED`. Artifact: captured output above; `pytest` 318 passed
4. **Solana.** Bundle hash in a mainnet Memo; `/proof` reads it back this run. Artifact: Solscan `pzCgvz85…`; ten anchored mints
5. **Design and demo.** Click-to-receipt, one-digit `TAMPERED`, `/blocks` pair. Artifact: `docs/video-shotlist.md`. Video URL stays `TBD after real run`

Built for the CoinGecko x Superteam **Long Tail: AI Agents with CoinGecko Data** hackathon. Data powered by [![CoinGecko](web/public/coingecko-lockup.svg)](https://www.coingecko.com/).

---

## Why Proofline exists

Long-tail Solana tokens are where AI market agents fail hardest. Duplicate tickers, thin pools, sub-cent prices, and missing fields cause ordinary LLM agents to fabricate numbers, mix up fields or tokens, and keep serving a figure after it has gone stale.

A link next to a sentence does not stop an LLM from changing the number. **Proofline enforces truth mechanically.** Every figure is a typed claim bound to a hash-chained CoinGecko receipt (endpoint, JSON field path, unit, token mint, timestamp) or to one of three calculators (`fdv`, `top_n_share`, `liquidity_to_mcap`). If a number is unbound, mislabeled, or invented, the firewall fails closed and names the rule ID.

> **What `VERIFIED` means:** VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.

---

## Local setup (detailed)

### Path A: local web (zero keys)

```powershell
git clone https://github.com/drizzy765/proofline.git
cd proofline
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
Copy-Item .env.example .env          # optional for replay; keep keys empty
$env:PROOFLINE_ENABLE_TAMPER_DEMO = "true"
proofline serve
```

Open http://127.0.0.1:8000. Use **Replay recorded data** with mint `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`. Open `/r/bonk-2026-12-05` for the published Bonk memo. Click any number. Click **Try it: change one digit**. Open `/proof`.

`web/` holds the Next.js judge UI. Local: `cd web && cp .env.example .env.local && npm install && npm run dev` with `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000` (only that env var).

Live generation on the web is rate-limited (5/hour/IP). A live run on one of the 10 recorded mints needs no passcode; a live run on any other mint needs `PROOFLINE_JUDGE_PASSCODE`. A recorded ticker resolves to its recorded mint, so the live run is on one explicit token. Replay of the 10 recorded mints stays public, needs no passcode and no CoinGecko key, and is rate-limited at 10/minute/IP. The web endpoint never overwrites an existing bundle. Mainnet anchoring stays on the CLI so visitors cannot burn SOL.

### Path B: CLI verification (no CoinGecko key, no wallet)

```bash
git clone https://github.com/drizzy765/proofline.git
cd proofline
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e .
cp .env.example .env                  # optional for verify; keep keys empty
proofline verify examples/bundles/bonk-2026-12-05.json
```

Captured output (13 Dec 2026, public mainnet RPC):

```text
[ok]   schema
[ok]   bundle hash matches
[ok]   receipt chain intact (5 receipts)
[ok]   15/15 claims bound
[ok]   on-chain memo matches (cluster=mainnet-beta, sig=pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR)
[ok]  read-back (slot=478345387, commitment=finalized, block_time=6 Dec 2026, 22:11 UTC (6 days ago), endpoint=mainnet-beta (public))
VERIFIED
```

The verify path retries each endpoint with backoff and fails over across at least two public mainnet RPCs, so a transient outage shows a human sentence ("could not reach Solana just now"), never a cached VERIFIED.

Tamper one digit and verify again:

```bash
proofline tamper examples/bundles/bonk-2026-12-05.json --out tampered.json
proofline verify tampered.json
```

Captured output:

```text
[ok]   schema
[ok]   bundle hash matches
[ok]   receipt chain intact (5 receipts)
[ok]   15/15 claims bound
[fail] memo mismatch
TAMPERED
```

Exit code 1.

---

## Mainnet-anchored memos

Ten unique mints, plus one Bonk freshness re-read. Each row is a CLI-written bundle. Do not hand-edit them.

| Token | Mint | Bundle | Solscan |
|---|---|---|---|
| Bonk | `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263` | `examples/bundles/bonk-2026-12-05.json` | [tx](https://solscan.io/tx/pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR) |
| Bonk re-read | `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263` | `examples/bundles/01a26f82-3781-78d5-bce3-bc7c13e4d913.json` | [tx](https://solscan.io/tx/3nK41HwQn6SBZ3gHcZDf9iZenBkCEVZzN3WbBR3wt7LSsPHrkPcmCfaChJDCryRMPRyHfxW5SEbLCYYQEwaJ4vsN) |
| dogwifhat | `EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm` | `examples/bundles/01a2660d-de1e-7fa3-b630-a26aecb2e507.json` | [tx](https://solscan.io/tx/dVE6rjdrbv1KvGaCCmcr6X3PbtavxmpzKdBP5q2GSdA9gFqKAGLy78Q86kDchnmwERp1ZCmwhp8k3xv4Ge9yY5i) |
| SLERF | `7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3` | `examples/bundles/01a2660d-6e70-7a22-9bb1-9c5ede23c4ac.json` | [tx](https://solscan.io/tx/5A6b9f9fZB7dK8AN93VdiaZMfUDKZENwiGA4a8m1ia4jKBJyczo2q5VXXvxTCHKCpdz7hYaF1w85Pt8c6X3PiUrR) |
| POPCAT | `7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC8uHYmW2hr` | `examples/bundles/01a26f89-ef73-7960-83e2-8dea8590a705.json` | [tx](https://solscan.io/tx/2k9hSSgV7mmywiZBUjHqkCvS4J6iVyPGRfhw8VkUzFsbF5XL8GmzmfXnjmMA7iDNvFQ4dhVRzq5XLa4tC7JBbzZv) |
| MEW | `MEW1gQWJ3nEXg2qgERiKu7FAFj79PHvQVREQUzScPP5` | `examples/bundles/01a26f8a-2454-7d52-a0f7-634c1d92a16e.json` | [tx](https://solscan.io/tx/5xdYEAA2yViWeNH7beWbzh989aEw1xF12M4nCJ34NBZs7jEXatYDuCYh2DtsajSYgZTb4DXrP8rM74qpGWss43hH) |
| PNUT | `2qEHjDLDLbuBgRYvsxhc5D6uDWAivNFZGan56P1tpump` | `examples/bundles/01a26f8a-5528-72d3-b364-48f02e2178a2.json` | [tx](https://solscan.io/tx/ixQDXANuZnTPj4UXWE2YMuoEAywrcB6oAopYwynpnEQMutEWNXKRNzLEiTkKNZe3CPNPq6K9JUA1RryVz6jxKuR) |
| BOME | `ukHH6c7mMyiWCf1b9pnWe25TSpkDDt3H5pQZgZ74J82` | `examples/bundles/01a26f8a-82b4-7cb8-8da9-043a2363db73.json` | [tx](https://solscan.io/tx/5YXY8G69n6vH22ENEZJo9rG1U2Cxf3dg178ekiwmoCVjJbo25xPATH258TBPTchZGyn9uyTpYrrXxhaXHfsH5v6P) |
| Fartcoin | `9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump` | `examples/bundles/01a26f8a-b454-7365-96c7-d24684ec29f8.json` | [tx](https://solscan.io/tx/28tP2UstADBpoMmRGFGQPqwL9q2qpFtXMJNYJXzBVZdCv9PN4WN931eMWyLotqjKLKx8G8zDuFu9nvcg9zgYULCM) |
| GIGA | `63LfDmNb3MQ8mw9MtZ2To9bEA2M71kZUUGq5tiJxcqj9` | `examples/bundles/01a26f8a-e55c-7b03-93cb-ec34defb4865.json` | [tx](https://solscan.io/tx/3EyzqqaXdauuHcpEvRWNnCU3y1N5mhPUAnNAFWpknUc8fs3DyYpQEtEDDKFznmHdueqRCui2p9CoKLFakvVGZAjC) |
| PONKE | `5z3EqYQo9HiCEs3R84RCDMu2n7anpDMxRhdK8PSWmrRC` | `examples/bundles/01a26f8b-1654-7dc8-9b45-93be3bbd1d99.json` | [tx](https://solscan.io/tx/5PiqGrkp5yAHdZgXYuHLTBamRx54cFE6mYzS3WWw4LacG4gJwtnksHzD3ZkpTL4sKD7ZFbsWbhBN5pX57rmFT6Rt) |

`proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta` printed `VERIFIED` on 13 Dec 2026. The other ten bundles carry the same mainnet Memo shape. The original Bonk bundle is unchanged by the re-read.

---

## What a Proofline memo contains

A user or agent supplies a Solana mint (or a ticker, resolved through a CoinGecko search receipt). Ambiguous tickers are listed as candidates and never guessed. The memo has six fixed lines:

| Line | Binding |
|---|---|
| Price (USD) | Spot price receipt. Sub-$1 prices display 4 significant figures; the receipt keeps the unrounded value |
| Market cap | Market-cap field only |
| FDV | FDV field, or the `fdv` calculator |
| Best-pool liquidity | On-chain Solana pool data |
| Top-holder concentration | Holder rows + `top_n_share`, or exactly `not available from CoinGecko` |
| Security flag | On-chain token info (`is_honeypot`), or exactly `not available from CoinGecko` |

---

## Proofline vs plain agent (same mint, same evidence)

On the recorded Bonk mint with model `openai/gpt-oss-120b`:

- **Plain agent (no firewall):** `logs/demo/baseline.jsonl` — free-form memo with decimal figures that are not bound to claims.
- **Proofline:** `logs/demo/proofline.jsonl` — fail-closed `blocked`, rule `FW-14`, after 3 attempts.

Four captured screenshots of the judge UI (13 Dec 2026): landing, recorded Bonk memo, anchored proof list, and one-digit tamper.

![Landing](docs/media/landing-1440.png)

![Recorded Bonk memo](docs/media/report-1440.png)

![Anchored proof list](docs/media/proof-1440.png)

![Tampered memo](docs/media/tampered-1440.png)

---

## Architecture

```mermaid
flowchart LR
    U[User / Judge / MCP Agent] --> S[Solana mint or ticker]
    S --> CG[CoinGecko MCP / REST]
    CG -->|every response| L[(Hash-chained receipt ledger)]
    L --> A[Fixed six-line memo]
    A --> F{Number firewall}
    F -->|unbound or wrong field| X[BLOCKED with rule ID]
    F -->|all claims pass| B[Evidence bundle + SHA-256]
    B --> M[Solana Memo mainnet-beta]
    B --> V{Verifier}
    M -->|read hash back| V
    V -->|match| OK[VERIFIED]
    V -->|one digit changed| TAM[TAMPERED]
```

Full specs: [`docs/SPEC.md`](docs/SPEC.md) · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/DECISIONS.md`](docs/DECISIONS.md).

---

## How CoinGecko API is used

CoinGecko is the sole source of every figure.

Data powered by [![CoinGecko](web/public/coingecko-lockup.svg)](https://www.coingecko.com/)

| Capability | Source |
|---|---|
| Ticker disambiguation | `search.get()` / `GET /search` |
| Price, market cap, FDV | `onchain.networks.tokens.getAddress()` |
| Solana DEX pools | `onchain.networks.tokens.pools.get()` |
| Top holders | `onchain.networks.tokens.topHolders.get()` |
| Security flag | `onchain.networks.tokens.info.get()` (`is_honeypot`) |
| Agent-native access | CoinGecko MCP first, REST fallback |

The key is loaded only from `.env`, never logged, never stored in a receipt, and never sent to the LLM. Every data screen shows the official CoinGecko logo with `Data powered by`, linked to https://www.coingecko.com/.

---

## How Solana is used

1. **Mint-native market data** on network `solana`.
2. **Mainnet Memo anchoring:** `proofline:v1:<bundle_hash>`.
3. **Trustless read-back:** `proofline verify` fetches the Memo from a public RPC. `VERIFIED` requires a match on this run.
4. **`/proof`:** every committed bundle under `examples/bundles/` with an Explorer link and a copyable verify command. **Check chain now** reuses the last successful read for 120 seconds and labels it `Verified N s ago · slot …`; the CLI always performs a fresh read.

---

## MCP server for other agents

`proofline mcp` (stdio) exposes:

- `generate_verified_memo(mint_or_ticker, replay=true)`
- `verify_bundle(bundle_path, offline=false)`
- `get_receipt(bundle_id, claim_id)`

See [`AGENTS.md`](AGENTS.md).

---

## Attack gallery (captured runs)

| Attack | What happens | Caught by | Evidence |
|---|---|---|---|
| Fabricated / malformed memo | Live model draft fails schema | Firewall `FW-14` | `logs/demo/proofline.jsonl` |
| Tampered evidence | One digit edited after anchoring | Verifier V5 memo mismatch | CLI `TAMPERED` on 2026-12-11; `docs/media/tamper-mismatch.png` |
| Wrong token (ticker collision) | Two search coins | Stop; no memo | `tests/test_report_ticker.py` |
| Wrong field / unit / stale as-of | Firewall names FW-04, FW-05, FW-07, FW-09 | Firewall | `tests/test_firewall_binding.py`, `tests/test_firewall_catalog.py` |

---

## Benchmark

`proofline bench` wrote `bench/runs/20261211T170212Z`. Counts recomputed from `cases.jsonl` only:

| Metric | Value |
|---|---|
| Proofline cases | 3 |
| Baseline cases | 1 |
| Proofline allowed (recorded replay) | 1 |
| Proofline blocked | 1 (`FW-14`) |
| Offline tamper status | `UNVERIFIED` (V5 skipped without RPC) |
| Grounding rate table | Not computed as a percentage in this run |

The 40-case hold-out protocol in [`docs/BENCHMARK.md`](docs/BENCHMARK.md) was not authored. Do not invent a sealed hold-out table.

---

## CLI reference

```bash
proofline serve
proofline report --mint <SOLANA_MINT>
proofline report --mint <SOLANA_MINT> --replay
proofline report --mint <SOLANA_MINT> --anchor
proofline report --ticker <TICKER>
proofline verify examples/bundles/bonk-2026-12-05.json
proofline tamper examples/bundles/bonk-2026-12-05.json --out tampered.json
proofline mcp
proofline bench
```

Forward-slash paths work on Windows, macOS, and Linux.

Live `report` needs `COINGECKO_API_KEY` and `COINGECKO_PLAN` in `.env`. `--anchor` also needs `ANCHOR_KEYPAIR_PATH`. `verify` and `serve` do not load the CoinGecko key.

### Render

`render.yaml` starts `proofline serve --host 0.0.0.0 --port $PORT`. Set `PROOFLINE_ENABLE_TAMPER_DEMO=true` and `PROOFLINE_JUDGE_PASSCODE` on the service. Bundles in `examples/bundles/` survive restarts. The public URL is https://proofline-55q3.onrender.com. The Next.js judge UI is https://proofline-gray-sigma.vercel.app.

---

## Honest limitations

- Provenance, not oracle truth: the number matches the CoinGecko receipt and the on-chain hash.
- Public bundles carry cited excerpts and the SHA-256 of the full response, not the raw body.
- The Memo proves what was committed, not that the price is still current.
- **Replay covers 10 recorded mints.** A live run on those mints is public and rate-limited; any other input needs the organizer passcode.
- **Freshness exists only on the refreshed Bonk memo** (`01a26f82-3781-78d5-bce3-bc7c13e4d913`). The original Bonk bundle is unchanged. Other recorded memos were not re-read.
- **Security flag:** CoinGecko returned the honeypot flag "unknown" for these tokens, so that line renders "not available from CoinGecko" rather than dressing an absence as a bound claim.
- The hackathon Analyst key expires 31 Dec 2026. Anchored bundles stay verifiable with no key.

---

## Built during the hackathon (1–14 Dec 2026)

The hackathon window opened 1 Dec 2026; this repo's first commit is 5 Dec 2026. Built in this window:

- **5–7 Dec:** recorded CoinGecko responses and field catalog; canonical JSON, hash-chained receipt ledger, six-line memo, number firewall, and the `fdv` / `top_n_share` / `liquidity_to_mcap` calculators; devnet and first mainnet Memo anchor.
- **8–10 Dec:** `proofline verify` read-back, click-to-receipt report page, one-digit tamper control, `/proof`, demo pair (`logs/demo/proofline.jsonl` and `baseline.jsonl`), and fail-closed `FW-14` block.
- **11–13 Dec:** MCP server, ten recorded mints plus a Bonk freshness re-read, Next.js judge UI on Vercel with FastAPI JSON API on Render, compare/batch/blocks pages, read-only Check chain now with a 120-second cache, and the capture/demo assets.
- **14 Dec:** pre-submission fixes — official CoinGecko attribution, real recomputed tamper hash, BONK bundle path rename to `bonk-2026-12-05.json`, Solscan transaction links, and production verification.

Details and decisions: [`docs/BUILD_PLAN.md`](docs/BUILD_PLAN.md), [`docs/DECISIONS.md`](docs/DECISIONS.md).

---

## Disclosure and license

- **Long Tail (CoinGecko x Superteam), AI Agents track.** New codebase. First commit 2026-12-05. No Portara / Sell-Safe / RefPay code.
- **Planned v2:** Bittensor Global Hackathon Track 3 (multi-subnet verifier quorum). Only v2 work will be presented there.
- **License:** MIT. Copyright (c) 2026 Agoro Oluwatimilehin. CoinGecko data remains subject to CoinGecko's API terms.
