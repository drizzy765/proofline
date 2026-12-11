# AGENTS.md: instructions for AI coding agents working on Proofline

Read this file first, then `docs/CONTEXT.md`, `docs/SPEC.md`, `docs/ARCHITECTURE.md`, `docs/BUILD_PLAN.md`. If something here conflicts with a chat instruction from the owner, the owner wins, except for HARD RULES (ask the owner before breaking one).

## 1. Project goal

Proofline's Long Tail submission is a **Solana token due-diligence memo**. The user pastes a Solana mint, or a ticker. The agent collects CoinGecko evidence on its own, writes one fixed memo, and returns either a `VERIFIED` memo or a `BLOCK` that names the firewall rule. Every figure is a claim bound to a saved CoinGecko response, or to one of three whitelisted calculators. Anything else fails closed. The bundle hash is anchored in a Solana Memo transaction. `proofline verify` prints `VERIFIED` only after reading that memo back from chain.

A ticker is resolved through a search receipt. More than one candidate: show the candidates and stop. Never guess.

Missing data is rendered exactly `not available from CoinGecko`. No estimates. Top-holder concentration and the security flag are lines only when the 5 Dec key probe returns them.

VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.

Target: CoinGecko x Superteam **Long Tail**, AI Agents track. Submit **14 Dec 2026**. Deadline 15 Dec 23:59 UTC. The video is finished **11 Dec**. 12–13 Dec have no Proofline work. Judges look at usefulness, CoinGecko data at work, execution from the README, Solana, design, and a 3-minute demo. Track lens: does it act reliably on its own, and are its answers grounded in data. Later: v2 for Bittensor Track 3 (due 12 Jan 2027), plus the cuts listed in `docs/DECISIONS.md`.

Owner: Timi (Agoro Oluwatimilehin). Windows + PowerShell; bash/WSL also fine. Prefer free tools and free tiers.

## 2. HARD RULES (non-negotiable)

1. **Never commit `.env`, API keys, keypairs or any secret.** `.env.example` has empty values only. Before every commit run the secret check in section 7.
2. **The CoinGecko key must never be logged, printed, stored in a receipt, bundle, or test fixture, sent to the LLM, shared, or published** (the hackathon key terms forbid sharing or publishing it). Only `coingecko/client.py` may send it, as a REST header or as the MCP transport's auth. It is never a URL, a query parameter, or a tool argument recorded on a receipt. Redact it in every exception and log line.
3. **Never fabricate** numbers, benchmark results, screenshots, tx hashes, signatures, URLs, quotes, or dates. If a value does not exist yet, write `TBD after real run` (docs) or raise (code). No hand-made fixtures that pretend to be real data: fixtures must be labelled `synthetic` in their metadata, and real captured fixtures must come from a recorded real run.
4. **The firewall fails closed.** Unknown, malformed, ambiguous, missing, or erroring means BLOCK. An RPC outage means `UNVERIFIED`, never `VERIFIED`. An ambiguous ticker is not a guess and is not `VERIFIED`.
5. **Tests are required** for the firewall, binding checks, calculators, canonicalization, hash chain, and anchor read-back. A change to those modules without tests is not done.
6. **Do not hand-edit** anything under `bench/runs/` or `examples/bundles/`. They are written by the runner or the CLI only. Fix the generator and re-run.
7. **No CoinGecko Builder Kit recipe code** (the "24/7 market agent" recipe or any other). Long Tail disqualifies reskinned templates. Write original code. You may read CoinGecko's public API docs.
8. **Keep it MIT and original.** No copy-paste from other repos, including the owner's older repos (Portara, Sell-Safe, RefPay), unless the owner approves and the README discloses it. Reimplement the ideas.
9. **Never touch the benchmark hold-out** (`bench/cases/holdout.sealed.json`): do not read it into prompts, tune against it, or run it before the final-run step in `docs/BENCHMARK.md`. Do not author that file before the judge path in `docs/BUILD_PLAN.md` is done.
10. No `git push --force`, no history rewrites, no creating or deleting remote repos, no posting anywhere (X, Telegram, Superteam) and no spending real SOL beyond the anchor wallet's small balance. Ask first.
11. Do not add dependencies with copyleft licenses. Prefer free tiers; do not add paid services.
12. **Long Tail scope is the fixed memo** in `docs/SPEC.md` section 4 and `docs/DECISIONS.md` D-23. Still cut: Guard / `check_swap`, wallet connect, portfolio reports, Telegram, a third benchmark model, charts, calculators other than `fdv`, `top_n_share`, and `liquidity_to_mcap`, an open-ended question agent, and a Vercel React rewrite of the memo UI. Do not create `src/proofline/mcp_server/` (use `src/proofline/mcp.py`). Owner override 2026-12-11: hosted judge web app on **Render** (whole FastAPI app), optional **Vercel static landing only**, `proofline mcp`, extra mainnet Memo txs, attack-gallery runs, `proofline bench`, and D-24 judge/user UX. Mainnet spend stays the small memo fees on the dedicated anchor wallet.
13. **Never guess a ticker.** Resolve it through a search receipt. If more than one candidate fits, show the candidates and stop with no memo and no market figures.
14. **A missing memo line is rendered exactly `not available from CoinGecko`.** Do not estimate, substitute another field, or soften the sentence. Holders and the security flag stay on that sentence unless the 5 Dec probe recorded the fields.
15. **README present tense is only for commands that run.** Keep `TBD` for the YouTube demo and any figure that has not been captured. The live Render URL is https://proofline-55q3.onrender.com. Do not delete the pre-submit banner until the video exists.

## 3. Architecture map

```
Memo agent (LLM) --tool calls--> CoinGecko client (MCP preferred, REST fallback)
        |                              |
        |                              v
        |                     Receipt ledger (SQLite, hash-chained)
        |                              |
        +--fixed lines + claims--> Number firewall
                                       |
                              Evidence bundle (+ bundle hash)
                                       |
                     Solana anchor (Memo) --> Verifier (read-back; refetch is separate)
                                       |
                     FastAPI + HTMX report page and /proof  |  `proofline verify`
```

## 4. Folder layout (target)

```
src/proofline/
  config.py            # pydantic-settings; reads env; never prints secrets
  canonical.py         # canonical JSON + sha256 helpers (single source of truth for hashing)
  ledger/              # models.py, store.py (SQLite, append-only, chain), export.py
  coingecko/           # client.py, mcp_client.py (preferred), rest fallback, endpoints.py, catalog.py
  claims/              # models.py (Claim, Binding, Calc), calc.py (fdv, top_n_share, liquidity_to_mcap)
  firewall/            # scanner.py, binding.py, rules.py, engine.py
  verifier/            # verify.py, drift.py, tolerances.py
  solana/              # anchor.py (send Memo), readback.py (fetch + parse), keys.py
  agent/               # runner.py (fixed memo only), prompts.py, llm.py, baseline.py
  api/                 # app.py, routes_*.py, templates/, static/
  bench/               # bonus only, after the judge path: runner.py, metrics.py, report.py, mutate.py
  cli.py               # typer: verify, report, serve, ledger, bench
data/field_catalog.yaml    # endpoint+path -> metric, unit; paths come from recorded responses
data/tolerances.yaml       # per-metric drift and max-age rules
bench/cases/*.json         # bonus suite; holdout.sealed.json is gitignored, its hash is committed
bench/runs/<run_id>/       # raw logs + manifest (generated; never hand-edit)
examples/bundles/          # the anchored judge bundle (CLI only; never hand-edit)
tests/                     # mirrors src/; tests/fixtures/ (labelled synthetic or recorded)
docs/                      # ARCHITECTURE, SPEC, BENCHMARK, BUILD_PLAN, SUBMISSION, DECISIONS, CONTEXT
```

Do not create `guard/` or `mcp_server/` for Long Tail. Those designs live in `docs/DECISIONS.md`.

## 5. Module contracts (summary; full schemas in `docs/SPEC.md`)

| Module | Public contract | Must never |
|---|---|---|
| `canonical` | `canonical_json(obj) -> bytes`, `sha256_hex(bytes) -> str`. Deterministic across runs and OSes. | Be re-implemented elsewhere. All hashing goes through here. |
| `ledger` | `append(receipt_draft) -> Receipt` (assigns `seq`, `prev_hash`, `entry_hash`); `get(receipt_id)`; `verify_chain() -> ChainReport`. | Update or delete rows. SQLite triggers must forbid it. |
| `coingecko.client` | `call(endpoint_key, params, *, transport) -> Receipt`. Prefer the CoinGecko MCP transport. Fall back to REST. Every outbound call appends a receipt, including failures. | Put the API key in a URL, a receipt, a log, a tool argument, or an exception message. |
| `claims` | Pydantic models for the memo, `Claim`, `Binding`, `CalcBinding`. Registry is `fdv`, `top_n_share`, `liquidity_to_mcap`. | Allow another calculator, or a calculator whose inputs are not bound claims. |
| `firewall` | `check(memo, ledger, catalog, now) -> FirewallResult{ok, violations[]}`. A block names the rule id. | Return ok on any exception. Render any unavailable sentence other than `not available from CoinGecko`. |
| `verifier` | `verify(bundle, *, rpc, refetch=False) -> VerifyResult{status, steps[]}`. | Return `VERIFIED` without a matching on-chain memo read back this run. Treat refetch as part of that status. |
| `solana.anchor` | `anchor(bundle_hash, cluster) -> AnchorRecord{signature, slot, signer}` | Anchor a hash that did not pass the firewall. |
| `solana.readback` | `read_memo(signature, rpc) -> str` (`finalized`) | Trust any server-provided anchor info over the chain. |
| `agent.runner` | `run_memo(mint or ticker, llm, tools) -> Memo \| Blocked \| Ambiguous \| Unresolved` | Accept a free-form question. Guess a ticker. Emit a number outside a claim. |
| `bench` | Bonus. `run(suite, system, model) -> run_dir` writes raw logs and a manifest with file hashes. | Be edited by hand, skip a failed case, or run before the judge path is done. |

## 6. Coding conventions

- Python 3.11, full type hints, `from __future__ import annotations`, pydantic v2 models for every boundary (API, bundle, claim, receipt, memo).
- Money and ratios: use `decimal.Decimal` for claim values and calculators. Parse JSON floats with `parse_float=Decimal`. Never compare floats for equality.
- Small pure functions. No global state. Inject the clock (`now`), the HTTP or MCP transport, and the RPC so tests stay offline.
- Tests: `pytest`, offline by default. Anything that hits the network is `@pytest.mark.live` and is excluded unless `-m live`.
- Errors: raise typed exceptions (`BindingError`, `ChainError`, ...). No bare `except`. The firewall turns every exception into a violation.
- Logging: structured, no secrets, no full CoinGecko bodies at INFO.
- Style: `ruff` (line length 100). Docstrings state the contract and the failure modes.
- Commits: small, imperative subject (`firewall: reject unit mismatch`). Never commit generated DBs or keys.
- UI: server-rendered FastAPI + Jinja2 + HTMX, minimal JS, accessible. CoinGecko attribution on every data screen. The report page shows the VERIFIED sentence from section 1 verbatim.

## 7. Commands

PowerShell (Windows):

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env            # owner fills values; never commit
pytest                                  # offline unit tests
pytest -m live                          # live tests, need keys (owner runs these)
ruff check . ; ruff format --check .
mypy src
proofline serve                         # http://127.0.0.1:8000
proofline verify examples\bundles\<file>.json
proofline report --mint <solana-mint>
# secret check before commit:
git diff --cached --name-only | Select-String -Pattern '\.env$|keypair|id\.json'
git diff --cached | Select-String -Pattern 'x-cg-|COINGECKO_API_KEY=.+|BEGIN (RSA|PRIVATE)'
```

bash / WSL:

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]" && cp .env.example .env
pytest && ruff check . && ruff format --check . && mypy src
git diff --cached --name-only | grep -E '\.env$|keypair|id\.json'
git diff --cached | grep -E 'x-cg-|COINGECKO_API_KEY=.+|BEGIN (RSA|PRIVATE)'
```

Any hit from the secret check means stop and unstage. `proofline bench` is the bonus runner and is out of scope until `docs/BUILD_PLAN.md` says the judge path is done. The commands above are the target. The README must not describe them as working while the scaffold banner is up.

## 8. Definition of done (per module)

- **canonical**: golden-vector tests (key order, unicode, big ints, Decimal, nested arrays). Same bytes on Windows and Linux.
- **ledger**: append, get, chain verify. A trigger test tries UPDATE and DELETE and both fail. A tamper test edits a row with raw SQL and `verify_chain` fails at that seq.
- **coingecko.client**: a receipt for success and for failure, for the MCP transport and for the REST fallback. The key-redaction test covers the receipt, `repr`, a log capture, and exception text. Retries respect rate limits. Offline tests do not hit the network.
- **claims/calc**: table tests for `fdv`, `top_n_share`, and `liquidity_to_mcap`, including zero, negative, and missing input. The registry rejects any other name. Versions are pinned on the binding.
- **firewall**: one test per rule id in `docs/SPEC.md` section 5, plus property tests for the scanner (digits, separators, `1.5M`, `1,5`, number words, unicode digits, markdown tables). A missing line that uses any sentence other than `not available from CoinGecko` fails. No rule may pass on an exception.
- **verifier**: tolerance table tests. Staleness test with a fake clock. Drift test with a mocked refetch, and that result is not `VERIFIED` by itself. `VERIFIED` only after a mocked chain read-back matches. A one-digit edit is `TAMPERED`. Every failing step maps to a distinct status.
- **solana**: devnet integration test marked live. Parser test uses the memo-tx JSON recorded from that real devnet run. Cases for mismatched, missing, and wrong-signer memos.
- **agent**: a run on a recorded tool transcript produces the fixed memo and passes the firewall. A fabricated or mislabeled variant is blocked and the rule id is asserted. An ambiguous ticker produces candidates and zero claims.
- **api/ui**: click-to-receipt works. `/proof` lists the anchored memo with an Explorer link. The one-digit tamper fails at the on-chain check on screen. The VERIFIED sentence is visible. Attribution is visible.
- **bench** (bonus): the runner is deterministic given cached model outputs. Manifest hashes verify. Raw logs include failures. The metrics script recomputes grounding rate and the completion count from raw logs only.
- **docs**: no `TBD` left where a real value now exists. README commands are in the present tense only after a fresh clone has printed `VERIFIED`.

## 9. Workflow for an agent session

1. Read today's section of `docs/BUILD_PLAN.md`. Do that scope. Do not pull Later / v2 work forward.
2. Confirm CoinGecko endpoint paths, params, and response fields with the CoinGecko Docs MCP or the docs before coding them. Never guess a field path. Record the real response without the key, and base the field catalog on that file.
3. On 5 Dec, probe holders and the security flag before treating those lines as required. Write the result in `docs/DECISIONS.md`.
4. Write the test first for firewall and binding code.
5. Run `pytest`, `ruff`, and the secret check. Report what passed and what was not run.
6. Update `docs/DECISIONS.md` when you change anything it records.
7. If a key, a wallet, or a decision is missing, stop and ask the owner. Do not fake it.

## 10. Things that disqualify the entry (Long Tail)

Leaked API keys, fabricated results, a template or Builder Kit recipe with a new skin, mentioning CoinGecko without meaningful API use, slides or mock-ups without a working build, one project entered in several Long Tail tracks.
