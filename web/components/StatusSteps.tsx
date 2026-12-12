import type { VerifyPayload } from "@/lib/types";

const KIND: Record<string, "ok" | "bad" | "warn"> = {
  VERIFIED: "ok",
  TAMPERED: "bad",
  UNVERIFIED: "warn",
  UNVERIFIED_STALE: "warn",
  UNANCHORED: "warn",
  INVALID: "bad",
};

function verdict(status: string): string {
  switch (status) {
    case "VERIFIED":
      return "Verified — cited fields, receipt chain and on-chain hash all match.";
    case "TAMPERED":
      return "Tampered — the verifier reports memo mismatch.";
    case "UNVERIFIED":
    case "UNVERIFIED_STALE":
      return "Stale — figures are shown as previously recorded.";
    default:
      return status;
  }
}

export function StatusSteps({ result }: { result: VerifyPayload }) {
  const kind = KIND[result.status] ?? "warn";
  const rb = result.readback;
  return (
    <div className="receipt-panel" data-state={kind}>
      <p className="meta-line">
        <b>{verdict(result.status)}</b>
        {result.message ? ` ${result.message}` : ""}
      </p>
      {rb ? (
        <p className="hash-line">
          <span className="k">Read-back</span>{" "}
          <span className="v mono">
            slot {rb.slot} · {rb.commitment}
            {rb.block_time_text ? ` · block time ${rb.block_time_text}` : ""}
            {rb.endpoint ? ` · ${rb.endpoint}` : ""}
          </span>
        </p>
      ) : null}
      <ol className="steps">
        {result.steps.map((step) => (
          <li key={step.id}>
            <span className="n">{step.id}</span>
            <span className="s">{step.status}</span>
            <span className="d">{step.detail}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
