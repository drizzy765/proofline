"""Record CoinGecko responses for one Solana mint.

Run from any directory:

    .\\.venv\\Scripts\\python.exe scripts\\record_mint.py --mint <MINT>

Stdout is the endpoint key and the HTTP status. The API key is not printed.
"""

from __future__ import annotations

from proofline.coingecko.record import main

if __name__ == "__main__":
    raise SystemExit(main())
