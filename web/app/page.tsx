import type { Metadata } from "next";

import Link from "next/link";

import { CopyButton } from "@/components/CopyButton";
import { MemoForm } from "@/components/MemoForm";
import { MemoInteractive } from "@/components/MemoInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { TamperProvider } from "@/components/TamperState";
import { apiGet } from "@/lib/api";
import {
  demoBundleHashes,
  shortHash,
  type DemoBundleHashes,
} from "@/lib/demo-hash";
import type { MemoPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "Proofline — Every number, on the record." },
};

const MCP_COMMAND = `proofline mcp --transport stdio
# tools: generate_verified_memo, verify_bundle, get_receipt`;

function lineText(memo: MemoPayload, lineId: string): string {
  return (
    memo.report.lines.find((line) => line.line_id === lineId)?.button_text ??
    "not available from CoinGecko"
  );
}

export default async function HomePage() {
  let meta: Meta | null = null;
  let preview: MemoPayload | null = null;
  let demo: DemoBundleHashes | null = null;
  let apiError: string | null = null;

  try {
    const { body } = await apiGet<Meta>("/api/meta");
    meta = body;
    const recorded = await apiGet<MemoPayload>(`/api/reports/${body.recorded_id}`);
    if (recorded.status === 200 && recorded.body.kind === "memo") {
      preview = recorded.body;
      try {
        const bundle = await apiGet<Record<string, unknown>>(
          `/r/${body.recorded_id}/bundle.json`,
        );
        if (bundle.status === 200) {
          demo = demoBundleHashes(bundle.body);
        }
      } catch {
        demo = null;
      }
    }
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  const signature = preview?.signature ?? null;
  const solscanHref = signature ? `https://solscan.io/tx/${signature}` : null;
  const memoShort = signature ? `${signature.slice(0, 8)}…` : null;
  const publishedHash = demo?.publishedHash ?? preview?.bundle_hash ?? null;
  const tamperedHash = demo?.tamperedHash ?? null;
  const priceText = preview ? lineText(preview, "price_usd") : "—";
  const tamperedPriceText = demo?.tamperedDisplay ?? "—";
  const marketCapText = preview ? lineText(preview, "market_cap_usd") : "—";
  const liquidityText = preview ? lineText(preview, "pool_liquidity_usd") : "—";

  return (
    <>
      <SiteHeader current="/" />
      <TamperProvider>
        <main id="main">
          <div className="page">
          <section className="hero">
            <h1 className="enter">Every number, on the record.</h1>
            <p className="lede">
              Paste a Solana mint. Get six figures — price, market cap, FDV, liquidity,
              holder concentration, security flag. Each one is bound to a CoinGecko field
              and the bundle&apos;s hash on Solana, so anyone can prove the number
              wasn&apos;t invented. If a figure can&apos;t be bound, Proofline refuses to
              print it.
            </p>
          </section>

          {apiError ? (
            <p className="err-line" role="alert">
              <span className="glyph" aria-hidden="true">
                ✕
              </span>
              <span>{apiError}</span>
            </p>
          ) : null}

          <div className="work">
            <MemoForm
              recordedMint={meta?.recorded_mint ?? ""}
              recordedGroups={meta?.recorded_groups ?? []}
              recordedCount={meta?.recorded_count ?? 0}
              liveFree={meta?.live_free ?? []}
            />
            {preview ? (
              <MemoInteractive memo={preview} />
            ) : (
              <article className="receipt memo">
                <span className="perf-top" />
                <span className="perf-bottom" />
                <span className="stub-line" />
                <span className="punch t" />
                <span className="punch b" />
                <p className="meta-line">
                  The recorded memo loads from the API once the backend is reachable.
                </p>
              </article>
            )}
          </div>

          <section className="section" aria-labelledby="edit-h">
            <div className="section-rule" />
            <h2 id="edit-h">What happens when someone edits a number</h2>
            <div className="pair" style={{ marginTop: "28px" }}>
              <div>
                <article className="receipt mini">
                  <span className="perf-top" />
                  <span className="perf-bottom" />
                  <span className="stub-line" />
                  <span className="punch t" />
                  <span className="punch b" />
                  <div className="cardhead">
                    <span className="k">Published bundle</span>
                    <span className="verdict verdict--ok">
                      <span className="glyph" aria-hidden="true">
                        ✓
                      </span>{" "}
                      bundle hash matches
                    </span>
                  </div>
                  <ul className="rows">
                    <li className="row" style={{ cursor: "default" }}>
                      <span className="n">1</span>
                      <span className="k">Price</span>
                      <span className="v">{priceText}</span>
                    </li>
                    <li className="row" style={{ cursor: "default" }}>
                      <span className="n">2</span>
                      <span className="k">Market cap</span>
                      <span className="v">{marketCapText}</span>
                    </li>
                    <li className="row" style={{ cursor: "default" }}>
                      <span className="n">4</span>
                      <span className="k">Best-pool liquidity</span>
                      <span className="v">{liquidityText}</span>
                    </li>
                  </ul>
                  {publishedHash ? (
                    <p className="hash-line" style={{ marginTop: "14px" }}>
                      <span className="k">bundle</span>{" "}
                      <span className="v">{shortHash(publishedHash)}</span>{" "}
                      <span className="k">=</span>{" "}
                      {solscanHref && signature && memoShort ? (
                        <a
                          className="v mono-token"
                          href={solscanHref}
                          target="_blank"
                          rel="noreferrer"
                          title={signature}
                        >
                          memo {memoShort}
                        </a>
                      ) : (
                        <span className="v">memo unavailable</span>
                      )}
                    </p>
                  ) : null}
                </article>
                <p className="caption">
                  The published memo carries a bundle hash and a Solana Memo transaction.
                  proofline verify reads that memo back from chain before it prints
                  anything.
                </p>
                <div className="btn-row">
                  <Link className="btn btn-secondary" href="/proof">
                    See the anchored memos
                  </Link>
                </div>
              </div>

              <div>
                <article className="receipt mini" style={{ position: "relative" }}>
                  <span className="perf-top" />
                  <span className="perf-bottom" />
                  <span className="stub-line" />
                  <span className="punch t" />
                  <span className="punch b" />
                  <span className="stamp-wrap">
                    <span
                      className="stamp stamp--tampered"
                      role="img"
                      aria-label="State: tampered — the file no longer matches the on-chain hash"
                    >
                      TAMPERED
                    </span>
                  </span>
                  <div className="cardhead">
                    <span className="k">Same file, one digit changed</span>
                  </div>
                  <ul className="rows">
                    <li className="row edited" style={{ cursor: "default" }}>
                      <span className="n">1</span>
                      <span className="k">Price</span>
                      <span className="v">{tamperedPriceText}</span>
                    </li>
                    <li className="row" style={{ cursor: "default" }}>
                      <span className="n">2</span>
                      <span className="k">Market cap</span>
                      <span className="v">{marketCapText}</span>
                    </li>
                    <li className="row" style={{ cursor: "default" }}>
                      <span className="n">4</span>
                      <span className="k">Best-pool liquidity</span>
                      <span className="v">{liquidityText}</span>
                    </li>
                  </ul>
                  {tamperedHash ? (
                    <p className="hash-line" style={{ marginTop: "14px" }}>
                      <span className="k">bundle</span>{" "}
                      <span className="v">{shortHash(tamperedHash)}</span>{" "}
                      <span className="k">≠</span>{" "}
                      {solscanHref && signature && memoShort ? (
                        <a
                          className="v mono-token"
                          href={solscanHref}
                          target="_blank"
                          rel="noreferrer"
                          title={signature}
                        >
                          memo {memoShort}
                        </a>
                      ) : (
                        <span className="v">memo unavailable</span>
                      )}
                    </p>
                  ) : (
                    <p className="hash-line" style={{ marginTop: "14px" }}>
                      <span className="k">bundle</span>{" "}
                      <span className="v">hash not available</span>
                    </p>
                  )}
                </article>
                <p className="caption">
                  Try it: change one digit and the on-chain hash no longer matches. The
                  verifier reports memo mismatch instead of a number.
                </p>
                <div className="btn-row">
                  <Link className="btn btn-secondary" href="/r/bonk-2026-12-05">
                    Try it on Bonk
                  </Link>
                </div>
              </div>
            </div>
          </section>

          <section className="section" aria-labelledby="agent-h">
            <div className="section-rule" />
            <h2 id="agent-h">Or let your agent ask</h2>
            <div className="agent" style={{ marginTop: "26px" }}>
              <div>
                <p>
                  Proofline ships an MCP server so other agents get the same receipt-bound
                  numbers, never a bare figure.
                </p>
                <p className="note">
                  Anything CoinGecko can&apos;t supply comes back as{" "}
                  <span>&ldquo;not available from CoinGecko&rdquo;,</span> never an
                  estimate.
                </p>
              </div>
              <div className="cmd-block">
                <div className="head">
                  <span className="k">MCP · stdio</span>
                  <CopyButton value={MCP_COMMAND} />
                </div>
                <pre>
                  {`proofline mcp --transport stdio\n`}
                  <span className="cmt">
                    # tools: generate_verified_memo, verify_bundle, get_receipt
                  </span>
                </pre>
              </div>
            </div>
          </section>
          </div>
        </main>
        <SiteFooter />
      </TamperProvider>
    </>
  );
}
