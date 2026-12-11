"use client";

import { useRef, useState } from "react";

import { apiGet, apiHref, apiPost } from "@/lib/api";
import type { FreshnessPayload, LineView, MemoPayload, ReceiptPayload, VerifyPayload } from "@/lib/types";

import { CopyField } from "./CopyField";
import { ReceiptPanel } from "./ReceiptPanel";
import { StatusSteps } from "./StatusSteps";

export function MemoInteractive({ memo }: { memo: MemoPayload }) {
  const [receipt, setReceipt] = useState<LineView | null>(null);
  const [receiptError, setReceiptError] = useState<string | null>(null);
  const [freshness, setFreshness] = useState<FreshnessPayload | null>(null);
  const [tamper, setTamper] = useState<VerifyPayload | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const wantedLine = useRef<string | null>(null);
  const reportId = memo.report.report_id;

  async function openLine(line: LineView) {
    if (line.status !== "bound") {
      return;
    }
    wantedLine.current = line.line_id;
    setBusy(line.line_id);
    setReceiptError(null);
    try {
      const { status, body } = await apiGet<ReceiptPayload>(
        `/api/reports/${reportId}/lines/${line.line_id}`,
      );
      if (wantedLine.current !== line.line_id) {
        return;
      }
      if (status !== 200 || body.kind !== "receipt") {
        setReceiptError("That receipt is not available.");
        setReceipt(null);
        return;
      }
      setReceipt(body.line);
    } catch (err) {
      if (wantedLine.current !== line.line_id) {
        return;
      }
      setReceiptError(err instanceof Error ? err.message : "Receipt request failed.");
      setReceipt(null);
    } finally {
      if (wantedLine.current === line.line_id) {
        setBusy(null);
      }
    }
  }

  async function checkFreshness() {
    setBusy("freshness");
    try {
      const { body } = await apiPost<FreshnessPayload>(
        `/api/reports/${reportId}/freshness`,
        {},
      );
      setFreshness(body);
    } catch (err) {
      setFreshness(null);
      setReceiptError(err instanceof Error ? err.message : "Freshness request failed.");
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

  return (
    <>
      {memo.report.subject_id ? (
        <p className="mono">{memo.report.subject_id}</p>
      ) : null}
      <p className="muted mono">Recorded {memo.report.created_at}</p>
      <CopyField label="Share" value={memo.share_path} />
      <p>
        <a className="btn" href={apiHref(memo.bundle_href)}>
          Download bundle
        </a>
      </p>
      <CopyField label="Verify" value={memo.verify_command} />
      <p>{memo.sentence}</p>
      <ol className="lines">
        {memo.report.lines.map((line, index) => (
          <li key={line.line_id} id={`line-${line.line_id}`}>
            <span className="n">{index + 1}</span>
            <span className="label">{line.label}</span>
            <span className="figure">
              {line.status === "bound" ? (
                <button
                  type="button"
                  onClick={() => void openLine(line)}
                  disabled={busy === line.line_id}
                >
                  {line.button_text}
                </button>
              ) : (
                line.button_text
              )}
            </span>
          </li>
        ))}
      </ol>
      <section className="receipt" aria-live="polite">
        {receiptError ? (
          <p className="alert" role="alert">
            {receiptError}
          </p>
        ) : null}
        {receipt ? (
          <ReceiptPanel line={receipt} />
        ) : (
          <p className="muted">Select a line to open its receipt.</p>
        )}
      </section>
      <p>
        <button type="button" onClick={() => void checkFreshness()} disabled={busy === "freshness"}>
          {busy === "freshness" ? "Checking freshness" : "Check freshness"}
        </button>
      </p>
      {freshness ? (
        <section className="panel" aria-live="polite">
          <p>{freshness.note}</p>
          <ul className="candidates">
            {freshness.claims.map((row) => (
              <li key={row.id} className="mono">
                {row.id}: {row.status}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {memo.tamper_enabled ? (
        <>
          <p>
            <button
              type="button"
              className="btn-stamp"
              onClick={() => void tamperOnce()}
              disabled={busy === "tamper"}
            >
              {busy === "tamper" ? "Changing one digit" : "Change one digit"}
            </button>
          </p>
          {tamper ? <StatusSteps result={tamper} /> : null}
        </>
      ) : null}
    </>
  );
}
