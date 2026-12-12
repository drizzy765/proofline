import type { VerifyPayload } from "@/lib/types";

const KIND: Record<string, "ok" | "bad" | "warn"> = {
  VERIFIED: "ok",
  TAMPERED: "bad",
  UNVERIFIED: "warn",
  UNANCHORED: "warn",
  INVALID: "bad",
};

function verdict(status: string): string {
  switch (status) {
    case "VERIFIED":
      return "Verified — anyone can re-run this.";
    case "TAMPERED":
      return "Not verified — the hash on Solana does not match this file.";
    case "UNVERIFIED":
      return "Could not reach Solana just now. The bundle still matches the hash we read before. Retrying…";
    default:
      return status;
  }
}

export function StatusSteps({ result }: { result: VerifyPayload }) {
  const kind = KIND[result.status] ?? "warn";
  const rb = result.readback;
  return (
    <div className="panel">
      <p className="stamp" data-kind={kind}>
        {result.status}
      </p>
      <p>{verdict(result.status)}</p>
      {rb ? (
        <p className="mono muted">
          slot {rb.slot} · {rb.commitment}
          {rb.block_time !== null ? ` · block time ${rb.block_time}` : ""}
          {rb.endpoint ? ` · ${rb.endpoint}` : ""}
        </p>
      ) : null}
      <details>
        <summary>show steps</summary>
        <ol className="steps">
          {result.steps.map((step) => (
            <li key={step.id}>
              <span>{step.id}</span>
              <span>{step.status}</span>
              <span>{step.detail}</span>
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
