import type { Metadata } from "next";

import { BlockedView } from "@/components/BlockedView";
import { MemoInteractive } from "@/components/MemoInteractive";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import { displayTitle } from "@/lib/format";
import type { ReportGet } from "@/lib/types";

export const dynamic = "force-dynamic";

type PageProps = {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ via?: string }>;
};

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { id } = await params;
  try {
    const { body } = await apiGet<ReportGet>(`/api/reports/${id}`);
    if (body.kind === "memo") {
      return { title: { absolute: displayTitle(body.name, body.symbol) } };
    }
  } catch {
    // The page shows the API error; the title stays generic.
  }
  return { title: { absolute: "Token memo" } };
}

export default async function ReportPage({ params, searchParams }: PageProps) {
  const { id } = await params;
  const query = await searchParams;
  const via = query.via ? `?via=${encodeURIComponent(query.via)}` : "";
  let payload: ReportGet | null = null;
  let apiError: string | null = null;

  try {
    const { body } = await apiGet<ReportGet>(`/api/reports/${id}${via}`);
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
      <main id="main">
        <div className="page">
          {apiError ? (
            <p className="err-line" role="alert">
              <span className="glyph" aria-hidden="true">
                ✕
              </span>
              <span>{apiError}</span>
            </p>
          ) : null}
          {payload?.kind === "memo" ? (
            <MemoInteractive key={payload.report.report_id} memo={payload} />
          ) : null}
          {payload?.kind === "blocked" ? <BlockedView payload={payload} /> : null}
          {payload?.kind === "missing" ? (
            <article className="receipt memo">
              <span className="perf-top" />
              <span className="perf-bottom" />
              <span className="stub-line" />
              <span className="punch t" />
              <span className="punch b" />
              <div className="memo-head">
                <div>
                  <span className="stamp stamp--stale" role="img" aria-label="State: not found">
                    Missing
                  </span>
                  <h2 className="memo-title" style={{ marginTop: "14px" }}>
                    No report
                  </h2>
                </div>
              </div>
              <p className="meta-line">{payload.error}</p>
            </article>
          ) : null}
          {payload?.kind === "error" ? (
            <article className="receipt memo">
              <span className="perf-top" />
              <span className="perf-bottom" />
              <span className="stub-line" />
              <span className="punch t" />
              <span className="punch b" />
              <div className="memo-head">
                <div>
                  <span className="stamp stamp--tampered" role="img" aria-label="State: error">
                    Invalid
                  </span>
                  <h2 className="memo-title" style={{ marginTop: "14px" }}>
                    Report cannot be shown
                  </h2>
                </div>
              </div>
              <p className="meta-line">{payload.error}</p>
            </article>
          ) : null}
        </div>
      </main>
      <SiteFooter text={attributionText} href={attributionUrl} />
    </>
  );
}
