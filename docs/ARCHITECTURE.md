# ARCHITECTURE

Companion to `SPEC.md` (schemas and rules) and `DECISIONS.md` (why). This file is the Long Tail submission: a Solana token due-diligence memo. Surfaces cut on 2026-12-05 are listed in `DECISIONS.md` under Later / v2. They are not in the diagram below.

## 1. Components

```mermaid
flowchart TB
    subgraph Inputs
      CGM[CoinGecko MCP preferred]
      CGR[CoinGecko REST fallback]
      RPC[Solana RPC public]
      LLM[LLM OpenAI-compatible]
    end
    subgraph Core
      CL[coingecko.client] --> LED[(ledger SQLite)]
      AG[agent.runner fixed memo] --> CL
      AG --> FW[firewall]
      LED --> FW
      FW --> BU[bundle builder]
      BU --> AN[solana.anchor]
      VE[verifier] --> RB[solana.readback]
      VE --> LED
    end
    subgraph Surfaces
      CLI[proofline CLI verify and report]
      API[FastAPI + HTMX report and /proof]
    end
    CGM --> CL
    CGR --> CL
    LLM --> AG
    AN --> RPC
    RB --> RPC
    CLI --> VE
    CLI --> AG
    API --> AG
    API --> VE
```

The CoinGecko client is the only module that talks to CoinGecko. MCP is tried first. REST is the fallback. Both paths append a receipt. The model never receives the API key.

## 2. Memo lifecycle

1. **Request.** A Solana mint (`--mint`) or a ticker (`--ticker`), from the UI or the CLI. There is no free-form question.
2. **Resolution.** A mint is looked up and the lookup is a receipt. A ticker requires a `search` receipt. One matching candidate with a Solana mint becomes the subject. More than one candidate: show name, symbol, coin id, and mint when the receipt includes them, and stop. Emit no claims and no market figures. Zero usable mints: stop unresolved. Never pick the first row.
3. **Evidence.** The runner calls the CoinGecko client for the fixed lines in `SPEC.md` section 4. Each call appends a receipt, including failures. Holders and the security flag are called only if the 5 Dec probe showed that this key returns them. Otherwise those lines are already `not available from CoinGecko`.
4. **Drafting.** The model must return the memo schema: the fixed lines plus typed claims. The system owns the template and renders every number. Free text from CoinGecko is passed as data in a delimited envelope.
5. **Firewall.** `firewall.check` runs the rules in `SPEC.md` section 5. Any violation blocks the memo. The UI shows the rule id and the claim id. The runner may retry up to N times with the violation list. Every retry is logged. After N failures the run ends `blocked` and names the rule.
6. **Bundle.** Receipts with cited excerpts, the memo, hashes of the catalog and tolerances, software version. `bundle_hash` is computed.
7. **Anchor.** Memo transaction `proofline:v1:<bundle_hash>`. The signature stored on the bundle is what read-back will fetch. Slot, time, and signer come from the chain.
8. **Verify.** The verifier replays the bundle and reads the memo back from chain. Only then is the status `VERIFIED`. The report page shows this sentence: "VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check."
9. **Surface.** Report page (every number opens its receipt), `/proof` with the Explorer link, bundle download, and `proofline verify`.

`UNVERIFIED` (RPC down) and `ambiguous` (ticker) are not blocks and are not `VERIFIED`.

## 3. Trust boundaries

| Boundary | Untrusted side | Defence |
|---|---|---|
| LLM output | the model | firewall: numbers only via bound claims; fixed memo schema |
| CoinGecko free text | token names and descriptions (prompt injection) | data-only envelope; the firewall still blocks numbers; the system renders entities |
| Bundle file | anyone | hash, chain, and binding replay; on-chain read-back |
| Our server | judges should not trust it | CLI verifies locally and reads the chain itself |
| RPC node | one provider | `finalized` commitment; user may pass `--rpc`; RPC failure means `UNVERIFIED` |
| Secrets | repo, logs, bundles | env-only keys, client-only auth, redaction tests, `.gitignore`, secret check before commit |

## 4. Data model (SQLite)

- `receipts(run_id, seq, receipt_json, entry_hash, PRIMARY KEY(run_id, seq))` with triggers forbidding UPDATE/DELETE.
- `blobs(response_sha256 PRIMARY KEY, body)`: full responses, local only.
- `reports(report_id, run_id, report_json, status, created_at)`.
- `bundles(bundle_id, report_id, bundle_json, bundle_hash, anchor_json NULL)`.
- `bench_runs(run_id, suite, system, model, manifest_json)`. Present so the bonus benchmark has a place to write. The judge path does not depend on it.

Migrations are plain SQL files applied at start-up. No ORM is required (use `sqlite3` or SQLModel if preferred, and record the choice in `DECISIONS.md`).

## 5. Web UI (FastAPI + Jinja2 + HTMX)

Hosted on Render as one FastAPI process (`proofline serve`). Optional Vercel landing is static and links at the Render app. There is no separate frontend codebase.

- **Report page** `/r/{id}`: the fixed lines, in order. Every number is a button that opens a side panel with the claim binding, the receipt (endpoint, time, hash), the cited excerpt, and the firewall verdict for that claim. Unavailable lines show exactly `not available from CoinGecko`. The VERIFIED sentence from section 2 is on the page.
- **Tamper demo:** a control edits a copy of the bundle by one digit. The UI calls the verifier and shows the failing step. The stored bundle is unchanged.
- **/proof:** the anchored memo, its Solana Explorer link, and the CLI command for that file.
- **Attribution:** footer and per-panel wording from CoinGecko's attribution guide, once that wording is copied. Until then the guide is still unchecked (`SUBMISSION.md`).

No charts. No attack-gallery page.

## 6. Anchoring wallet

A dedicated low-balance wallet, separate from any personal wallet. Devnet airdrops for 7 Dec development. Mainnet needs a small SOL balance for the one published memo. Measure the fee on that transaction. Do not assume it. The keypair file lives outside the repo at `ANCHOR_KEYPAIR_PATH`. The public key goes into `anchor-keys.json`.

## 7. What a judge runs

- Open the Render URL (or local `proofline serve`) and use **Replay recorded data** / **Open the recorded Bonk memo**. No CoinGecko key.
- Clone, create a venv, install, and run `proofline verify` on a mainnet bundle in `examples/bundles/`. No CoinGecko key and no wallet.
- After the Analyst key expires (31 Dec 2026), generating a new memo needs the user's own key. The saved bundle still verifies without one.

## 8. Not in this architecture

Guard / `check_swap`, wallet connect, portfolio reports, Telegram briefs, charts, extra calculators, a third benchmark model, an open-ended question agent, and a Vercel React rewrite of the memo UI. Hosted Render app, `proofline mcp`, and the D-24 judge UX are in this submission. Designs that should survive are in `DECISIONS.md` under Later / v2.

Bittensor v2 reuses the core and adds `verifier/quorum.py`. See `BUILD_PLAN.md`.
