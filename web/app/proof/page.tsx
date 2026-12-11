import type { Metadata } from "next";

import { ProofInteractive } from "@/components/ProofInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import type { Meta, ProofRow } from "@/lib/types";

import { CopyField } from "@/components/CopyField";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Anchored memos",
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
      <main id="main" className="shell">
        <header className="lede">
          <h1>Anchored memos</h1>
          <p>
            Each row is a saved bundle whose hash was written as a Solana Memo.
            Check chain now reads that memo back. It does not send a transaction.
          </p>
        </header>
        <CopyField label="Share" value="/proof" />
        {apiError ? (
          <p className="alert" role="alert">
            {apiError}
          </p>
        ) : (
          <ProofInteractive rows={rows} />
        )}
      </main>
      <SiteFooter
        text={meta?.attribution_text ?? "Powered by Coingecko API"}
        href={meta?.attribution_url ?? "https://www.coingecko.com/en/api/"}
      />
    </>
  );
}
