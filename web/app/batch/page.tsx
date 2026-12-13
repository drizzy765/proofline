import type { Metadata } from "next";

import Link from "next/link";

import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import type { BatchPayload, ErrorPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "Batch memos" },
};

const UNAVAILABLE = "not available from CoinGecko";

type PageProps = {
  searchParams: Promise<{ q?: string }>;
};

function figureClass(value: string): string {
  if (value === UNAVAILABLE) {
    return "figure unbound";
  }
  if (value.includes("reserve exceeds")) {
    return "figure flag";
  }
  return "figure";
}

export default async function BatchPage({ searchParams }: PageProps) {
  const params = await searchParams;
  const q = params.q ?? "";
  let payload: BatchPayload | null = null;
  let meta: Meta | null = null;
  let apiError: string | null = null;

  try {
    const query = q === "" ? "/api/batch" : `/api/batch?q=${encodeURIComponent(q)}`;
    const [batch, landing] = await Promise.all([
      apiGet<BatchPayload | ErrorPayload>(query),
      apiGet<Meta>("/api/meta"),
    ]);
    if (batch.status === 200 && "kind" in batch.body && batch.body.kind === "batch") {
      payload = batch.body;
    }
    meta = landing.body;
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  const rows = payload?.rows ?? [];

  return (
    <>
      <SiteHeader current="/batch" />
      <main id="main">
        <div className="page">
          <section className="hero" style={{ paddingBottom: "20px" }}>
            <h1>Ten recorded memos</h1>
            <p className="lede">
              Paste up to ten mints or tickers. Each cell is bound to a saved CoinGecko
              receipt or reads not available from CoinGecko. This page does not call
              CoinGecko and it does not send a Solana transaction.
            </p>
          </section>
          <form
            className="receipt"
            method="get"
            action="/batch"
            style={{ padding: "24px 26px", marginBottom: "26px" }}
          >
            <div className="field">
              <label htmlFor="q">Mints or tickers</label>
              <textarea
                className="input"
                id="q"
                name="q"
                rows={4}
                defaultValue={q}
                placeholder="DezXAZ8z7… or bonk, one per line"
              />
            </div>
            <button className="btn btn-primary" type="submit">
              Show table
            </button>
          </form>
          {apiError ? (
            <p className="err-line" role="alert">
              <span className="glyph" aria-hidden="true">
                ✕
              </span>
              <span>{apiError}</span>
            </p>
          ) : null}
          <section className="receipt" style={{ padding: "24px 26px" }}>
            <div className="batch-wrap">
              <table className="diff-table batch-table">
                <thead>
                  <tr>
                    <th>Token</th>
                    <th>Price</th>
                    <th>Market cap</th>
                    <th>liq/mcap</th>
                    <th>Top-10 share</th>
                    <th>Verdict</th>
                    <th>Age</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={`${row.kind}:${row.query}`}>
                      <td className="label">
                        {row.share_path ? (
                          <Link href={row.share_path}>{row.token}</Link>
                        ) : (
                          row.token
                        )}
                        {row.message ? (
                          <p className="hint" style={{ margin: "6px 0 0" }}>
                            {row.message}
                          </p>
                        ) : null}
                      </td>
                      <td className={figureClass(row.price)}>{row.price}</td>
                      <td className={figureClass(row.mcap)}>{row.mcap}</td>
                      <td className={figureClass(row.liq_mcap)}>{row.liq_mcap}</td>
                      <td className={figureClass(row.top10)}>{row.top10}</td>
                      <td className="figure">{row.verdict}</td>
                      <td className="figure">{row.age}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="hint">{rows.length} of 10. Each token opens its memo.</p>
          </section>
        </div>
      </main>
      <SiteFooter
        text={meta?.attribution_text ?? "Powered by Coingecko API"}
        href={meta?.attribution_url ?? "https://www.coingecko.com/en/api/"}
      />
    </>
  );
}
