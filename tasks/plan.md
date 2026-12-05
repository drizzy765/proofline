# Implementation Plan: Phase 1, record one mint

## Overview

Phase 1 is the 5 Dec slice from `docs/BUILD_PLAN.md`. It produces three offline pieces (settings, canonical hashing, an append-only ledger) and one live recording: sanitized CoinGecko responses for a single Solana mint, including a yes-or-no on holders and the security flag. The field catalog stays empty. The CoinGecko client, firewall, anchor, and UI are later phases.

The scaffold and the first commit (`f856013`) are already done. The Analyst key is in `.env` as `COINGECKO_API_KEY` with `COINGECKO_PLAN=analyst`. This plan does not read or copy that file.

## Architecture Decisions

- Settings come from the environment through pydantic-settings. `analyst` selects base URL `https://pro-api.coingecko.com/api/v3` and header `x-cg-pro-api-key`, both taken from the hackathon key email. An unknown plan raises. The key never appears in `str`, `repr`, a log line, or an exception.
- Hashing has one implementation, `canonical.py`. The ledger calls it. Receipt bodies are not hashed in this phase.
- The ledger is SQLite, one chain per `run_id`, triggers aborting UPDATE and DELETE. Tests use a temp file and never the network.
- The live recording is a one-shot script, `scripts/record_mint.py`. It is not `coingecko/client.py`. Phase 2 replaces it with the client that appends receipts.
- Endpoint paths are written into `coingecko/endpoints.py` only after the CoinGecko docs page for that path has been opened. Recorded JSON is the only source for field paths. `data/field_catalog.yaml` stays `entries: []` until Phase 2.
- A missing holders or security response is a successful probe outcome. The script saves the status and the error body with the key removed. `DECISIONS.md` then says those memo lines are `not available from CoinGecko`.

## Dependency graph

```
Task 1 config ──────────────┐
Task 2 canonical ──► Task 3 hash chain ──► Task 4 SQLite store
Task 5 confirm paths ──► Task 6 record mint (needs the owner mint + Task 1)
                              │
                              └──► Task 7 DECISIONS note
```

Tasks 1, 2, and 5 can run in parallel. Task 6 cannot start until the owner names a mint.

## Not in this phase

CoinGecko client receipts, MCP transport, field-catalog rows, claims, calculators, firewall, Solana anchor, report page, agent, benchmark.

## Task List

### Offline foundation

- [ ] Task 1: Settings that cannot leak the key
- [ ] Task 2: Canonical JSON and sha256
- [ ] Task 3: Pure receipt hash chain
- [ ] Task 4: SQLite append-only store

### Checkpoint: Offline foundation

- [ ] `pytest` green with no network
- [ ] `ruff check src tests` clean
- [ ] A fake key in tests never appears in repr, logs, or assertion messages

### Recording

- [ ] Task 5: Confirm CoinGecko paths before any call
- [ ] Task 6: Record one mint
- [ ] Task 7: Write the holders and security result

### Checkpoint: One mint recorded

- [ ] Fixtures exist under `tests/fixtures/recorded/` and are labelled `recorded`
- [ ] A search of those files finds no `x-cg-` header and no API key
- [ ] `DECISIONS.md` says whether holders and a security field came back
- [ ] `data/field_catalog.yaml` is still `entries: []`
- [ ] Default `pytest` did not call the network

## Risks and Mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| No mint chosen | High | Tasks 1–5 proceed. Task 6 stops until the owner sends one mint address. |
| Docs path differs from `docs/SPEC.md` section 8 | High | Task 5 writes the path the docs page shows. The spec table is not copied into code. |
| Holders or security return 4xx | Low | Save the status. Task 7 marks the line unavailable. Do not invent a field. |
| `.env` is printed by a traceback | High | Task 1 redaction test uses a fake key. The record script prints status codes and endpoint keys only. |
| Python on this machine is 3.13, docs say 3.11 | Low | `requires-python` is `>=3.11`. Run this phase on 3.13. Do not install 3.11 unless a test fails for a version reason. |
| `pip install -e ".[dev]"` pulls Solana and MCP | Med | Needed once so later phases import. If the install fails, install `pydantic`, `pydantic-settings`, `httpx`, `pytest`, and `ruff` for this phase and record the failure. |

## Open Questions

- Which Solana mint is recorded? One address, sent by the owner, before Task 6.
- D-09 (publishing full CoinGecko bodies) is still open. It does not block this phase. Fixtures stay local. Public bundles are a later phase.

## Verification commands

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check src tests
```

The default pytest run excludes `@pytest.mark.live`. The owner runs the record script once:

```powershell
.\.venv\Scripts\python.exe scripts\record_mint.py --mint <MINT>
```
