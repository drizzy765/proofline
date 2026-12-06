# Implementation Plan: Phase 3, verify the devnet bundle

## Status

Phase 2 is complete and merged. The devnet memo is already on chain. `proofline verify` printed `VERIFIED` for that memo on 2026-12-06. This plan does not send another transaction and does not spend mainnet SOL.

Recorded devnet run, written by `scripts/anchor_devnet.py`:

- Signature: `3M97HHTf7cHpNSHgCu4CdHUSVnjZq4i3cygyaz68n9A568hWDRfVWyKviYksqBjmFWoiroqnXZye46auVZW6arsy`
- Explorer: https://explorer.solana.com/tx/3M97HHTf7cHpNSHgCu4CdHUSVnjZq4i3cygyaz68n9A568hWDRfVWyKviYksqBjmFWoiroqnXZye46auVZW6arsy?cluster=devnet
- Signer: `GdCnP3gKKrymijKTnww99RNJQvUb7UHdPYDPnporcgrY`
- Slot: `530195216`
- Fee: 5000 lamports (`0.000005` SOL)
- Public keys: `anchor-keys.json`
- Bundle preimage, no anchor block yet: `tests/fixtures/solana/devnet-bundle.json`
- Chain response: `tests/fixtures/solana/devnet-memo-tx.json`

`classify_readback` can already return `ok`, `TAMPERED`, `MISSING`, `WRONG_SIGNER`, or `UNVERIFIED`. It must not print `VERIFIED`. Only the new `verify` function may do that, and only after V1 through V5 pass on this run.

## Overview

`proofline verify` reads a bundle file and the Solana transaction it names. It prints `VERIFIED` only when the schema, the bundle hash, the receipt chain, the excerpt checks, and a finalized memo read-back all pass. A one-digit edit of the bundle prints `TAMPERED`. An RPC failure or `--offline` prints `UNVERIFIED`. The judge command needs no CoinGecko key.

Mainnet anchoring is the phase after this one. It starts only after this command prints `VERIFIED` on the devnet file, and only after the owner sends a little more than `0.000005` SOL to the signer on mainnet.

## Already built

- `solana/keys.py` loads the CLI keypair file and returns the public key.
- `solana/memo.py` builds `proofline:v1:<64 hex>` and a signed memo transaction.
- `solana/anchor.py` sends that transaction only when `firewall_ok` is true.
- `solana/readback.py` parses `getTransaction` at `finalized` with `jsonParsed`.
- `bundle.py` hashes the document with `bundle_hash` and `anchor` removed. Receipts in the file include excerpts. Full CoinGecko bodies are not copied in.
- Offline tests cover match, mismatch, missing memo, wrong signer, and RPC down.

## Architecture decisions

- The saved bundle has no `anchor` object. Task 1 adds one from the tx fixture. Adding `anchor` must not change `bundle_hash`.
- V4 does not replay the firewall against full response bodies. The judge file has excerpts only. V4 checks that each receipt-bound claim value equals its excerpt, the path and unit match the catalog, and each calc claim recomputes from its inputs. A V4 failure is `INVALID`.
- `VERIFIED` is returned only by `verify`, and only when V1, V2, V3, V4, and V5 are ok on this call. `classify_readback` returning `ok` is V5 alone.
- Status map for V5: memo text mismatch or wrong signer is `TAMPERED`. A null transaction or a transaction with no memo is `UNVERIFIED` when the RPC answered, because the memo was not read back. An RPC exception is `UNVERIFIED`. No `anchor` object, with V1 through V4 ok, is `UNANCHORED`.
- `--offline` skips the network and returns `UNVERIFIED`. `--refetch` is accepted and does not call CoinGecko in this phase. It does not change the status. Freshness stays `not_checked`.
- The CLI does not construct `Settings` and does not read `COINGECKO_API_KEY`. Cluster `devnet` uses `https://api.devnet.solana.com`. Cluster `mainnet-beta` uses `https://api.mainnet-beta.solana.com`. `--rpc` overrides the URL.
- Exit codes from `docs/SPEC.md` section 9: `0` for `VERIFIED`, `1` for `TAMPERED`, `INVALID`, or `UNANCHORED`, `2` for `UNVERIFIED` or a usage error.
- The one-digit test copies the bundle, edits the copy, and leaves `tests/fixtures/solana/devnet-bundle.json` unchanged. Nothing is written under `examples/bundles/`.
- Default `pytest` stays offline. The real devnet read is a manual command, or a test marked `live`.

## Task list

### Phase A: Bundle file and local checks

- [x] Task 1: Attach the recorded anchor without changing the hash
- [x] Task 2: V1 schema and V2 bundle hash
- [x] Task 3: V3 receipt chain on the bundle

### Checkpoint: Local checks

- [x] Offline tests for Tasks 1–3 pass
- [x] A one-digit edit fails V2 with `TAMPERED`
- [x] No network call

### Phase B: Excerpt check and chain read-back

- [x] Task 4: V4 excerpt and calculator check
- [x] Task 5: V5 read-back and the `VERIFIED` rule

### Checkpoint: Verify function

- [x] A fake finalized memo plus a clean bundle returns `VERIFIED`
- [x] RPC failure returns `UNVERIFIED` and never `VERIFIED`
- [x] `classify_readback` still does not return `VERIFIED`

### Phase C: Command and the real devnet file

- [x] Task 6: `proofline verify` CLI and exit codes
- [x] Task 7: Devnet fixture replay and the one-digit copy

### Checkpoint: Judge command

- [x] `proofline verify` on the devnet bundle prints `VERIFIED` after a real read-back
- [x] The one-digit copy prints `TAMPERED`
- [x] The saved bundle file is unchanged
- [x] The command does not read the CoinGecko key

### Phase D: Docs

- [x] Task 8: Record what is done and leave mainnet unchecked

## Out of this phase

- Mainnet memo, and any file under `examples/bundles/`
- Report page, `/proof`, attribution page, tamper-demo button
- Live model run and the plain-agent baseline
- `--refetch` against CoinGecko
- CoinGecko MCP client
- A second devnet transaction

## Risks

| Risk | Impact | Mitigation |
|---|---|---|
| V4 cannot see full bodies | A judge could not rerun the old firewall | Check excerpts and calculators. Do not embed response bodies in the bundle |
| `typer` is not installed | The console command cannot start | `typer` 0.29.3 is installed. The full extra set stays uninstalled |
| Saved bundle has no anchor | Verify would return `UNANCHORED` | The devnet bundle now has the anchor copied from the tx fixture |
| Printing the bundle | Claim values would land in the chat or the docs | Tests assert status words and rule ids. They do not print excerpts |
| Mainnet started early | Real SOL would be spent | This plan does not send a mainnet transaction |

## Open questions

- None for this phase. Devnet verify has printed `VERIFIED`. Mainnet funding stays at a little more than `0.000005` SOL, sent by the owner to `GdCnP3gKKrymijKTnww99RNJQvUb7UHdPYDPnporcgrY`.
