import type { Metadata } from "next";

import { ComparePicker } from "@/components/ComparePicker";
import { MemoInteractive } from "@/components/MemoInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import { SAVED_MEMOS } from "@/lib/saved";
import type { ComparePayload, ErrorPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Compare memos",
};

type PageProps = {
  searchParams: Promise<{ a?: string; b?: string }>;
};

function labelFor(id: string): string {
  return SAVED_MEMOS.find((item) => item.id === id)?.label ?? id;
}

export default async function ComparePage({ searchParams }: PageProps) {
  const params = await searchParams;
  const a = params.a ?? SAVED_MEMOS[0].id;
  const b = params.b ?? SAVED_MEMOS[1].id;

  let payload: ComparePayload | ErrorPayload | null = null;
  let meta: Meta | null = null;
  let apiError: string | null = null;

  try {
    const [compare, landing] = await Promise.all([
      apiGet<ComparePayload | ErrorPayload>(
        `/api/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`,
      ),
      apiGet<Meta>("/api/meta"),
    ]);
    payload = compare.body;
    meta = landing.body;
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  return (
    <>
      <SiteHeader current="/compare" />
      <main id="main" className="shell">
        <header className="lede">
          <h1>Compare two saved memos</h1>
          <p>
            Both sides are files on disk. This page does not call CoinGecko and
            it does not send a Solana transaction.
          </p>
        </header>
        <div className="sheet stack-sheet">
          <ComparePicker key={`${a}:${b}`} a={a} b={b} />
        </div>
        {apiError ? (
          <p className="alert" role="alert">
            {apiError}
          </p>
        ) : null}
        {payload && "error" in payload ? (
          <p className="alert" role="alert">
            {payload.error}
          </p>
        ) : null}
        {payload && payload.kind === "compare" ? (
          <div className="compare">
            <article className="sheet">
              <h2>{labelFor(payload.a.report.report_id)}</h2>
              <MemoInteractive key={payload.a.report.report_id} memo={payload.a} />
            </article>
            <article className="sheet">
              <h2>{labelFor(payload.b.report.report_id)}</h2>
              <MemoInteractive key={payload.b.report.report_id} memo={payload.b} />
            </article>
          </div>
        ) : null}
      </main>
      <SiteFooter
        text={meta?.attribution_text ?? "Powered by Coingecko API"}
        href={meta?.attribution_url ?? "https://www.coingecko.com/en/api/"}
      />
    </>
  );
}
