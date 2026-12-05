# CONTEXT: background for agents

## 1. Who and why

Timi (Agoro Oluwatimilehin) builds with AI coding agents on Windows/PowerShell, and enters hackathons where he has a realistic shot at cash prizes. He prefers small fields and free tools. This repo is his main bet for the CoinGecko x Superteam **Long Tail** hackathon (AI Agents track), then continues as v2 for Bittensor Track 3.

Do not ask him to spend money. Free tiers only. Be efficient: he is conserving AI credits, so keep output tight and avoid long exploratory runs.

## 2. The hackathon (Long Tail, AI Agents track)

- Two-week Solana hackathon by CoinGecko API and Superteam. The AI Agents listing shows a $27.31k total prize value: 1st to 3rd get USDC ($3,000, $2,000, $1,250) plus a one-year CoinGecko Lite plan; 4th and 5th get a one-year Analyst plan, no cash. At last read of the listing (5 Dec 2026): 137 submissions, and the count was still moving.
- The track asks for agents that do real work with live market and onchain data. "The best agents are grounded, with every number traceable to data rather than invented." Track lens: *does it act reliably on its own, and are its answers grounded in data?*
- Judging: usefulness, CoinGecko data at work, execution (a judge can run it from the README), Solana integration, design and a 3-minute demo.
- Disqualifiers: leaked keys, fabricated results, template or Builder Kit reskins, mentions of CoinGecko without meaningful use, slides without a build, one project in several Long Tail tracks.
- The listing's first example is a token due-diligence memo. That is the Long Tail submission. The trust machinery (receipts, firewall, on-chain read-back) is how the memo is grounded. The other four examples, and the cuts in `DECISIONS.md`, are not this submission.
- Full requirements: `SUBMISSION.md`.

## 3. Idea in one paragraph

A person pastes a Solana mint, or a ticker. Proofline gathers CoinGecko evidence on its own, preferring the CoinGecko MCP and falling back to REST, and writes a one-page due-diligence memo with a fixed set of lines. Every figure is a claim bound to a receipt. A ticker with more than one candidate is shown to the user and is not guessed. Missing data reads exactly `not available from CoinGecko`. The run returns a `VERIFIED` memo after the bundle hash is read back from a Solana Memo transaction, or a `BLOCK` that names the firewall rule. A judge re-runs that check with `proofline verify` and no CoinGecko key. The sentence that defines `VERIFIED` is in `DECISIONS.md` D-23.

## 4. Review feedback already folded into the design

- Make Solana do real work: the verifier reads the hash back from chain. The on-screen tamper fails there.
- Provenance is not correctness: a real number can be bound to the wrong field, unit, or token. Market cap and FDV each have their own field. The firewall blocks a swap.
- The demo is one live memo and one baseline that states a number the receipt does not contain. A large attack gallery and a self-authored mutation table are not the lead. If the bonus benchmark runs, 10 cases stay sealed, raw logs are published, and the completion count sits beside the grounding rate.
- Schedule: the video is finished on 11 Dec. 12–13 Dec are blocked (HackerRank Orchestrate). Feature freeze is the end of 11 Dec. 14 Dec is polish and submit. The Analyst key may arrive late, so start on the Demo key. Holders and the security flag are probed on 5 Dec before those lines are treated as required.

## 5. Lessons from the NEAR hackathon winners (Nov 2026)

Source: `near-winners-lessons.md` (39 winners, 4 Dec 2026). Timi's own entry (Podlock) did not place. The winners differed in ways that apply here:

1. **Real money on mainnet** when the track is about money. Strong verification can carry a project that is not a payments app. For Proofline: one real memo on mainnet-beta, listed on `/proof`.
2. **A 60-second self-check that does not trust the team.** AI screeners compare README claims with the tree. `proofline verify` is that check. Present tense in the README is only for commands that run.
3. **Show one failure for real.** The hero is the baseline number the receipt does not contain, the block that names the rule, and the one-digit tamper failing on chain. A large gallery UI is out of this submission.
4. **Use the host's flagship tech.** The agent pulls evidence through the CoinGecko MCP. Solana shows up as onchain fields in the memo and as a memo transaction that is read back.
5. **Other agents as users** (MCP server, `llms.txt`) waited. For Long Tail, the CoinGecko MCP is the integration. Proofline's own MCP server is a v2 bonus after the memo path is verified.
6. **Required items are hard gates.** Ship the video on 11 Dec. Grep the README for placeholders before submitting.
7. **One sharp job in the first line:** paste a Solana mint, get a memo whose numbers have receipts.
8. **Freeze at the end of 11 Dec.** 12–13 Dec have no Proofline work. Re-run the README check before submit on 14 Dec.

AI and code screeners ran first in NEAR and checked README claims against code. Assume the same here. Do not claim a feature that is not implemented and tested.

## 6. What winning needs here (judges' lens mapped to work)

| Lens | What proves it | Where |
|---|---|---|
| Usefulness | a person pastes a Solana mint and gets a due-diligence memo, or a block that names the rule | README, report page |
| CoinGecko data at work | each bound line traces to a CoinGecko MCP receipt (REST fallback allowed); holders and security only if the 5 Dec probe returned them | receipts, field catalog |
| Execution | a fresh clone runs `proofline verify` on the mainnet bundle and prints `VERIFIED` | 60-second check |
| Solana | onchain fields in the memo, plus the hash read back from chain; `/proof` links to Explorer | anchoring, verifier, report |
| Design and demo | click-to-receipt, one-digit tamper, the VERIFIED sentence, a 3-minute video finished 11 Dec | UI, `SUBMISSION.md` |
| Reliability | the agent finishes the fixed memo on its own; completion count beside grounding rate if the bonus benchmark runs | `BENCHMARK.md`, demo pair |

## 7. Honesty rules (these decide disqualification and trust)

Fabricated results disqualify. No benchmark numbers, tx hashes, signatures, screenshots, or "tested on" claims unless they came from a real run in this repo. Label synthetic fixtures. Missing results stay `TBD after real run` until submit, and at submit the README either carries a real value or says the bonus was not run. State limitations in the README, including the VERIFIED sentence. Prefer a smaller true claim to a bigger unproven one.

## 8. Timeline and neighbours

- 5–7 Dec: receipts, firewall, one real memo, devnet anchor, then mainnet. See `BUILD_PLAN.md`.
- 8–11 Dec: judge path. Video finished 11 Dec. Feature freeze that day.
- 12–13 Dec: HackerRank Orchestrate. No Proofline work planned.
- 14 Dec: polish and submit. Deadline 15 Dec 23:59 UTC.
- 14–21 Dec: Dark Factory (task secret until about 12 Dec; separate prep, not this repo).
- 16 Dec to 3 Jan: v2 for Bittensor Track 3, submit by 10 Jan (deadline 12 Jan, 4:59 PM WAT).
- Analyst key, if received, ends 31 Dec.

## 9. Glossary

- **Receipt**: stored record of one CoinGecko call, MCP or REST, with a hash of the response.
- **Claim**: a number on the memo, bound to a receipt field or to `fdv`, `top_n_share`, or `liquidity_to_mcap`.
- **Binding**: receipt id + JSON field path + unit + token + as-of time.
- **Firewall**: deterministic checker. Unbound, mis-bound, estimated, or unexpected numbers block the memo.
- **Memo**: the fixed-line due-diligence page. Not a free-form answer.
- **Bundle**: memo + receipts (with excerpts) + hashes. Its hash is anchored.
- **Anchor**: Solana Memo transaction containing the bundle hash.
- **Verified**: "VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check."
- **Block**: the firewall rejected the memo and named the rule.
