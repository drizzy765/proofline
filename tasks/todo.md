# Phase 4 tasks: the report page

Phase 3 is complete. Do these tasks in order. Do not send a transaction. Do not edit `examples/bundles/hand-built.json`. Do not build `/proof` or the tamper control. Do not print claim values from the Bonk bundle into docs or logs.

The page reads `examples/bundles/hand-built.json`. Its id is `hand-built`. If that file is missing, stop.

## Task 1: Build the report view from the bundle file

**Description:** Add a pure function that loads one bundle file and returns the six lines in `LINE_IDS` order, plus the receipt detail for each bound line. Display text comes from `format_value`. The function does not open a socket and does not read `.env`.

**Acceptance criteria:**
- [x] `hand-built` returns six lines in order: `price_usd`, `market_cap_usd`, `fdv_usd`, `pool_liquidity_usd`, `top_holder_concentration`, `security_flag`.
- [x] Each receipt-bound line carries `endpoint_key`, field path, catalog unit, subject, and `as_of`. The panel value is the unrounded claim string. The button text is `format_value`.
- [x] `top_holder_concentration` names calculator `top_n_share` version `v1` and lists each input receipt. `security_flag` opens the honeypot receipt. An unknown id raises a typed not-found error. A synthetic unavailable line uses exactly `not available from CoinGecko`.

**Verification:**
- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_report_page.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/api tests/test_report_page.py`
- [x] Manual check: the test loads the bundle from disk and does not modify it. `git diff -- examples/bundles/hand-built.json` is empty.

**Dependencies:** None

**Files likely touched:**
- `src/proofline/api/report_page.py`
- `tests/test_report_page.py`

**Estimated scope:** Medium: 2 files

## Task 2: Render `/r/{id}` with the sentence, the six lines, and attribution

**Description:** Replace the FastAPI stub with a factory that serves `GET /r/{id}` from the view model. Jinja2 autoescape is on. The Bonk page shows the six lines, the VERIFIED sentence verbatim, and one attribution link. Unknown ids return 404 and no figures.

**Acceptance criteria:**
- [x] `GET /r/hand-built` returns 200 and contains the six line ids and this exact sentence: `VERIFIED means the cited CoinGecko fields, the receipt chain, and the on-chain hash all match. It does not mean the full response was republished or that the price is still current. Freshness is a separate refetch check.`
- [x] The page contains `Powered by Coingecko API` linked to `https://www.coingecko.com/en/api/`. It does not contain the words partner, collaboration, recommends, or endorsed.
- [x] A fixture memo with one unavailable line renders `not available from CoinGecko` and no other unavailable sentence. `GET /r/missing` returns 404.

**Verification:**
- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_report_html.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/api tests/test_report_html.py`
- [x] Manual check: the test client does not call CoinGecko or Solana. Importing the app does not read `.env`.

**Dependencies:** Task 1

**Files likely touched:**
- `src/proofline/api/app.py`
- `src/proofline/api/routes_reports.py`
- `src/proofline/api/templates/report.html`
- `tests/test_report_html.py`

**Estimated scope:** Medium: 4 files

## Task 3: Open a receipt from each bound line

**Description:** Each bound line is a button that loads a receipt fragment. The fragment shows endpoint, field, unit, token, and as-of time. The calc line's fragment shows `top_n_share` `v1` and the input receipts. HTMX is a file in `static/`, not a CDN URL.

**Acceptance criteria:**
- [x] The Bonk page has one button per bound line, and each button's fragment contains that line's `endpoint_key`, field path, unit, subject, and `as_of`.
- [x] The holder-concentration fragment names `top_n_share` and `v1` and includes each input receipt id. It does not name a single endpoint for the sum.
- [x] The stored bundle bytes are unchanged after the test renders every fragment.

**Verification:**
- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_report_html.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/api tests/test_report_html.py`
- [x] Manual check: `git diff -- examples/bundles/hand-built.json` is empty.

**Dependencies:** Task 2

**Files likely touched:**
- `src/proofline/api/routes_reports.py`
- `src/proofline/api/templates/report.html`
- `src/proofline/api/templates/receipt.html`
- `src/proofline/api/static/htmx.min.js`
- `tests/test_report_html.py`

**Estimated scope:** Medium: 5 files

## Checkpoint: After Tasks 1-3

- [x] `.\.venv\Scripts\python.exe -m pytest tests/test_report_page.py tests/test_report_html.py` passes
- [x] `examples/bundles/hand-built.json` is unchanged
- [x] The HTML tests do not open a socket to CoinGecko or Solana
- [x] Review with the owner before adding `proofline serve`

## Task 4: Add `proofline serve` on 127.0.0.1:8000

**Description:** Add the `serve` command. The default host is `127.0.0.1` and the default port is `8000`. Install `fastapi`, `jinja2`, and `uvicorn` into the existing venv. Do not install `mcp`, `solana`, or the `[dev]` extra. Package data includes `api/templates` and `api/static`. The command does not load `.env`.

**Acceptance criteria:**
- [x] `proofline serve --help` prints the host and port defaults and does not print a CoinGecko key.
- [x] Importing `proofline.cli` does not read `.env` and does not construct `Settings`.
- [x] `pyproject.toml` package data includes the templates and static files. The installed versions of `fastapi`, `jinja2`, and `uvicorn` are recorded in the task notes after the install, and their licenses are MIT or BSD.

**Verification:**
- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest tests/test_cli_serve.py tests/test_cli_verify.py`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src/proofline/cli.py tests/test_cli_serve.py`
- [x] Manual check: `pip show fastapi jinja2 uvicorn` lists those three. `pip show mcp` and `pip show solana` still report that they are not installed.

**Dependencies:** Task 3

**Files likely touched:**
- `src/proofline/cli.py`
- `pyproject.toml`
- `tests/test_cli_serve.py`

**Estimated scope:** Small: 3 files

## Task 5: Click through the page, then record the attribution sentence

**Description:** Start `proofline serve` and open `/r/hand-built`. Click each bound line and confirm the receipt panel. Then check the 8 Dec boxes in `docs/BUILD_PLAN.md` and record the attribution sentence in `docs/DECISIONS.md`. Leave the README scaffold banner in place.

**Acceptance criteria:**
- [x] In the browser, each of the six lines opens a panel. The five receipt lines show endpoint, field, unit, token, and as-of. The holder line shows `top_n_share` `v1` and its inputs.
- [x] The VERIFIED sentence and `Powered by Coingecko API` are visible. `/r/missing` shows a 404 and no figures.
- [x] `docs/BUILD_PLAN.md` checks the 8 Dec report boxes only after that click-through. `docs/DECISIONS.md` records the attribution sentence and the guide URL. The README still says `STATUS: SCAFFOLD`.

**Verification:**
- [x] Tests pass: `.\.venv\Scripts\python.exe -m pytest`
- [x] Build succeeds: `.\.venv\Scripts\python.exe -m ruff check src tests`
- [x] Manual check: the browser click-through above. `git diff -- examples/bundles/hand-built.json` is empty. The secret check on the staged diff prints no live key.

**Dependencies:** Task 4

**Files likely touched:**
- `docs/BUILD_PLAN.md`
- `docs/DECISIONS.md`

**Estimated scope:** Small: 2 files

## Checkpoint: Complete

- [x] `http://127.0.0.1:8000/r/hand-built` opens a receipt for each bound line
- [x] Offline `pytest` passes
- [x] No new Solana transaction and no CoinGecko call
- [x] `/proof` and the tamper control are still stubs
- [x] Ready for review

Notes from the 2026-12-07 run: FastAPI 0.165.2 (MIT), Jinja2 3.1.6 (BSD-3-Clause from its LICENSE.txt), uvicorn 0.56.0 (BSD-3-Clause). HTMX 2.0.4 is vendored and its license file starts `Zero-Clause BSD`. Offline pytest: 148 passed. The browser opened `/r/hand-built` and `/r/missing`. `examples/bundles/hand-built.json` was not edited. Nothing was staged.
