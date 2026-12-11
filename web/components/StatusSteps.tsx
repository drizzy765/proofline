import type { VerifyPayload } from "@/lib/types";

export function StatusSteps({ result }: { result: VerifyPayload }) {
  const kind = result.status === "VERIFIED" ? "ok" : "bad";
  return (
    <div className="panel">
      <p className="stamp" data-kind={kind}>
        {result.status}
      </p>
      <ol className="steps">
        {result.steps.map((step) => (
          <li key={step.id}>
            <span>{step.id}</span>
            <span>{step.status}</span>
            <span>{step.detail}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
