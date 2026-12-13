import type { Metadata } from "next";

import Link from "next/link";

import { ComparePicker } from "@/components/ComparePicker";
import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import { SAVED_MEMOS } from "@/lib/saved";
import type { ComparePayload, ErrorPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "Compare memos" },
};

type PageProps = {
  searchParams: Promise<{ a?: string; b?: string }>;
};

function labelFor(id: string): string {
  return SAVED_MEMOS.find((item) => item.id === id)?.label ?? id;
}

type DiffRow = { label: string; a: string; b: string; same: boolean };

export default async function ComparePage({ searchParams }: PageProps) {
  const params = await searchParams;
  const hasPair = Boolean(params.a && params.b);
  const a = params.a ?? SAVED_MEMOS[0].id;
  const b = params.b ?? SAVED_MEMOS[1].id;

  let payload: ComparePayload | ErrorPayload | null = null;
  let meta: Meta | null = null;
  let apiError: string | null = null;

  try {
    const landing = await apiGet<Meta>("/api/meta");
    meta = landing.body;
    if (hasPair) {
      const compare = await apiGet<ComparePayload | ErrorPayload>(
        `/api/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`,
      );
      payload = compare.body;
    }
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  const comparison = payload && payload.kind === "compare" ? payload : null;
  let rows: DiffRow[] = [];
  if (comparison) {
    const left = comparison.a.report.lines;
    const right = comparison.b.report.lines;
    rows = left.map((line, index) => {
      const other = right[index];
      return {
        label: line.label,
        a: line.button_text,
        b: other ? other.button_text : "",
        same: other ? line.button_text === other.button_text : false,
      };
    });
  }
  const identical = rows.filter((row) => row.same).length;

  return (
    <>
      <SiteHeader current="/compare" />
      <main id="main">
        <div className="page">
          <section className="hero" style={{ paddingBottom: "20px" }}>
            <h1>Compare two saved memos</h1>
            <p className="lede">
              Both sides are files on disk. This page does not call CoinGecko and it does
              not send a Solana transaction.
            </p>
          </section>
          {hasPair ? (
            <div className="receipt" style={{ padding: "24px 26px", marginBottom: "26px" }}>
              <ComparePicker key={`${a}:${b}`} a={a} b={b} />
            </div>
          ) : null}
          {apiError ? (
            <p className="err-line" role="alert">
              <span className="glyph" aria-hidden="true">
                ✕
              </span>
              <span>{apiError}</span>
            </p>
          ) : null}
          {payload && "error" in payload ? (
            <p className="err-line" role="alert">
              <span className="glyph" aria-hidden="true">
                ✕
              </span>
              <span>{payload.error}</span>
            </p>
          ) : null}
          {!hasPair ? (
            <section className="receipt" style={{ padding: "24px 26px" }}>
              <p className="hint" style={{ marginTop: 0 }}>
                Pick two recorded memos
              </p>
              <p className="hint">
                Try{" "}
                <Link href="/compare?a=hand-built&b=01a2660d-6e70-7a22-9bb1-9c5ede23c4ac">
                  Bonk vs SLERF
                </Link>
                .
              </p>
            </section>
          ) : null}
          {comparison ? (
            <section className="receipt" style={{ padding: "24px 26px" }}>
              <p className="hint" style={{ marginTop: 0 }}>
                {identical} of {rows.length} rows identical.
              </p>
              <table className="diff-table">
                <thead>
                  <tr>
                    <th />
                    <th>{labelFor(comparison.a.report.report_id)}</th>
                    <th>{labelFor(comparison.b.report.report_id)}</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((row) => (
                    <tr key={row.label} className={row.same ? undefined : "diff-row"}>
                      <td className="label">{row.label}</td>
                      <td className="figure">{row.a}</td>
                      <td className="figure">{row.b}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="hint">
                <Link href={`/r/${comparison.a.report.report_id}`}>
                  Open {labelFor(comparison.a.report.report_id)}
                </Link>{" "}
                ·{" "}
                <Link href={`/r/${comparison.b.report.report_id}`}>
                  Open {labelFor(comparison.b.report.report_id)}
                </Link>
              </p>
            </section>
          ) : null}
        </div>
      </main>
      <SiteFooter
        text={meta?.attribution_text ?? "Powered by Coingecko API"}
        href={meta?.attribution_url ?? "https://www.coingecko.com/en/api/"}
      />
    </>
  );
}
