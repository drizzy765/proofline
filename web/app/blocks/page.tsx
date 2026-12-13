import type { Metadata } from "next";
import type { ReactNode } from "react";

import Link from "next/link";

import { SiteFooter, SiteHeader } from "@/components/SiteChrome";
import { apiGet } from "@/lib/api";
import { formatStamp } from "@/lib/format";
import type { BlocksPayload, ErrorPayload, Meta } from "@/lib/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: { absolute: "Why Proofline blocks" },
};

function highlight(text: string): ReactNode[] {
  const pattern =
    /\$\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s?(?:billion|million|thousand|trillion|bn|[KMBT])\b|\d[\d,]*(?:\.\d+)?%|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d{4,}/g;
  const parts: ReactNode[] = [];
  let last = 0;
  let match: RegExpExecArray | null;
  let key = 0;
  while ((match = pattern.exec(text)) !== null) {
    if (match.index > last) {
      parts.push(text.slice(last, match.index));
    }
    const token = match[0];
    const rest = text.slice(match.index + token.length, match.index + token.length + 16)
      .trimStart()
      .toLowerCase();
    const year = /^(?:19|20)\d{2}$/.test(token);
    if (year || rest.startsWith("decimal")) {
      parts.push(token);
    } else {
      parts.push(
        <mark key={key++} className="unbound" title="no receipt field, no unit, no as-of time">
          {token}
        </mark>,
      );
    }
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
      <main id="main">
        <div className="page">
          <section className="hero" style={{ paddingBottom: "20px" }}>
            <h1>Why Proofline refuses to print</h1>
            <p className="lede">
              The same five CoinGecko receipts, two agents. One is allowed to write prose;
              one must bind every figure to a receipt field or a whitelisted calculator.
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
          {artifacts ? (
            <>
              <div className="pair">
                <div>
                  <article className="receipt" style={{ padding: "24px 26px" }}>
                    <p className="cardhead">
                      <span className="k">Plain LLM · no firewall</span>
                    </p>
                    <p className="meta-line" style={{ marginTop: 0 }}>
                      Model <span className="mono">{artifacts.baseline.model}</span>, recorded{" "}
                      <time dateTime={artifacts.baseline.started_at ?? undefined}>
                        {artifacts.baseline.started_at_text ||
                          formatStamp(artifacts.baseline.started_at)}
                      </time>
                      . Its memo verbatim:
                    </p>
                    <p className="legend">
                      raw model output, markdown unrendered. Highlighted figures have{" "}
                      <mark className="unbound">no receipt field, no unit, no as-of time</mark>.
                    </p>
                    <pre className="baseline">{highlight(artifacts.baseline.text)}</pre>
                    <details>
                      <summary className="hint">raw log entry</summary>
                      <pre className="raw">{artifacts.raw.baseline}</pre>
                    </details>
                    <p className="hint">
                      <a href={artifacts.links.baseline}>Open logs/demo/baseline.jsonl</a>
                    </p>
                  </article>
                </div>
                <div>
                  <article className="receipt is-tampered" style={{ padding: "24px 26px", position: "relative" }}>
                    <span className="stamp-corner">
                      <span
                        className="stamp stamp--tampered"
                        role="img"
                        aria-label="State: blocked — the firewall rejected the draft"
                      >
                        BLOCK {artifacts.blocked.rule}
                      </span>
                    </span>
                    <p className="cardhead" style={{ paddingRight: "140px" }}>
                      <span className="k">Proofline</span>
                    </p>
                    <p className="meta-line" style={{ marginTop: 0 }}>
                      The firewall rejected the draft. FW-14 is a schema failure: the prose
                      does not parse into the fixed six-line memo, so no figure is bound and
                      nothing is printed.
                    </p>
                    <p className="hash-line">
                      <span className="k">Rule</span>{" "}
                      <span className="v mono">{artifacts.blocked.rule}</span>{" "}
                      <span className="k">Outcome</span>{" "}
                      <span className="v mono">{artifacts.blocked.outcome}</span>
                    </p>
                    <p className="hash-line">
                      <span className="k">Attempts</span>{" "}
                      <span className="v mono">{artifacts.blocked.attempts}</span>{" "}
                      <span className="k">Model</span>{" "}
                      <span className="v mono">{artifacts.blocked.model}</span>
                    </p>
                    <p className="hash-line">
                      <span className="k">Recorded</span>{" "}
                      <span className="v mono">
                        <time dateTime={artifacts.blocked.started_at ?? undefined}>
                          {artifacts.blocked.started_at_text ||
                            formatStamp(artifacts.blocked.started_at)}
                        </time>
                      </span>
                    </p>
                    <details>
                      <summary className="hint">raw log entry</summary>
                      <pre className="raw">{artifacts.raw.blocked}</pre>
                    </details>
                    <p className="hint">
                      <a href={artifacts.links.blocked}>Open logs/demo/proofline.jsonl</a>
                    </p>
                  </article>
                </div>
              </div>
              <p className="hint">
                <Link href="/r/hand-built">See the recorded Bonk memo</Link> — the
                fail-closed memo that did pass.
              </p>
            </>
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
