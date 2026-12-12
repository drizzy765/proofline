import Link from "next/link";

import { MemoForm } from "@/components/MemoForm";
import { MemoInteractive } from "@/components/MemoInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import type { MemoPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function HomePage() {
  let meta: Meta | null = null;
  let preview: MemoPayload | null = null;
  let apiError: string | null = null;

  try {
    const { body } = await apiGet<Meta>("/api/meta");
    meta = body;
    const recorded = await apiGet<MemoPayload>(`/api/reports/${body.recorded_id}`);
    if (recorded.status === 200 && recorded.body.kind === "memo") {
      preview = recorded.body;
    }
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  const attributionText = meta?.attribution_text ?? "Powered by Coingecko API";
  const attributionUrl = meta?.attribution_url ?? "https://www.coingecko.com/en/api/";

  return (
    <>
      <SiteHeader current="/" />
      <main id="main" className="shell">
        <header className="lede">
          <h1>Every number, on the record.</h1>
          <p>
            Paste a Solana mint. Get six figures — price, market cap, FDV, liquidity,
            holder concentration, security flag. Each one is bound to a CoinGecko field
            and the bundle&apos;s hash on Solana, so anyone can prove the number
            wasn&apos;t invented. If a figure can&apos;t be bound, Proofline refuses to
            print it.
          </p>
        </header>
        {apiError ? (
          <p className="alert" role="alert">
            {apiError}
          </p>
        ) : null}
        <div className="desk">
          <section className="sheet">
            <h2>Write a memo</h2>
            <MemoForm recordedMint={meta?.recorded_mint ?? ""} />
            {meta && meta.recorded.length > 0 ? (
              <p className="recorded-chips">
                <span className="muted">Recorded:</span>{" "}
                {meta.recorded.map((memo) => (
                  <Link key={memo.report_id} className="btn" href={`/r/${memo.report_id}`}>
                    {memo.name}
                  </Link>
                ))}
              </p>
            ) : null}
          </section>
          <section className="sheet" aria-label="Recorded memo">
            {preview ? (
              <>
                <p className="stamp" data-kind="ok">
                  Recorded
                </p>
                <h2>
                  {preview.name && preview.symbol
                    ? `${preview.name} · ${preview.symbol}`
                    : "Recorded memo"}
                </h2>
                <MemoInteractive memo={preview} />
              </>
            ) : (
              <p className="muted">
                The recorded memo loads from the API once FastAPI is reachable.
              </p>
            )}
          </section>
        </div>

        <section className="sheet stack-sheet" aria-labelledby="tamper-heading">
          <h2 id="tamper-heading">What happens when someone edits a number</h2>
          <div className="compare">
            <div>
              <p className="stamp" data-kind="ok">
                ✓ bundle hash matches
              </p>
              <p>
                The published memo carries a bundle hash and a Solana Memo transaction.
                <code className="mono"> proofline verify</code> reads that memo back from
                chain before it prints anything.
              </p>
              <p>
                <Link href="/proof">See the anchored memos</Link>
              </p>
            </div>
            <div>
              <p className="stamp" data-kind="bad">
                TAMPERED
              </p>
              <p>
                Change one digit and the on-chain hash no longer matches the file. The
                verifier reports <strong>memo mismatch</strong> instead of a number.
              </p>
              <p>
                <Link href="/r/hand-built">Try it on Bonk</Link>
              </p>
            </div>
          </div>
        </section>

        <section className="sheet stack-sheet" aria-labelledby="agents-heading">
          <h2 id="agents-heading">Or let your agent ask</h2>
          <p>
            Proofline ships an MCP server so other agents get the same receipt-bound
            numbers, never a bare figure.
          </p>
          <pre className="mono">
            {`proofline mcp --transport stdio
# tools: generate_verified_memo, verify_bundle, get_receipt`}
          </pre>
          <p className="muted">
            Anything CoinGecko can&apos;t supply comes back as &ldquo;not available from
            CoinGecko&rdquo;, never an estimate.
          </p>
        </section>

        <p className="muted">{meta?.sentence ?? ""}</p>
      </main>
      <SiteFooter text={attributionText} href={attributionUrl} />
    </>
  );
}
