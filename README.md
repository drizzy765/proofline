# Proofline

**A Solana token due-diligence memo. Every number has a receipt.**

> STATUS: SCAFFOLD. Docs describe the memo. The commands below do not run yet. This banner stays until a fresh clone prints `VERIFIED`. The placeholder grep in `docs/BUILD_PLAN.md` catches it at submit time.

Long Tail submission, AI Agents track. The job, once the code exists: paste a Solana mint, or a ticker, and the agent writes one memo. It will collect CoinGecko evidence on its own. It will return a `VERIFIED` memo, or a `BLOCK` that names the firewall rule. A ticker will be resolved through a search receipt. If more than one candidate matches, the candidates will be shown and nothing will be guessed.

The memo has fixed lines and no free-form question:

1. Price in USD.
2. Market cap and FDV, each bound to its own field.
3. Best-pool liquidity.
4. Top-holder concentration, only if the key returns it.
5. One security flag, only if an endpoint for this key exists.

A missing line reads exactly `not available from CoinGecko`. There is no estimate. The holders and security probe is scheduled for 5 Dec 2026. Until that recording exists, whether those two lines bind is `TBD after real run`.

Built for the CoinGecko x Superteam **Long Tail** hackathon. Data by [CoinGecko](https://www.coingecko.com/en/api).

---

## 60-second judge check (target; does not run yet)

When the CLI exists, this check needs Python 3.11+. It does not need a CoinGecko key or a Solana wallet.

```powershell
# PowerShell (Windows)
git clone https://github.com/<OWNER>/proofline.git   # TBD after real run: GitHub user
cd proofline
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
proofline verify examples/bundles/<REPORT_FILE>.json   # TBD after real run: file from the first mainnet anchor
```

```bash
# bash / WSL / macOS
git clone https://github.com/<OWNER>/proofline.git   # TBD after real run
cd proofline && python3.11 -m venv .venv && source .venv/bin/activate
pip install -e .
proofline verify examples/bundles/<REPORT_FILE>.json   # TBD after real run
```

What that command will check, from the file alone:

1. Recompute the bundle hash.
2. Replay the receipt hash chain.
3. Re-run the number firewall. Every claim has to resolve to its receipt, field, unit, token, and time.
4. Read the Solana Memo transaction from a public RPC and compare it to the bundle hash. This is the only step that can print `VERIFIED`.

A good bundle will look like this. The wording is the target format. The signature is `TBD after real run`.

```
[ok]   bundle hash matches
[ok]   receipt chain intact (N receipts)
[ok]   N/N claims bound
[ok]   on-chain memo matches (cluster=mainnet-beta, sig=<TBD after real run>)
VERIFIED
```

VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.

Changing one digit in the bundle and running the command again will print `TAMPERED` (exit code 1). There is no hosted demo. After `proofline serve` exists, `http://127.0.0.1:8000/proof` will list the anchored memo and its Solana Explorer link.

---

## The problem

LLM market agents invent numbers, attach a real number to the wrong token or the wrong field, and keep using a number after it has gone stale. A citation next to a sentence does not catch those. The job is one Solana token and six lines, each line bound or explicitly unavailable.

## How it will work

```mermaid
flowchart LR
    U[Paste a mint or a ticker] --> R{Search receipt}
    R -->|more than one candidate| Q[Show candidates and stop]
    R -->|one mint| A[Memo agent]
    A -->|CoinGecko MCP, REST if MCP fails| L[(Receipt ledger)]
    A -->|fixed lines| F{Number firewall}
    L --> F
    F -->|rule fires| X[BLOCK with the rule id]
    F -->|every line bound or unavailable| B[Evidence bundle]
    B --> S[Solana Memo]
    S --> V{Read the memo back}
    V -->|hash matches| OK[VERIFIED]
    V -->|digit changed or RPC down| T[TAMPERED or UNVERIFIED]
    OK --> UI[Report page and local /proof]
```

1. **Receipts.** Each CoinGecko call, MCP first and REST as fallback, will store the request, the endpoint, the time, and the SHA-256 of the canonical response. The ledger will be append-only.
2. **Fixed claims.** A figure will be a claim bound to a receipt id, a JSON field path, a unit, a token (coin id or Solana mint, never a ticker), and an as-of time. The allowed calculators are `fdv`, `top_n_share`, and `liquidity_to_mcap`. `liquidity_to_mcap` is not a headline line.
3. **Firewall.** An invented number, a mislabeled field, a wrong unit, a wrong token, or an estimate will be a block. The result will name the rule. Failure of the checker will itself be a block.
4. **Solana.** The bundle hash will be written in a Memo transaction. `VERIFIED` will be printed only after that hash is read back.

Details: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/SPEC.md`](docs/SPEC.md).

## How CoinGecko API is used

CoinGecko will be the source of every bound figure. The agent will call the CoinGecko MCP, and REST will be the fallback. Both will write receipts. The API key will stay in the client. It will not be stored in a receipt and it will not be sent to the model.

Endpoint paths below are the ones the design expects. They are confirmed from recorded responses before they are used. See `docs/SPEC.md` section 8. Nothing in this table has been recorded yet.

| Memo line | CoinGecko data |
|---|---|
| Ticker resolution | search. Ambiguous results are shown and not guessed |
| Price, market cap, FDV | onchain token fields when the recording contains them; coin data as fallback. Market cap and FDV use different fields |
| Best-pool liquidity | onchain pools for network id `solana` |
| Top-holder concentration | onchain top holders, only if the 5 Dec probe returns rows. Otherwise the line is `not available from CoinGecko` |
| One security flag | the info or security field the probe actually returns. Otherwise the same unavailable sentence |
| Transport | CoinGecko MCP preferred, REST fallback. Docs MCP is used while building, to confirm fields |

The Demo key is the starting plan. The hackathon Analyst key, when the email arrives, is selected with `COINGECKO_PLAN` and `COINGECKO_API_KEY` in `.env`. CoinGecko attribution will be on every screen that shows CoinGecko data. The required wording is `Powered by CoinGecko API`, linked to `https://www.coingecko.com/en/api/`, with the official combination mark in that link.

## How Solana is used

- **Onchain data.** Pool liquidity, and holders or a security flag when the probe returns them, will come from CoinGecko's onchain endpoints. The network id is `solana`.
- **Evidence anchoring.** The memo's bundle hash will be written in a Memo instruction (`proofline:v1:<hash>`). Development will use devnet. The published judge bundle will use mainnet-beta.
- **Read-back.** The verifier will read that transaction from a public RPC. The one-digit tamper will fail at this check.

Wallet connect and portfolio reports are not part of this submission.

## Demo pair (real runs only)

No runs exist yet. Both rows stay `TBD after real run`.

| Run | What it has to show | Log |
|---|---|---|
| Baseline, no firewall | states a number the receipt does not contain | TBD after real run |
| Proofline memo | releases the fixed memo, or blocks and names the rule | TBD after real run |
| One-digit tamper | `proofline verify` prints `TAMPERED` | TBD after real run |

Screenshots: none yet. Two to four will be taken from these runs and placed in `docs/media/`.

## Benchmark

Bonus, and only after the judge path works. It is not the demo. If it is run: two models, ten sealed cases, raw logs, and a completion count beside the grounding rate (ordinary mint prompts that produced a released memo, how many blocked, and which rule fired). Protocol: [`docs/BENCHMARK.md`](docs/BENCHMARK.md).

This bonus has not been run. There is no metrics table until `bench report` prints one.

## Quickstart (target; the CLI does not exist yet)

```powershell
# PowerShell (Windows)
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env        # fill in values locally; never commit .env
pytest
proofline serve                    # target: http://127.0.0.1:8000
```

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
pytest
proofline serve
```

The memo command will be `proofline report --mint <solana-mint>` or `proofline report --ticker <symbol>`. There is no question argument and no `proofline mcp` command in this submission.

## Limitations

- A released memo will show what CoinGecko returned, bound to the right field. It will not show that CoinGecko was right.
- VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.
- Public bundles will carry the cited fields and a hash of the full response, not the full response (`docs/DECISIONS.md` D-09). Checking the full-body hash will need a refetch.
- Anchoring will show what was committed and when.
- The model will not be able to add a line, or to treat a missing field as safe to estimate.
- The bonus benchmark, if it is run, will be authored by the project owner. Ten cases will stay sealed, a baseline will be included, and raw logs will be published. Mutation cases are synthetic and are not the demo.
- The hackathon Analyst key expires 31 Dec 2026. After that, a new memo will need the user's own key. A saved bundle is supposed to verify without one.

## Hackathon submission note

- **Long Tail (CoinGecko x Superteam), AI Agents track.** This repo, built from 1 Dec 2026 onward. First-commit date: `TBD after real run`. The design reuses the owner's earlier ideas (no-fabrication contracts, a benchmark harness, a rule engine) and is a new codebase. Nothing has been copied in from another repo.
- **Later, disclosed:** a v2 for the Bittensor Global Hackathon, Track 3, is planned after Long Tail. Only work done for that round will be presented there. Cuts parked for later are listed in `docs/DECISIONS.md` and are not this submission.
- No CoinGecko Builder Kit recipe code is used. See `docs/SUBMISSION.md`.

## License

MIT, see [`LICENSE`](LICENSE). Copyright (c) 2026 Agoro Oluwatimilehin. CoinGecko data remains subject to CoinGecko's API terms.
