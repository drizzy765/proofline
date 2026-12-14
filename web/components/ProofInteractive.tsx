"use client";

import Link from "next/link";
import { useState } from "react";

import { apiPost } from "@/lib/api";
import type { ProofRow, VerifyPayload } from "@/lib/types";

import { CopyButton } from "./CopyButton";
import { StatusSteps } from "./StatusSteps";

function Row({ row }: { row: ProofRow }) {
  const [result, setResult] = useState<VerifyPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [slow, setSlow] = useState(false);

  async function checkChain() {
    setBusy(true);
    setSlow(false);
    setError(null);
    const timer = window.setTimeout(() => setSlow(true), 800);
    try {
      const { status, body } = await apiPost<VerifyPayload>("/api/proof/verify", {
        report_id: row.report_id,
      });
      if (status === 404) {
        setError("That memo is not on this API.");
        return;
      }
      setResult(body);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chain check failed.");
    } finally {
      window.clearTimeout(timer);
      setBusy(false);
      setSlow(false);
    }
  }

  return (
    <article className="receipt memo" style={{ marginBottom: "26px" }}>
      <span className="perf-top" />
      <span className="perf-bottom" />
      <span className="stub-line" />
      <span className="punch t" />
      <span className="punch b" />
      <div className="memo-head">
        <div>
          <span className="stamp" role="img" aria-label="State: recorded">
            Anchored
          </span>
          <h2 className="memo-title" style={{ marginTop: "14px" }}>
            {row.title ?? row.report_id}
          </h2>
          <p className="mint">{row.subject_id}</p>
        </div>
      </div>
      <p className="hash-line">
        <span className="k">Bundle hash</span> <span className="v mono">{row.bundle_hash}</span>
      </p>
      <p className="hash-line">
        <span className="k">Signature</span>{" "}
        <a
          className="v mono"
          href={row.explorer_url}
          target="_blank"
          rel="noreferrer"
          title={row.signature}
        >
          {row.signature}
        </a>
      </p>
      <p className="hash-line">
        <span className="k">Cluster</span> <span className="v mono">{row.cluster}</span>
        {row.slot !== null ? (
          <>
            {" "}
            <span className="k">Slot</span> <span className="v mono">{row.slot}</span>
          </>
        ) : null}
      </p>
      {row.block_time_text ? (
        <p className="hash-line">
          <span className="k">Block time</span>{" "}
          <span className="v mono">
            {row.block_time_iso ? (
              <time dateTime={row.block_time_iso}>{row.block_time_text}</time>
            ) : (
              row.block_time_text
            )}
          </span>
        </p>
      ) : null}
      <div className="memo-tools">
        <a
          className="btn btn-secondary btn-sm"
          href={row.explorer_url}
          target="_blank"
          rel="noreferrer"
          title={row.signature}
        >
          View the memo transaction
        </a>
        <Link className="btn btn-secondary btn-sm" href={`/r/${row.report_id}`}>
          Open memo
        </Link>
      </div>
      <div className="hash-line verify-line">
        <span>
          <span className="k">Verify</span> <span className="v">{row.verify_command}</span>
        </span>
        <CopyButton value={row.verify_command} />
      </div>
      <div className="btn-row">
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => void checkChain()}
          disabled={busy}
          aria-busy={busy}
        >
          {busy ? (slow ? "Reading chain…" : "Checking…") : "Check chain now"}
        </button>
      </div>
      {slow ? (
        <p className="asof" role="status">
          Reading chain…
        </p>
      ) : null}
      {result?.status === "VERIFIED" && result.readback?.cached ? (
        <p className="asof" role="status">
          Verified {result.readback.age_seconds ?? 0} s ago · slot{" "}
          {result.readback.slot ?? "—"}
        </p>
      ) : null}
      {error ? (
        <p className="err-line" role="alert">
          <span className="glyph" aria-hidden="true">
            ✕
          </span>
          <span>{error}</span>
        </p>
      ) : null}
      {result ? <StatusSteps result={result} /> : null}
    </article>
  );
}

export function ProofInteractive({ rows }: { rows: ProofRow[] }) {
  if (rows.length === 0) {
    return <p className="muted">No anchored memo is saved.</p>;
  }
  return (
    <>
      {rows.map((row) => (
        <Row key={row.report_id} row={row} />
      ))}
    </>
  );
}
