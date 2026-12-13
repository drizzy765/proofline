import type { Metadata } from "next";

import { CopyButton } from "@/components/CopyButton";
import { ProofInteractive } from "@/components/ProofInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import type { Meta, ProofRow } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "Anchored memos" },
};

export default async function ProofPage() {
  let rows: ProofRow[] = [];
  let meta: Meta | null = null;
  let apiError: string | null = null;

  try {
    const [proof, landing] = await Promise.all([
      apiGet<ProofRow[]>("/api/proof"),
      apiGet<Meta>("/api/meta"),
    ]);
    if (!Array.isArray(proof.body)) {
      throw new Error("The API did not return a proof list.");
    }
    rows = proof.body;
    meta = landing.body;
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  return (
    <>
      <SiteHeader current="/proof" />
      <main id="main">
        <div className="page">
          <section className="hero" style={{ paddingBottom: "20px" }}>
            <h1>Anchored memos</h1>
            <p className="lede">
              Each row is a saved bundle whose hash was written as a Solana Memo. Check
              chain now reads that memo back. It does not send a transaction.
            </p>
          </section>
          <div className="memo-tools" style={{ marginBottom: "26px" }}>
            <span className="tool-label">Share</span>
            <span className="mono-token">/proof</span>
            <CopyButton value="/proof" />
          </div>
          {apiError ? (
            <p className="err-line" role="alert">
              <span className="glyph" aria-hidden="true">
                ✕
              </span>
              <span>{apiError}</span>
            </p>
          ) : (
            <ProofInteractive rows={rows} />
          )}
        </div>
      </main>
      <SiteFooter
        text={meta?.attribution_text ?? "Powered by Coingecko API"}
        href={meta?.attribution_url ?? "https://www.coingecko.com/en/api/"}
      />
    </>
  );
}
