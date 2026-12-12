import type { Metadata } from "next";

import Link from "next/link";

import { SiteFooter, SiteHeader } from "@/components/SiteChrome";

export const metadata: Metadata = {
  title: "Why Proofline blocks",
};

export default function BlocksPage() {
  return (
    <>
      <SiteHeader current="/blocks" />
      <main id="main" className="shell">
        <header className="lede">
          <h1>Why Proofline refuses to print</h1>
          <p>
            The same five CoinGecko receipts, two agents. One is allowed to write prose;
            one must bind every figure to a receipt field or a whitelisted calculator.
          </p>
        </header>
        <div className="desk">
          <section className="sheet">
            <h2>Plain LLM</h2>
            <p className="stamp" data-kind="bad">
              no firewall
            </p>
            <p>
              A plain LLM (<code className="mono">openai/gpt-oss-120b</code>) is handed the
              five recorded receipts for Bonk and asked for a due-diligence memo.
            </p>
            <p>
              It returns a free-form memo with a market cap, a price, and a supply written
              directly into the prose. None of them points at a receipt field, a unit, or an
              as-of time. Read it and you cannot tell which number came from CoinGecko and
              which it invented.
            </p>
            <p className="muted">
              Raw log: <code className="mono">logs/demo/baseline.jsonl</code>
            </p>
          </section>
          <section className="sheet">
            <h2>Proofline</h2>
            <p className="stamp" data-kind="ok">
              BLOCK FW-14
            </p>
            <p>
              The same receipts go through the number firewall. The draft does not parse into
              the fixed six-line memo schema, so the run ends <strong>blocked</strong> with rule
              FW-14 after three attempts — no memo, no invented number, no page to misread.
            </p>
            <p>
              Fail-closed: an unbound, mislabelled, or estimated figure never reaches a memo.
              The block names the rule.
            </p>
            <p className="muted">
              Raw log: <code className="mono">logs/demo/proofline.jsonl</code>
            </p>
          </section>
        </div>
        <section className="sheet stack-sheet">
          <h2>See it for real</h2>
          <p>
            Open the recorded Bonk memo and change one digit. The verifier reports
            &ldquo;memo mismatch&rdquo; against the hash on Solana.
          </p>
          <p>
            <Link className="btn" href="/r/hand-built">
              Bonk memo
            </Link>
          </p>
        </section>
      </main>
      <SiteFooter
        text="Powered by Coingecko API"
        href="https://www.coingecko.com/en/api/"
      />
    </>
  );
}
