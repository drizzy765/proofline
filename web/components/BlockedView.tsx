import type { BlockedPayload } from "@/lib/types";

export function BlockedView({ payload }: { payload: BlockedPayload }) {
  return (
    <article className="sheet">
      <p className="stamp" data-kind="bad">
        BLOCK
      </p>
      <h1>Firewall block</h1>
      <p>
        Rule <code className="mono">{payload.blocked.rule}</code>
      </p>
      <p>{payload.blocked.detail}</p>
      {payload.blocked.claim_id ? (
        <p className="mono">Claim {payload.blocked.claim_id}</p>
      ) : null}
    </article>
  );
}
