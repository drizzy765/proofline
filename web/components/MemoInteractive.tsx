"use client";

import { useEffect, useState, type CSSProperties } from "react";

import { apiGet, apiHref, apiPost } from "@/lib/api";
import { displayTitle, formatStamp, rereadStamp } from "@/lib/format";
import type { LineView, MemoPayload, ReceiptPayload, VerifyPayload } from "@/lib/types";

import { CoinGeckoAttribution } from "./CoinGeckoAttribution";
import { CopyButton } from "./CopyButton";
import { ReceiptPanel } from "./ReceiptPanel";
import { StatusSteps } from "./StatusSteps";
import { useTamperState } from "./TamperState";

export function MemoInteractive({ memo }: { memo: MemoPayload }) {
  const [receipt, setReceipt] = useState<LineView | null>(null);
  const [citation, setCitation] = useState<string | null>(null);
  const [openLine, setOpenLine] = useState<string | null>(null);
  const [receiptError, setReceiptError] = useState<string | null>(null);
  const [tamper, setTamper] = useState<VerifyPayload | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const reportId = memo.report.report_id;
  const { setTampered } = useTamperState();

  const tampered = tamper?.status === "TAMPERED";
  const stale =
    tamper?.status === "UNVERIFIED" || tamper?.status === "UNVERIFIED_STALE";

  useEffect(() => {
    setTampered(tampered);
  }, [tampered, setTampered]);

  async function onLine(line: LineView) {
    if (line.status !== "bound") {
      return;
    }
    if (openLine === line.line_id) {
      setOpenLine(null);
      setReceipt(null);
      setCitation(null);
      return;
    }
    setOpenLine(line.line_id);
    setBusy(line.line_id);
    setReceiptError(null);
    try {
      const { status, body } = await apiGet<ReceiptPayload>(
        `/api/reports/${reportId}/lines/${line.line_id}`,
      );
      if (status !== 200 || body.kind !== "receipt") {
        setReceiptError("That receipt is not available.");
        setReceipt(null);
        return;
      }
      setReceipt(body.line);
      setCitation(body.citation ?? null);
    } catch (err) {
      setReceiptError(err instanceof Error ? err.message : "Receipt request failed.");
      setReceipt(null);
    } finally {
      setBusy(null);
    }
  }

  async function tamperOnce() {
    setBusy("tamper");
    try {
      const { status, body } = await apiPost<VerifyPayload>("/api/demo/tamper", {
        report_id: reportId,
      });
      if (status === 404) {
        setReceiptError("The tamper control is off on this API.");
        return;
      }
      setTamper(body);
    } catch (err) {
      setReceiptError(err instanceof Error ? err.message : "Tamper request failed.");
    } finally {
      setBusy(null);
    }
  }

  const reread = Boolean(memo.source_report_id);
  const unanchored = !memo.anchored;
  const stampClass = tampered
    ? "stamp stamp--tampered stamp--play"
    : stale || unanchored
      ? "stamp stamp--stale"
      : "stamp";
  const stampWord = tampered
    ? "TAMPERED"
    : stale
      ? "Stale"
      : unanchored
        ? "UNANCHORED"
        : reread
          ? rereadStamp(memo.report.created_at)
          : "Recorded";
  const stampAlt = tampered
    ? "State: tampered — the file no longer matches the on-chain hash"
    : stale
      ? "State: stale — figures are shown as previously recorded"
      : unanchored
        ? "State: unanchored — receipts are live, the hash is not on chain"
        : reread
          ? "State: re-read — this bundle was generated from a later CoinGecko read"
          : "State: recorded";

  return (
    <article className="receipt memo enter-card" aria-labelledby="memo-title">
      <span className="perf-top" />
      <span className="perf-bottom" />
      <span className="stub-line" />
      <span className="punch t" />
      <span className="punch b" />

      <div className={`memo-head${tampered ? " memo-head--stamped" : ""}`}>
        <div>
          <span className={stampClass} role="img" aria-label={stampAlt}>
            {stampWord}
          </span>
          <h2 className="memo-title" id="memo-title" style={{ marginTop: "14px" }}>
            {displayTitle(memo.name, memo.symbol)}
          </h2>
          {memo.report.subject_id ? <p className="mint">{memo.report.subject_id}</p> : null}
        </div>
      </div>

      {unanchored ? (
        <p className="asof" role="status">
          <span className="glyph" aria-hidden="true">
            ◷
          </span>
          Anchoring runs on the CLI — this memo&apos;s receipts are live, its hash is
          not on chain.
        </p>
      ) : null}

      <p className="meta-line">
        {reread ? (
          memo.freshness_disclosure || "Re-read from the original bundle."
        ) : (
          <>
            Recorded{" "}
            <time dateTime={memo.report.created_at}>
              {memo.recorded_at_text || formatStamp(memo.report.created_at)}
            </time>
            .{" "}
            {memo.freshness_disclosure
              ? memo.freshness_disclosure
              : "Freshness is a separate refetch and is not performed here."}
          </>
        )}
      </p>
      {memo.source_report_id ? (
        <p className="hint">
          <a href={`/r/${memo.source_report_id}`}>Original recorded memo</a>
        </p>
      ) : null}
      {memo.ticker_receipt ? (
        <aside className="ticker-receipt" aria-label={memo.ticker_receipt.title}>
          <p className="cardhead">
            <span className="k">{memo.ticker_receipt.title}</span>
          </p>
          <p className="hash-line">
            <span className="k">query</span>{" "}
            <span className="v mono">{memo.ticker_receipt.query}</span>
          </p>
          <p className="hash-line">
            <span className="k">candidates</span>{" "}
            <span className="v mono">{memo.ticker_receipt.candidate_count}</span>
          </p>
          {memo.ticker_receipt.chosen_id ? (
            <p className="hash-line">
              <span className="k">chosen id</span>{" "}
              <span className="v mono">{memo.ticker_receipt.chosen_id}</span>
            </p>
          ) : null}
          <p className="hash-line">
            <span className="k">as of</span>{" "}
            <time className="v" dateTime={memo.ticker_receipt.as_of}>
              {memo.ticker_receipt.as_of_text}
            </time>
          </p>
          <p className="hash-line">
            <span className="k">{memo.ticker_receipt.endpoint_key}</span>{" "}
            <span className="v mono">{memo.ticker_receipt.field_path}</span>
          </p>
        </aside>
      ) : null}

      {memo.explorer_url && memo.signature ? (
        <p className="hash-line">
          <span className="k">Memo transaction:</span>{" "}
          <a
            className="v mono-token"
            href={memo.explorer_url}
            target="_blank"
            rel="noreferrer"
            title={memo.signature}
          >
            {`${memo.signature.slice(0, 20)}…`}
          </a>
        </p>
      ) : null}

      <div className="memo-tools">
        <span className="tool-label">Share</span>
        <span className="mono-token">{memo.share_path}</span>
        <CopyButton value={memo.share_path} />
        <a className="btn btn-secondary btn-sm" href={apiHref(memo.bundle_href)}>
          Download bundle
        </a>
      </div>

      {unanchored ? (
        <p className="hint">Live memos are not permanent — download the bundle to keep it.</p>
      ) : null}

      {memo.anchored ? (
        <div className="hash-line verify-line">
          <span>
            <span className="k">Verify</span> <span className="v">{memo.verify_command}</span>
          </span>
          <CopyButton value={memo.verify_command} />
        </div>
      ) : null}

      {tampered ? (
        <div className="verdict-block">
          <p className="verdict-block__lead">The file was edited after it was anchored.</p>
          <p className="verdict-block__detail">
            V5 fail — memo mismatch. The hash on Solana commits a different bundle.
          </p>
          <p className="verdict-block__note">
            TAMPERED means the bundle hash no longer matches the memo on Solana. None of the
            figures below are verified.
          </p>
        </div>
      ) : (
        <p
          className="meta-line"
          style={{ maxWidth: "78ch", marginTop: "18px", paddingTop: "16px", borderTop: "1px solid var(--line-2)" }}
        >
          {memo.sentence}
        </p>
      )}

      <ul className="rows">
        {memo.report.lines.map((line, index) => {
          const unbound = line.status !== "bound";
          return (
            <li key={line.line_id}>
              <button
                type="button"
                className={`row${unbound ? " is-unbound" : ""}`}
                style={{ "--i": index } as CSSProperties}
                aria-expanded={openLine === line.line_id}
                onClick={() => void onLine(line)}
                disabled={unbound || busy === line.line_id}
              >
                <span className="n">{index + 1}</span>
                <span className="k">{line.label}</span>
                <span className={`v${unbound ? " unbound" : ""}`}>{line.button_text}</span>
              </button>
            </li>
          );
        })}
      </ul>

      {memo.derived.length > 0 ? (
        <p className="read">
          {memo.derived.map((row) => (
            <span key={row.fn}>{row.text}</span>
          ))}
        </p>
      ) : null}

      <p className="hint">Select a line to open its receipt.</p>

      {receiptError ? (
        <p className="err-line" role="alert">
          <span className="glyph" aria-hidden="true">
            ✕
          </span>
          <span>{receiptError}</span>
        </p>
      ) : null}

      {receipt ? (
        <ReceiptPanel
          line={receipt}
          bundleHash={memo.bundle_hash}
          signature={memo.signature}
          name={memo.name}
          citationText={citation}
        />
      ) : null}

      {stale && tamper?.message ? (
        <p className="asof">
          <span className="glyph" aria-hidden="true">
            ◷
          </span>
          {tamper.message}
        </p>
      ) : null}

      <div className="receipt-foot">
        {memo.tamper_enabled && memo.anchored ? (
          <button
            type="button"
            className="btn btn-destructive"
            onClick={() => void tamperOnce()}
            disabled={busy === "tamper"}
          >
            Try it: change one digit
          </button>
        ) : (
          <span />
        )}
        <span className={`verdict ${tampered ? "verdict--bad" : stale || unanchored ? "verdict--stale" : "verdict--ok"}`}>
          <span className="glyph" aria-hidden="true">
            {tampered ? "✕" : stale || unanchored ? "◷" : "✓"}
          </span>{" "}
          {tampered ? "memo mismatch" : stale ? "stale" : unanchored ? "not on chain" : "bundle hash matches"}
        </span>
      </div>

      {tamper ? (
        <details style={{ marginTop: "14px" }}>
          <summary className="hint" style={{ cursor: "pointer" }}>
            show steps
          </summary>
          <StatusSteps result={tamper} />
        </details>
      ) : null}

      <div className="cg-attrib-row">
        <CoinGeckoAttribution />
      </div>
    </article>
  );
}
