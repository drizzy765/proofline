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
          <h1>Six lines. Each figure opens a receipt. The hash is on Solana.</h1>
          <p>
            Paste a mint or a ticker. Replay uses recorded CoinGecko receipts and
            needs no key. A live run needs the organizer passcode. Mainnet
            anchoring stays on the CLI.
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
            {meta ? (
              <p>
                <Link href={`/r/${meta.recorded_id}`}>Open the recorded Bonk memo</Link>
              </p>
            ) : null}
            <MemoForm recordedMint={meta?.recorded_mint ?? ""} />
          </section>
          <section className="sheet" aria-label="Recorded Bonk memo">
            {preview ? (
              <>
                <p className="stamp" data-kind="ok">
                  Recorded
                </p>
                <h2>Bonk memo</h2>
                <MemoInteractive memo={preview} />
              </>
            ) : (
              <p className="muted">
                The recorded memo loads from the API once FastAPI is reachable.
              </p>
            )}
          </section>
        </div>
      </main>
      <SiteFooter text={attributionText} href={attributionUrl} />
    </>
  );
}
