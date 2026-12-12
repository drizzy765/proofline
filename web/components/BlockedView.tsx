import type { BlockedPayload } from "@/lib/types";

export function BlockedView({ payload }: { payload: BlockedPayload }) {
  return (
    <article className="receipt memo">
      <span className="perf-top" />
      <span className="perf-bottom" />
      <span className="stub-line" />
      <span className="punch t" />
      <span className="punch b" />
      <div className="memo-head">
        <div>
          <span
            className="stamp stamp--tampered"
            role="img"
            aria-label="State: blocked — the firewall rejected the memo"
          >
            BLOCK
          </span>
          <h2 className="memo-title" style={{ marginTop: "14px" }}>
            Firewall block
          </h2>
        </div>
      </div>
      <p className="hash-line">
        <span className="k">Rule</span> <span className="v mono">{payload.blocked.rule}</span>
      </p>
      <p className="meta-line">{payload.blocked.detail}</p>
      {payload.blocked.claim_id ? (
        <p className="hash-line">
          <span className="k">Claim</span>{" "}
          <span className="v mono">{payload.blocked.claim_id}</span>
        </p>
      ) : null}
    </article>
  );
}
