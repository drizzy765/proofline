# Proofline

**Every number has a receipt.** A Solana token due-diligence agent with a fail-closed number firewall, CLI verifier, on-chain Solana Memo proofs, a local (and Render-ready) judge web app, and an MCP server for other agents.

> **PRE-SUBMIT BANNER:** Live app is https://proofline-55q3.onrender.com. The YouTube demo URL is still `TBD after real run`. Do not delete this banner until the video exists. Never commit `.env` or keys.

| Surface | What judges can do | Link / command |
|---|---|---|
| **Demo video (3 min)** | Watch a plain agent fail the firewall and a 1-digit tamper fail against Solana mainnet | `TBD after real run` |
| **Live judge web app** | Replay recorded data, click any number for its CoinGecko receipt, Change one digit, open `/proof` | https://proofline-55q3.onrender.com (also `proofline serve` → http://127.0.0.1:8000) |
| **Public proof list** | Mainnet-anchored memos with Explorer links | https://proofline-55q3.onrender.com/proof |
| **60-second CLI check** | Verify an anchored bundle against Solana mainnet (no API key, no wallet) | `proofline verify examples/bundles/hand-built.json` |
| **MCP server** | `generate_verified_memo`, `verify_bundle`, `get_receipt` | `proofline mcp` |

Built for the CoinGecko x Superteam **Long Tail: AI Agents with CoinGecko Data** hackathon. Market and on-chain data powered by [CoinGecko API](https://www.coingecko.com/en/api).

---

## Why Proofline exists

Long-tail Solana tokens are where AI market agents fail hardest. Duplicate tickers, thin pools, sub-cent prices, and missing fields cause ordinary LLM agents to fabricate numbers, mix up fields or tokens, and keep serving a figure after it has gone stale.

A link next to a sentence does not stop an LLM from changing the number. **Proofline enforces truth mechanically.** Every figure is a typed claim bound to a hash-chained CoinGecko receipt (endpoint, JSON field path, unit, token mint, timestamp) or to one of three calculators (`fdv`, `top_n_share`, `liquidity_to_mcap`). If a number is unbound, mislabeled, or invented, the firewall fails closed and names the rule ID.

> **What `VERIFIED` means:** VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.

---

## Judge quickstart (under 60 seconds)

### Path A: live web (zero keys for replay)

Open https://proofline-55q3.onrender.com. Use **Open the recorded Bonk memo**. Click a number for its CoinGecko receipt. Open `/proof` and **Check chain now**. The first hit after idle can take about a minute (Render Free).

Live mint generation needs the judge passcode from the owner. Replay needs no passcode and no CoinGecko key.

### Path A2: local web (zero keys)

```powershell
git clone https://github.com/drizzy765/proofline.git
cd proofline
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
$env:PROOFLINE_ENABLE_TAMPER_DEMO = "true"
proofline serve
```

Open http://127.0.0.1:8000. Use **Replay recorded data** with mint `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263`. Open `/r/hand-built` for the published Bonk memo. Click any number. Click **Change one digit**. Open `/proof`.

Live mint generation on the web needs `PROOFLINE_JUDGE_PASSCODE` and is rate-limited. Organizers who need a live mint (not replay) should ask the owner for that passcode. Replay of the recorded Bonk mint stays public and needs no passcode and no CoinGecko key. Mainnet anchoring stays on the CLI so visitors cannot burn SOL.

### Path B: CLI verification (no CoinGecko key, no wallet)

```bash
git clone https://github.com/drizzy765/proofline.git
cd proofline
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e .
proofline verify examples/bundles/hand-built.json
```

Captured output (2026-12-11, public mainnet RPC):

```text
[ok]   schema
[ok]   bundle hash matches
[ok]   receipt chain intact (5 receipts)
[ok]   15/15 claims bound
[ok]   on-chain memo matches (cluster=mainnet-beta, sig=pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR)
VERIFIED
```

Tamper one digit and verify again:

```bash
proofline tamper examples/bundles/hand-built.json --out tampered.json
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

| Token | Mint | Bundle | Explorer |
|---|---|---|---|
| Bonk | `DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263` | `examples/bundles/hand-built.json` | [tx](https://explorer.solana.com/tx/pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR) |
| SLERF | `7BgBvyjrZX1YKz4oh9mjb8ZScatkkwb8DzFx7LoiVkM3` | `examples/bundles/01a2660d-6e70-7a22-9bb1-9c5ede23c4ac.json` | [tx](https://explorer.solana.com/tx/5A6b9f9fZB7dK8AN93VdiaZMfUDKZENwiGA4a8m1ia4jKBJyczo2q5VXXvxTCHKCpdz7hYaF1w85Pt8c6X3PiUrR) |
| dogwifhat | `EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm` | `examples/bundles/01a2660d-de1e-7fa3-b630-a26aecb2e507.json` | [tx](https://explorer.solana.com/tx/dVE6rjdrbv1KvGaCCmcr6X3PbtavxmpzKdBP5q2GSdA9gFqKAGLy78Q86kDchnmwERp1ZCmwhp8k3xv4Ge9yY5i) |

```bash
proofline verify examples/bundles/hand-built.json
proofline verify examples/bundles/01a2660d-6e70-7a22-9bb1-9c5ede23c4ac.json
proofline verify examples/bundles/01a2660d-de1e-7fa3-b630-a26aecb2e507.json
```

Each of those three printed `VERIFIED` against `mainnet-beta` on 2026-12-11.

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

Screenshots from the local server:

- Report and receipt: `docs/media/report-receipt.png`
- One-digit tamper vs mainnet: `docs/media/tamper-mismatch.png`
- Proof list and Explorer: `docs/media/proof-explorer.png`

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

## CoinGecko integration

CoinGecko is the sole source of every figure:

| Capability | Source |
|---|---|
| Ticker disambiguation | `search.get()` / `GET /search` |
| Price, market cap, FDV | `onchain.networks.tokens.getAddress()` |
| Solana DEX pools | `onchain.networks.tokens.pools.get()` |
| Top holders | `onchain.networks.tokens.topHolders.get()` |
| Security flag | `onchain.networks.tokens.info.get()` (`is_honeypot`) |
| Agent-native access | CoinGecko MCP first, REST fallback |

The key is loaded only from `.env`, never logged, never stored in a receipt, and never sent to the LLM. Every data screen shows `Powered by Coingecko API`.

---

## How Solana is used

1. **Mint-native market data** on network `solana`.
2. **Mainnet Memo anchoring:** `proofline:v1:<bundle_hash>`.
3. **Trustless read-back:** `proofline verify` fetches the Memo from a public RPC. `VERIFIED` requires a match on this run.
4. **`/proof`:** every committed bundle under `examples/bundles/` with an Explorer link and a copyable verify command.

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
proofline verify examples/bundles/hand-built.json
proofline tamper examples/bundles/hand-built.json --out tampered.json
proofline mcp
proofline bench
```

Forward-slash paths work on Windows, macOS, and Linux.

Live `report` needs `COINGECKO_API_KEY` and `COINGECKO_PLAN` in `.env`. `--anchor` also needs `ANCHOR_KEYPAIR_PATH`. `verify` and `serve` do not load the CoinGecko key.

### Render

`render.yaml` starts `proofline serve --host 0.0.0.0 --port $PORT`. Set `PROOFLINE_ENABLE_TAMPER_DEMO=true` and `PROOFLINE_JUDGE_PASSCODE` on the service. Bundles in `examples/bundles/` survive restarts. The public URL is https://proofline-55q3.onrender.com.

---

## Honest limitations

- Provenance, not oracle truth: the number matches the CoinGecko receipt and the on-chain hash.
- Public bundles carry cited excerpts and the SHA-256 of the full response, not the raw body.
- The Memo proves what was committed, not that the price is still current.
- The hackathon Analyst key expires 31 Dec 2026. Anchored bundles stay verifiable with no key.

---

## Disclosure and license

- **Long Tail (CoinGecko x Superteam), AI Agents track.** New codebase. First commit 2026-12-05. No Portara / Sell-Safe / RefPay code.
- **Planned v2:** Bittensor Global Hackathon Track 3 (multi-subnet verifier quorum). Only v2 work will be presented there.
- **License:** MIT. Copyright (c) 2026 Agoro Oluwatimilehin. CoinGecko data remains subject to CoinGecko's API terms.
