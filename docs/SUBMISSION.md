# SUBMISSION: Long Tail (AI Agents track) checklist

Source: the Long Tail listing, https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/ (read 5 Dec 2026). Only items stated on that page are listed as requirements. Items marked **(check)** are things the page did not fully specify; confirm them on the page or with the sponsor. Re-read the listing before submitting; it can change.

The submitted product is the Solana token due-diligence memo in `docs/DECISIONS.md` D-23. Judges use the Render live app (replay, no keys) and can still clone and run `proofline verify`. The public URL stays `TBD after real run` until Render exists.

## 1. Key dates (WAT unless noted)

| What | When | Source |
|---|---|---|
| Analyst-key access form | by 12 Dec, 23:59 UTC (13 Dec 00:59 WAT) | listing. Owner's notes say Timi already submitted the form. Confirm the key email has arrived on 5 Dec, not on 12 Dec |
| Holders and security probe | 5 Dec | plan. Lines stay unavailable if the key does not return them |
| Demo video finished | 11 Dec | plan. 12–13 Dec are blocked |
| Feature freeze | end of 11 Dec | plan |
| Our target submit date | **Mon 14 Dec** | plan. Polish only; freeze is already in effect |
| Submission deadline | 15 Dec 23:59 UTC (16 Dec 00:59 WAT) | owner-confirmed 2026-12-05. The 5 Dec listing page showed a countdown and did not print the date in the text we saved. Re-read the page before submitting |
| Winner announcement | 22 Dec 2026 | listing |
| Winners send CoinGecko account email | within 14 days of the announcement | listing, prize terms |
| Analyst key access ends | 31 Dec 2026 | listing, access terms |

12–13 Dec: no Proofline work (HackerRank Orchestrate).

## 2. What to submit (from the listing)

- [ ] A link to the **live app or demo**. Render hosts `proofline serve`. Replay needs no CoinGecko key. Put the real `*.onrender.com` URL in the README only after it exists.
- [ ] A **public GitHub repo**.
- [ ] A **demo video of up to 3 minutes** (YouTube, Loom or X), viewable by anyone with the link. Finished 11 Dec.
- [ ] A **README** containing:
  - [ ] setup steps that let a judge run it from the README
  - [ ] an `.env.example` (no real keys)
  - [ ] a short "How CoinGecko API is used" section
  - [ ] a "How Solana is used" section
  - [x] 2 to 4 screenshots or GIFs from real runs
  - [ ] for an existing project, what was built from 1 Dec onward (this repo is new; still state the first-commit date and say nothing was reused, or list exactly what was)
- [ ] **CoinGecko API data attributed wherever it is shown**, following CoinGecko's attribution guide. **(check)** Open the attribution guide (linked from the listing's developer resources) and copy the required wording and logo rules into the UI and README.
- [ ] Anything else (docs, deck) goes in the repo.

## 3. Eligibility and disqualification checks (from the listing)

- [ ] Built during the hackathon (from 1 Dec 2026). Commit history shows it. Do not import old code (see AGENTS rule 8).
- [ ] One project, one track. Do not enter Proofline in any other Long Tail track.
- [ ] CoinGecko API data is a core part of the product. Every bound figure comes from a CoinGecko receipt. The preferred transport is the CoinGecko MCP.
- [ ] The project uses Solana: onchain fields from CoinGecko's Solana endpoints where the probe returned them, and a Memo transaction that is read back. Wallet connect is not part of this submission.
- [ ] No API keys committed anywhere in history. Leaked keys or fabricated results remove the entry.
- [ ] Not a template, starter or Builder Kit recipe with a new skin. No recipe code used.
- [ ] A working build, not slides or mock-ups. The README stays in scaffold status until a fresh clone prints `VERIFIED`.
- [ ] Worldwide participation is subject to Superteam Earn's terms and CoinGecko's regional eligibility rules **(check)**: Timi confirmed on the access form that he is not in an excluded country.
- [ ] Key terms: use the key only for this project; do not share, sell or publish it; no multiple keys; do not work around rate limits.

## 4. Judges' lens (listing)

Usefulness (a real problem for a specific user; would someone use it next week), CoinGecko data at work, execution (works end to end; a judge can run it from the README), Solana integration (meaningful use), design and demo (clear UX, clear 3-minute story). Track lens: **does it act reliably on its own, and are its answers grounded in data.** The listing gives no numeric weights.

The user in the story pastes a Solana mint and gets a due-diligence memo, or a block that names the rule.

### Submission bullets (paste into Earn)

1. **Usefulness.** A KOL, analyst, or Discord mod pastes a Solana mint or ticker and gets one six-line memo, or a BLOCK that names the firewall rule. Artifact: https://proofline-gray-sigma.vercel.app/r/hand-built (10 recorded mints in replay).
2. **CoinGecko data at work.** Every printed figure is a claim bound to a saved CoinGecko receipt (endpoint, JSON path, unit, mint, as-of) or to `fdv` / `top_n_share` / `liquidity_to_mcap`. A ticker shows its search receipt. Artifact: click any row on `/r/hand-built`; catalog in `data/field_catalog.yaml`.
3. **Execution.** A fresh clone with no CoinGecko key and no wallet runs `proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta` and prints `VERIFIED`. Artifact: captured output in the README; `pytest` — 298 passed.
4. **Solana.** Each bundle hash is a Memo on mainnet-beta (`proofline:v1:<hash>`). `/proof` **Check chain now** reads that memo back this run; one edited digit is `TAMPERED`. Artifact: Explorer tx `pzCgvz85…` on Bonk; ten unique anchored mints.
5. **Design and demo.** Click-to-receipt, copy-citation, one-digit tamper, `/compare` (neutral diffs), `/blocks` (plain LLM vs FW-14). Artifact: `docs/video-shotlist.md` (owner records after ten consecutive `VERIFIED` chain checks). Video URL stays `TBD after real run`.

Demo video outline (max 3:00; **finished 11 Dec**; every number on screen comes from a logged real run):

1. 0:00–0:25 The job in one sentence: paste a Solana mint, get a memo whose numbers have receipts. Show one baseline sentence that states a number the receipt does not contain.
2. 0:25–1:15 The memo. Fixed lines. Click one number. Show the receipt, the field path, the unit, the token, and the as-of time. If holders or the security flag were unavailable on 5 Dec, the line reads `not available from CoinGecko`.
3. 1:15–1:50 The same evidence with one invented or mislabeled figure. The run ends `BLOCK` and the rule id is on screen.
4. 1:50–2:40 Tamper: change one digit. `proofline verify` prints `TAMPERED`. Then the untouched bundle prints `VERIFIED`, and the Explorer shows the memo. Say this sentence on screen, verbatim: "VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check."
5. 2:40–3:00 How the CoinGecko MCP is used, how Solana is used, and the README command a judge runs with no CoinGecko key. Include the bonus benchmark only if `bench report` has been run. Otherwise do not show a metrics table.

## 5. X thread (draft only; the owner posts it)

Tag **@coingecko_api** and **@superteam**. Post a progress thread during the build and a final one at submission. No numbers until a real run has produced them.

1. The hook: paste a Solana mint, get a due-diligence memo where every number has a receipt. GIF from a real run, or no GIF yet.
2. Fixed lines, receipts, firewall. A missing line reads `not available from CoinGecko`.
3. Solana: the bundle hash in a Memo transaction, read back. One digit changed, the check fails.
4. The demo pair: the baseline number, then the block with the rule id. Repo link and the 60-second check. Video link after 11 Dec.
5. Benchmark figures only if `bench report` printed them. Otherwise this post does not include a table.

## 6. Pre-submit checklist (14 Dec)

- [ ] Video finished on 11 Dec. The link opens while logged out.
- [ ] Placeholder grep clean (command in `BUILD_PLAN.md`). README has no scaffold banner and no `TBD`, because a fresh clone has printed `VERIFIED`.
- [ ] Repo is public. README renders, including the mermaid diagram.
- [ ] Fresh-clone run from the README works on Windows (PowerShell) and Linux/WSL.
- [x] `proofline verify examples/bundles/bonk-2026-12-05.json --cluster mainnet-beta` printed `VERIFIED` on 2026-12-06. A one-digit edit printed `TAMPERED`. No CoinGecko key used.
- [ ] `/proof` on the local server lists the anchored memo. The Explorer link opens.
- [ ] The VERIFIED sentence is on the report page, in the README, and in the video.
- [ ] Attribution is visible on the UI and in the README.
- [x] Screenshots or GIFs (2 to 4) from real runs are under `docs/media/` and referenced from the README. Recaptured from the live Vercel UI on 2026-12-13.
- [ ] Secrets check on the full history is clean.
- [ ] If the bonus benchmark was not run, the README says so and shows no metric table.
- [ ] Submission made. Confirmation captured.

## 7. Bittensor Track 3 (v2) short notes

Hackathon: 2026 Bittensor Global Hackathon (HackQuest), https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon. Dates 27 Nov 2026 to 12 Jan 2027. Deadlines on the page are UTC+8 (final: 12 Jan 2027, 11:59 PM UTC+8 = 4:59 PM WAT). Plan to submit by 10 Jan.

- Track 3, "Build with Bittensor Subnets": prizes $1,500 and $1,000 plus 5 community prizes of $100 (community voting).
- Judging criteria (weights from the page): product relevance and utility 20%, effective use of Bittensor subnets 20%, creativity and innovation 15%, technical execution and reliability 15%, product design and UX 10%, competitive advantage 10%, growth and commercialization 10%.
- Bonus for meaningful integration of multiple distinct subnets: 2 subnets +3, 3 subnets +6, 4 subnets +8, 5 or more +10. Integrations must be functional, demonstrable, and meaningful. Several endpoints of one subnet count as one. Maximum score 110.
- Reuse disclosure: the page-based research found no rule about reusing a project across two different hackathons. That is an inference. **Ask the organizers** and disclose the reuse in both READMEs. Draft question (the owner sends it): "I'm submitting a project to Track 3 that I also entered in a different hackathon (CoinGecko Long Tail, Dec 2026). The Bittensor version adds multi-subnet verification built inside your window. Is it okay to reuse the project's core with a clear disclosure of what is new? Is any extra disclosure needed?"
- The README must say what was built inside the window and what was reused. Do not present Long Tail results as Bittensor results.
- Long Tail cuts (Guard, wallet connect, portfolio reports, Telegram, the third model, charts, extra calculators, the open-ended agent, and a Vercel React rewrite) are recorded in `DECISIONS.md`. Hosted Render, `proofline mcp`, and D-24 UX are in this submission. They are not automatically the Track 3 project.
