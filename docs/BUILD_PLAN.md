# BUILD_PLAN: 5 to 14 Dec 2026 (all dates WAT, Africa/Lagos)

Goal: submit Long Tail (AI Agents track) on **Mon 14 Dec**. Deadline: **Tue 15 Dec 23:59 UTC** (Wed 16 Dec 00:59 WAT). Feature freeze is the end of **Fri 11 Dec**. Do not plan new work on the 15th.

The submission is one job: a Solana token due-diligence memo. Scope and cuts: `docs/DECISIONS.md` D-23 and Later / v2.

## Order that must be real

Do these in order. A later step does not start by skipping an earlier one.

1. **Record real CoinGecko responses** for one Solana mint: search or token lookup, price, and a pool, plus holders and security if the key returns them. Confirm every field path from those recordings. The holders and security check is on **5 Dec**, before those lines are designed as required claims. If the key does not return them, those lines render exactly `not available from CoinGecko`.
2. **Firewall.** A hand-built memo from that data passes. The same memo with one invented or mislabeled figure is blocked, and the result names the rule id.
3. **Anchor.** One bundle on devnet, then the same check on mainnet. `proofline verify` prints `VERIFIED` only after reading the memo back. Changing one digit prints `TAMPERED`.
4. **Demo pair.** One live model run on that evidence, plus one plain-agent baseline that states a number the receipt does not contain.
5. **Pages.** A report page where every number opens its receipt, and a `/proof` row with the Solana Explorer link.

The public benchmark is a bonus after this judge path works. Keep 10 sealed cases if it is run. Do not lead the demo with self-authored mutation tests.

## Constraints

- **5–7 Dec:** step 1 through step 3 (receipts, firewall, one real memo, devnet anchor, then mainnet).
- **8–11 Dec:** judge path. Verify CLI, click-to-receipt, tamper on screen, 2–4 real screenshots, and the demo video **finished on 11 Dec**.
- **11 Dec start:** finish the remaining page first. `/proof` and the tamper control are built on pull request #9 and are not on `main`. The report page is already on `main`. Deploy stays local (`proofline serve` at `http://127.0.0.1:8000`), per D-18. A public host is not scheduled. Screenshots and the video come after that page is on `main`.
- **12–13 Dec:** blocked. HackerRank Orchestrate. No Proofline work planned.
- **14 Dec:** polish and submit. The feature freeze is already in effect.
- Demo key first. Analyst key if the email has arrived. Never wait for it, and do not leave that check until 12 Dec.
- Dark Factory setup is outside this repo. It happens on the night of 11 Dec only after the video link opens while logged out. It must not push Proofline work onto 12–14 Dec.
- Timi works with AI coding agents: each day's items are sized to be handed to an agent with `AGENTS.md`.
- Offline foundation is in the tree: config, canonical JSON, and the append-only ledger. `pytest` passed for those on 5 Dec 2026. The mint recording is not done. Check a box only when the run is real.

Legend: [ ] todo.

## 5 Dec (Sat): record one mint

- [ ] Owner creates the public GitHub repo `proofline` and the first commit, if that is not done. The first-commit date is part of "built during the hackathon".
- [x] Scaffold from `AGENTS.md` section 4 so `pytest` is green on an empty test. `pyproject.toml` already exists. Add `.env.example` with empty values only. Do not create or commit `.env`.
- [x] Pick the one Solana mint (open question in `DECISIONS.md`). Probe the key with live calls for search or token lookup, price, and one pool. The same day, call holders and the security endpoint.
- [x] Record sanitized responses in `tests/fixtures/recorded/`. The key never appears in the files. Label them as recorded, with the date.
- [x] Write the probe result into `DECISIONS.md`: holders returned or not; security field present or not. Absent lines are `not available from CoinGecko`. Do not invent a field path.
- [x] Confirm Analyst-key email status. Note it. Keep going on the Demo key if the Analyst key is missing. The owner set the key, and the Analyst-gated holders call returned 200.
- [x] `canonical.py` with golden vectors. `config.py` reads env and does not print secrets.
- [x] Ledger: models, SQLite store, append-only triggers, `verify_chain`, tamper test.
- [x] Done when: the recorded fixtures exist, the holders/security result is written down, and `pytest` is green.

## 6 Dec (Sun): receipts and the firewall

- [x] `coingecko/client.py` REST `call()` appends a receipt for success and failure, redacts the key, and retries HTTP 429. The MCP client stays a stub. Tool names are recorded in `docs/DECISIONS.md`. Wiring `execute` is later.
- [x] Field catalog entries only for paths present in the 5 Dec recordings.
- [x] Claims, system rendering, and the three calculators (`fdv`, `top_n_share`, `liquidity_to_mcap`).
- [x] Firewall rules in `docs/SPEC.md` section 5, including the exact unavailable sentence and the fixed memo lines. One failing test per rule.
- [x] Done when: a hand-built memo from the recorded data passes, and the same memo with one invented or mislabeled figure is blocked with the rule id.

## 7 Dec (Mon): devnet, then mainnet

- [x] `solana/anchor.py` and `readback.py`. Anchor the one memo on **devnet**. Save the real memo-tx JSON from that run as a fixture. Tests: match, mismatch, missing memo, wrong signer, RPC down returns `UNVERIFIED`.
- [x] Devnet faucet funded the anchor wallet. Public key is in `anchor-keys.json`. The keypair stays outside the repo (`ANCHOR_KEYPAIR_PATH`).
- [x] `proofline verify tests/fixtures/solana/devnet-bundle.json --cluster devnet` printed `VERIFIED` on 2026-12-06. Signature `3M97HHTf7cHpNSHgCu4CdHUSVnjZq4i3cygyaz68n9A568hWDRfVWyKviYksqBjmFWoiroqnXZye46auVZW6arsy`. A one-digit copy printed `TAMPERED`. No new transaction was sent for that check.
- [x] Anchored the Bonk bundle on **mainnet-beta** on 2026-12-06. `scripts/anchor_mainnet.py` wrote `examples/bundles/hand-built.json`. Signature `pzCgvz85tGXu5p1oAHsSGYFGtdmfbajzhHGJA2WXTL94nkKu7GZkcBixsa6VqhbcNUj6j9G1vbJ8YRfMT1q4QkR`. Slot `478345387`. Block time `2026-12-06T22:11:02Z`. Fee 5000 lamports.
- [x] `proofline verify examples/bundles/hand-built.json --cluster mainnet-beta` printed `VERIFIED`. A one-digit copy printed `TAMPERED` and exited 1. The judge check uses no CoinGecko key.
- [x] The wallet balance was read before the send. It was above 0. The signature is the one the RPC returned.
- [x] Done when: devnet and mainnet have each produced a real read-back, and the one-digit tamper fails.

## 8 Dec (Tue): verify CLI and the report page

- [x] `proofline verify` exit codes match `docs/SPEC.md` section 9.
- [x] Report page `/r/{id}`: every number opens its receipt (endpoint, field, unit, token, as-of). The page shows the VERIFIED sentence from D-23 verbatim. Checked in a browser on 2026-12-07 at `http://127.0.0.1:8000/r/hand-built`. The six clicks stayed on this machine.
- [x] Missing lines show exactly `not available from CoinGecko`. The recorded Bonk memo has no missing line. The HTML test covers a fixture that uses that sentence, and a different sentence is not shown.
- [x] CoinGecko attribution on the report page: `Powered by Coingecko API`, linked to `https://www.coingecko.com/en/api/`.
- [x] Done when: a local page opens a receipt for each bound number on the recorded memo. Done on 2026-12-07. `/proof` and the tamper control stay on 10 Dec.

## 9 Dec (Wed): the demo pair

- [x] `agent/runner.py` runs the fixed memo only. Mint or ticker. Ambiguous ticker shows candidates and emits no claims. Model output is the memo schema. Retries are logged. After N failures the run is `blocked` and names the rule.
- [x] One live model run on the same recorded evidence.
- [x] One plain-agent baseline, same evidence, that states a number the receipt does not contain.
- [x] Keep both logs. This pair is the demo. Do not write a transcript by hand.
- [x] Done when: both runs exist on disk and the baseline number is one the receipt does not contain.

## 10 Dec (Thu): tamper on screen and `/proof`

- [ ] Tamper control edits a copy of the bundle by one digit and shows the failing step, ending in the on-chain mismatch. It does not mutate the stored bundle.
- [ ] `/proof` lists the anchored memo with the Solana Explorer link and the `proofline verify` command.
- [ ] Ambiguous-ticker screen shows candidates and no market figures, if a real ambiguous search has been recorded. If it has not, do not fake one.
- [ ] Done when: a person can click a number, tamper one digit, and open the Explorer row from this machine.

## 11 Dec (Fri): screenshots and the video

Start here. The report page is on `main`. Finish the remaining page before any screenshot, video, or README rewrite. 12–13 Dec are blocked, so this page does not slip past 11 Dec.

- [ ] Land `/proof` and the tamper control from pull request #9 (`proof-page`, https://github.com/drizzy765/proofline/pull/9). They are built. They are not on `main`. Merge only when the owner asks.
- [ ] Leave the ambiguous-ticker screen out. No real ambiguous search has been recorded.
- [ ] `origin/memo-front-door` (`bfab3a4`, local home that replays saved receipts) is not part of this start. Do not fold it in unless the owner says it is in scope.
- [ ] Deploy is local, per D-18: `proofline serve` at `http://127.0.0.1:8000`. A public host is not in this plan. 14 Dec is README and submit, not a new host.
- Demo-pair logs are on disk: `logs/demo/proofline.jsonl` and `logs/demo/baseline.jsonl`. The proofline run is a firewall block. Do not hand-write a passing memo. Screenshots of that run wait until `/proof` is on `main`.
- [ ] Capture 2–4 screenshots or GIFs from the real runs. Commit them under `docs/media/`. No mock-ups.
- [ ] Record the 3-minute video (`docs/SUBMISSION.md` section 4). Upload it. Open the link while logged out.
- [ ] Fresh clone in a new folder: install, then `proofline verify` on the mainnet bundle prints `VERIFIED`.
- [ ] **Feature freeze when the video link works.** After this, only a broken judge path, README text, and docs.
- [ ] Bonus benchmark only if steps 1–5 and the video are already done and time remains today. Otherwise it does not ship. Protocol if it does: `docs/BENCHMARK.md`, two models, 10 sealed cases, completion count, mutation tests kept off the video.
- [ ] Night: Dark Factory prep, outside this repo, only after the logged-out video check.
- [ ] Done when: the video is finished and a stranger can verify the mainnet bundle.

## 12–13 Dec (Sat–Sun): blocked

No Proofline work. Orchestrate runs from 12 Dec 1:30 PM WAT through 13 Dec 1:30 PM WAT. Do not use these days for the MCP server, the benchmark, README numbers, or bug fixes.

## 14 Dec (Mon): polish and submit

Feature freeze is already in effect. Allowed work: fill the README from artifacts that already exist, secret check, placeholder grep, submit.

- [ ] Placeholder grep (below). README has no `TBD` and no scaffold banner. That is allowed only because a fresh clone has printed `VERIFIED`. If it has not, do not submit a README that claims it has.
- [ ] Where the bonus benchmark was not run, the README says it was not run. It does not contain a table of invented metrics.
- [ ] Secret check on the whole history: `git log -p | Select-String -Pattern 'COINGECKO_API_KEY=.+|x-cg-'` returns nothing. `.env` and keypairs are untracked.
- [ ] `pytest` green. Tag `v1.0-long-tail`.
- [ ] Post the X thread (`docs/SUBMISSION.md` section 5), tagging @coingecko_api and @superteam. The owner posts it.
- [ ] Submit on Superteam Earn (repo, video, and the local-run README; a public hosted URL is not part of this submission). Screenshot the confirmation.
- [ ] Stop. Dark Factory starts this day.

Placeholder grep (run before submit):

```powershell
Select-String -Path README.md,docs\*.md,AGENTS.md -Pattern 'TBD|TODO|PLACEHOLDER|STATUS: SCAFFOLD|<OWNER>|<PUBLIC_URL>|<REPORT_FILE>|VIDEO_URL|<fill' -CaseSensitive:$false
```

```bash
grep -rniE 'TBD|TODO|PLACEHOLDER|STATUS: SCAFFOLD|<OWNER>|<PUBLIC_URL>|<REPORT_FILE>|VIDEO_URL|<fill' README.md docs AGENTS.md
```

At submit time the README must have none of these. `docs/BENCHMARK.md` and `docs/DECISIONS.md` may still say `TBD` for work that did not run. The README must say that work did not run, in a sentence that contains no `TBD`.

## If 5–11 Dec slips

Protect, in this order: recorded receipts and a catalog taken from them; the firewall pass and the named-rule block; devnet then mainnet read-back and the one-digit tamper; the live-model and baseline pair; click-to-receipt and `/proof`; screenshots and the video on 11 Dec.

The bonus benchmark is the first thing to drop. Everything under Later / v2 in `DECISIONS.md` stays dropped. Do not drop the on-chain read-back or the video.

## v2 (Bittensor Track 3): 16 Dec to 3 Jan, submit by 10 Jan

Real deadline: 12 Jan 2027, 11:59 PM UTC+8 (4:59 PM WAT). Dark Factory overlaps until 21 Dec. The Analyst key ends 31 Dec.

The Long Tail cuts live in `DECISIONS.md` under Later / v2. They are not the Bittensor submission by themselves.

- [ ] Ask the organizers whether a project already submitted elsewhere may enter Track 3 (`SUBMISSION.md` section 7). Do this on 16 Dec at the latest.
- [ ] Verifier quorum across distinct subnets (candidates: Chutes SN64, Targon SN4, Desearch SN22). Verify each endpoint and its access terms in the sponsor's docs before relying on it.
- [ ] Proofline MCP server only after the Long Tail memo path has been verified.
- [ ] README v2 section: what is new since Long Tail; honest limits; per-subnet integration table.
- [ ] Freeze 8 Jan, submit by 10 Jan.
