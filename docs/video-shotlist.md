# Demo video beat sheet (2:20)

Record the product's own render. Do not build a Remotion re-creation of the UI.
Viewport 1440×900, cursor visible, no browser chrome. No passcode field, no
console, no `.env`, no key. The live beat uses an open live run on a recorded
mint; the chain check and tamper use the anchored Bonk memo.

One line is spoken verbatim, once, at the chain check. Everything else can be
captions and the product's own text on screen.

---

## 0:00–0:14 · Problem first

**Action:** Open `/blocks`. Hold the left card, **Plain LLM · no firewall**.
Point at one highlighted figure in the raw output: it has no receipt field, no
unit, no as-of time.

**Caption:** `A number with no receipt is a guess.`

**Voice (short):** “AI agents write confident token memos. Almost none of the
numbers can be traced.”

---

## 0:14–0:38 · Live fetch

**Action:** Open `/`. Keep **Live CoinGecko run** selected. Paste the recorded
Bonk mint and run it. Do not show the passcode field. Land on the live memo.

**On screen:** the `UNANCHORED` stamp, the line
`Anchoring runs on the CLI — this memo's receipts are live, its hash is not on chain.`,
and the six rows. No Verify block.

**Caption, exact:**

`live fetch · <UTC time> · not anchored`

Use the UTC time from the run's as-of stamp, e.g. `live fetch · 18:40 UTC · not anchored`.

**Voice:** “One mint, one live CoinGecko fetch, six figures. The receipts are
live; the hash is not on chain on this page.”

---

## 0:38–1:04 · Receipt drill-down, derived read, /batch

**Action:** Scroll the six rows once. Click **Price (USD)**. Hold the receipt:
endpoint, field path, unit, mint, as-of. Click **Copy citation** (do not paste).
Close it. Hold the derived read under the rows for one beat.

Cut to `/batch`. Hold the ten-row table. Point at the SLERF cell:

`— reserve exceeds market cap; the pool reserve includes the quote asset`

**Caption:** `Every cell opens its memo; every memo line opens its receipt.`

**Voice:** “The ratio is flagged when the pool reserve includes the quote asset.
The number is not dressed up as a clean percentage.”

---

## 1:04–1:26 · Chain check (speak the sentence here, once)

**Action:** Open `/proof`. On the Bonk (`hand-built`) row, click **Check chain
now**. Hold the wait; do not cut away. The second click is cached and instant if
you need a safety take, but the first read is the honest one. Hold **VERIFIED**,
slot, UTC time, endpoint.

**Spoken once, verbatim:**

> VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain
> hash all match. It does not mean the full response was republished or that the
> price is still current. Freshness is a separate refetch check.

**Caption:** `The hash is read back from Solana. Not from this page.`

---

## 1:26–1:46 · Tamper

**Action:** Open `/r/hand-built`. Click **Change one digit**. Hold **TAMPERED /
memo mismatch**. Point at the glyph and the word, not only the red. The stored
bundle is not written.

**Caption:** `One digit changes the file. The chain hash does not.`

---

## 1:46–2:04 · /blocks pair

**Action:** Open `/blocks`. Left: **Plain LLM · no firewall**, labelled raw
model output. Right: **BLOCK FW-14**. Hold both.

**Voice:** “Same receipts, two agents. The firewall refused to print the one
that could not bind its figures.”

**Caption:** `Provenance is not correctness. The firewall fails closed.`

---

## 2:04–2:16 · MCP

**Action:** Back to `/`. Scroll to **Or let your agent ask**. Hold the command:

```
proofline mcp --transport stdio
# tools: generate_verified_memo, verify_bundle, get_receipt
```

**Caption:** `Other agents get the same receipt-bound numbers.`

---

## 2:16–2:20 · Close

**Action:** Cut on the command or the repo URL. Hold the final card.

**On screen:**

```
github.com/drizzy765/proofline
proofline verify examples/bundles/bonk-2026-12-05.json
```

**Voice:** “Paste a mint. Get a memo. Check it yourself.”

---

## If a take fails

- **Live run fails:** do not fake it. Re-run the live path on a recorded mint;
  the open live mode needs no passcode and is rate-limited. If CoinGecko is down,
  stop and record later.
- **Chain check is slow:** the web check caches the last successful read for
  120 seconds and labels it `Verified N s ago · slot …`. The first read is the
  one to use in the take; a second take can use the cached label.
- **Chain check returns UNVERIFIED:** stop. Re-run the 10-in-a-row gate on
  `/proof`. Do not show an UNVERIFIED read in the video.

## Do not show

- The passcode field, console, `.env`, wallet, or any key.
- A `proofline verify` command on the unanchored live memo; that page has no
  Verify block.
- An unknown-mint error, charts, or a page outside this beat sheet.
