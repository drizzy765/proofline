import type { Metadata } from "next";

import { BlockedView } from "@/components/BlockedView";
import { MemoInteractive } from "@/components/MemoInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import type { ReportGet } from "@/lib/types";

export const dynamic = "force-dynamic";

type PageProps = {
  params: Promise<{ id: string }>;
};

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { id } = await params;
  return { title: `Memo ${id}` };
}

export default async function ReportPage({ params }: PageProps) {
  const { id } = await params;
  let payload: ReportGet | null = null;
  let apiError: string | null = null;

  try {
    const { body } = await apiGet<ReportGet>(`/api/reports/${id}`);
    payload = body;
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  const attributionText =
    payload && "attribution_text" in payload
      ? payload.attribution_text
      : "Powered by Coingecko API";
  const attributionUrl =
    payload && "attribution_url" in payload
      ? payload.attribution_url
      : "https://www.coingecko.com/en/api/";

  return (
    <>
      <SiteHeader current="/" />
      <main id="main" className="shell">
        {apiError ? (
          <p className="alert" role="alert">
            {apiError}
          </p>
        ) : null}
        {payload?.kind === "memo" ? (
          <article className="sheet">
            <h1>
              {payload.name && payload.symbol
                ? `${payload.name} · ${payload.symbol}`
                : "Token memo"}
            </h1>
            <MemoInteractive key={payload.report.report_id} memo={payload} />
          </article>
        ) : null}
        {payload?.kind === "blocked" ? <BlockedView payload={payload} /> : null}
        {payload?.kind === "missing" ? (
          <article className="sheet">
            <h1>No report</h1>
            <p>{payload.error}</p>
          </article>
        ) : null}
        {payload?.kind === "error" ? (
          <article className="sheet">
            <h1>Report cannot be shown</h1>
            <p className="alert" role="alert">
              {payload.error}
            </p>
          </article>
        ) : null}
      </main>
      <SiteFooter text={attributionText} href={attributionUrl} />
    </>
  );
}
