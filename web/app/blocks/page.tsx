import type { Metadata } from "next";
import type { ReactNode } from "react";

import Link from "next/link";

import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import type { BlocksPayload, ErrorPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Why Proofline blocks",
};

function highlight(text: string): ReactNode[] {
  const pattern =
    /\$?\d[\d,]*(?:\.\d+)?(?:\s?(?:billion|million|thousand|trillion|bn|K|M|B|T|%|x|×))?/g;
  const parts: ReactNode[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  let key = 0;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > last) {
      parts.push(text.slice(last, match.index));
    }
    parts.push(
      <mark key={key++} className="unbound" title="no receipt field, no unit, no as-of time">
        {match[0]}
      </mark>,
    );
    last = match.index + match[0].length;
  }
  if (last < text.length) {
    parts.push(text.slice(last));
  }
  return parts;
}

export default async function BlocksPage() {
  let artifacts: BlocksPayload | null = null;
  let meta: Meta | null = null;
  let apiError: string | null = null;

  try {
    const [blocks, landing] = await Promise.all([
      apiGet<BlocksPayload | ErrorPayload>("/api/blocks"),
      apiGet<Meta>("/api/meta"),
    ]);
    if (blocks.status === 200 && "baseline" in blocks.body) {
      artifacts = blocks.body as BlocksPayload;
    }
    meta = landing.body;
  } catch (err) {
    apiError = err instanceof Error ? err.message : "The API is not reachable.";
  }

  return (
    <>
      <SiteHeader current="/blocks" />
      <main id="main" className="shell">
        <header className="lede">
          <h1>Why Proofline refuses to print</h1>
          <p>
            The same five CoinGecko receipts, two agents. One is allowed to write
            prose; one must bind every figure to a receipt field or a whitelisted
            calculator.
          </p>
        </header>
        {apiError ? (
          <p className="alert" role="alert">
            {apiError}
          </p>
        ) : null}
        {artifacts ? (
          <>
            <div className="desk">
              <section className="sheet">
                <h2>Plain LLM</h2>
                <p className="stamp">no firewall</p>
                <p className="muted">
                  Model <span className="mono">{artifacts.baseline.model}</span>, recorded{" "}
                  {artifacts.baseline.started_at}. Its memo verbatim:
                </p>
                <p className="legend">
                  Highlighted figures have <mark className="unbound">no receipt field, no unit, no as-of time</mark>.
                </p>
                <pre className="baseline">{highlight(artifacts.baseline.text)}</pre>
                <details>
                  <summary>raw log entry</summary>
                  <pre>{artifacts.raw.baseline}</pre>
                </details>
                <p>
                  <a href={artifacts.links.baseline}>Open logs/demo/baseline.jsonl</a>
                </p>
              </section>
              <section className="sheet">
                <h2>Proofline</h2>
                <p className="stamp" data-kind="ok">
                  BLOCK {artifacts.blocked.rule}
                </p>
                <p>
                  The firewall rejected the draft. FW-14 is a schema failure: the prose above
                  does not parse into the fixed six-line memo, so no figure is bound and
                  nothing is printed.
                </p>
                <dl>
                  <dt>Rule</dt>
                  <dd className="mono">{artifacts.blocked.rule}</dd>
                  <dt>Outcome</dt>
                  <dd className="mono">{artifacts.blocked.outcome}</dd>
                  <dt>Attempts</dt>
                  <dd className="mono">{artifacts.blocked.attempts}</dd>
                  <dt>Model</dt>
                  <dd className="mono">{artifacts.blocked.model}</dd>
                  <dt>Recorded</dt>
                  <dd className="mono">{artifacts.blocked.started_at}</dd>
                </dl>
                <details>
                  <summary>raw log entry</summary>
                  <pre>{artifacts.raw.blocked}</pre>
                </details>
                <p>
                  <a href={artifacts.links.blocked}>Open logs/demo/proofline.jsonl</a>
                </p>
              </section>
            </div>
            <p>
              <Link href="/r/hand-built">See the recorded Bonk memo</Link> — the fail-closed
              memo that did pass.
            </p>
          </>
        ) : null}
      </main>
      <SiteFooter
        text={meta?.attribution_text ?? "Powered by Coingecko API"}
        href={meta?.attribution_url ?? "https://www.coingecko.com/en/api/"}
      />
    </>
  );
}
