# Demo video shotlist (2:30)

Owner records this. Do not record until **Check chain now** has printed `VERIFIED` ten times in a row on `/proof` in the same session.

Record on the Next.js judge UI after this branch is deployed:

https://proofline-gray-sigma.vercel.app

Viewport 1440×900. Cursor visible. No voice-over script in this file — click order only. Do not linger on a figure long enough to invite a price-is-current reading. Say the VERIFIED sentence once, at the chain check.

Frozen copy on screen must stay untouched: the six line labels, the derived read, the VERIFIED sentence, and `not available from CoinGecko`.

---

## 0:00–0:12 · paste

1. Open `/`. Hold on the headline “Every number, on the record.”
2. Click the mint input. Type `bonk`.
3. Click **Write memo**.

## 0:12–0:32 · rows + ticker receipt

4. Land on `/r/hand-built?via=bonk`.
5. Point at the panel **resolved via CoinGecko search** (query, candidate count, chosen id, as-of).
6. Scroll the six rows once: Price (USD), Market cap, FDV, Best-pool liquidity, Top-holder concentration, Security flag.

## 0:32–0:52 · open receipt

7. Click **Price (USD)**.
8. Hold the receipt: endpoint, field path, unit, mint, as-of.
9. Click **Copy citation**. Do not paste it on screen.

## 0:52–1:02 · derived read

10. Point at the derived line under the rows (`Liquidity is … of market cap — …`). One beat. Do not treat it as a seventh memo line.

## 1:02–1:28 · chain check VERIFIED

11. Open `/proof`.
12. On the Bonk (`hand-built`) row, click **Check chain now**. Wait. Do not cut away during the wait.
13. Hold the result: **VERIFIED**, slot, UTC time, endpoint. Read the VERIFIED sentence on screen, verbatim:
    “VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.”

## 1:28–1:48 · Change one digit → TAMPERED

14. Open `/r/hand-built`.
15. Click **Change one digit**. The stored bundle is not written.
16. Hold **TAMPERED** / memo mismatch. Point at the glyph and the word, not only the red.

## 1:48–2:12 · /blocks pair

17. Open `/blocks`.
18. Left: **Plain LLM · no firewall**, label “raw model output, markdown unrendered.”
19. Right: **BLOCK FW-14**. One sentence: same receipts, the firewall refused to print.

## 2:12–2:28 · MCP line

20. Back to `/`. Scroll to **Or let your agent ask**.
21. Hold the command:

    ```
    proofline mcp --transport stdio
    # tools: generate_verified_memo, verify_bundle, get_receipt
    ```

## 2:28–2:30 · out

22. Cut on the command. No extra pages.

---

## Do not show

- Live mode or the passcode field.
- An unknown mint error, unless a take fails and you need a cutaway.
- Console, `.env`, or any key.
- A `UNVERIFIED` chain check. If one appears, stop and re-run the ten-in-a-row gate.
- Wallet, charts, or any control that is not in this list.

## If a take fails

Start over from step 1. Do not splice a VERIFIED from an earlier take onto a later click.
