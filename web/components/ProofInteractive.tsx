"use client";

import Link from "next/link";
import { useState } from "react";

import { apiHref, apiPost } from "@/lib/api";
import type { ProofRow, VerifyPayload } from "@/lib/types";

import { CopyField } from "./CopyField";
import { StatusSteps } from "./StatusSteps";

function Row({ row }: { row: ProofRow }) {
  const [result, setResult] = useState<VerifyPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function checkChain() {
    setBusy(true);
    setError(null);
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
      setBusy(false);
    }
  }

  return (
    <article className="sheet stack-sheet">
      <h2>{row.name && row.symbol ? `${row.name} · ${row.symbol}` : row.report_id}</h2>
      <p className="mono">{row.subject_id}</p>
      <dl>
        <dt>Memo</dt>
        <dd>
          <Link href={`/r/${row.report_id}`}>/r/{row.report_id}</Link>
        </dd>
        <dt>Bundle hash</dt>
        <dd className="mono">{row.bundle_hash}</dd>
        <dt>Signature</dt>
        <dd className="mono">{row.signature}</dd>
        <dt>Cluster</dt>
        <dd>{row.cluster}</dd>
        {row.slot !== null ? (
          <>
            <dt>Slot</dt>
            <dd>{row.slot}</dd>
          </>
        ) : null}
        {row.block_time !== null ? (
          <>
            <dt>Block time</dt>
            <dd>{row.block_time}</dd>
          </>
        ) : null}
        <dt>Explorer</dt>
        <dd>
          <a href={row.explorer_url} rel="noopener noreferrer">
            View the memo transaction
          </a>
        </dd>
        <dt>Download</dt>
        <dd>
          <a href={apiHref(`/r/${row.report_id}/bundle.json`)}>Download bundle</a>
        </dd>
      </dl>
      <CopyField label="Verify" value={row.verify_command} />
      <p>
        <button type="button" onClick={() => void checkChain()} disabled={busy}>
          {busy ? "Checking chain" : "Check chain now"}
        </button>
      </p>
      {error ? (
        <p className="alert" role="alert">
          {error}
        </p>
      ) : null}
      {result ? <StatusSteps result={result} /> : null}
    </article>
  );
}

export function ProofInteractive({ rows }: { rows: ProofRow[] }) {
  if (rows.length === 0) {
    return <p>No anchored memo is saved.</p>;
  }
  return (
    <>
      {rows.map((row) => (
        <Row key={row.report_id} row={row} />
      ))}
    </>
  );
}
