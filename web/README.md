# Proofline web

Judge UI for Proofline. Next.js App Router on Vercel. FastAPI on Render is the JSON API.

This app never holds a CoinGecko key, an LLM key, or a Solana keypair. The only env var is `NEXT_PUBLIC_API_URL`.

## Local

Terminal 1, repo root:

```powershell
.\.venv\Scripts\Activate.ps1
proofline serve
```

Terminal 2:

```powershell
cd web
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. FastAPI must already allow `http://localhost:3000` in `PROOFLINE_CORS_ORIGINS` (that is the default).

## Vercel

1. Import `drizzy765/proofline`.
2. Set Root Directory to `web`.
3. Set `NEXT_PUBLIC_API_URL` to `https://proofline-55q3.onrender.com`. The build fails without this env var (`VERCEL` is set).
4. On Render, `*.vercel.app` is allowed by CORS regex. Set `PROOFLINE_CORS_ORIGINS` to the exact Vercel origin when it is known.

This app does not use `next/image`. Next's optional `sharp` is overridden to MIT `ms` so LGPL libvips never enters the lockfile.

HTML templates on Render stay until cutover. Judges should use this Next.js URL once it is live.
