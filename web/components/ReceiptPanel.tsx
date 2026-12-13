import type { LineView, ReceiptDetail } from "@/lib/types";

import { CopyButton } from "./CopyButton";

function citation(
  line: LineView,
  bundleHash: string | null,
  signature: string | null,
  name: string | null,
): string {
  const head = name
    ? `${name} ${line.label.toLowerCase()} ${line.button_text}`
    : `${line.label} ${line.button_text}`;
  const parts = [head];
  if (line.kind === "calc") {
    parts.push(`(calculator ${line.fn} ${line.fn_version})`);
    if (line.inputs[0]) {
      const first = line.inputs[0];
      parts.push(`— CoinGecko ${first.endpoint_key} ${first.field_path}, as of ${first.as_of}`);
    }
  } else if (line.receipt) {
    const r = line.receipt;
    parts.push(`— CoinGecko ${r.endpoint_key} ${r.field_path}, as of ${r.as_of}`);
  }
  if (bundleHash) {
    parts.push(`bundle ${bundleHash.slice(0, 16)}…`);
  }
  if (signature) {
    parts.push(`verified on Solana tx ${signature.slice(0, 20)}…`);
  }
  return parts.join(" ");
}

function Fields({ item }: { item: ReceiptDetail }) {
  return (
    <div className="receipt-fields">
      <p className="hash-line">
        <span className="k">Endpoint</span> <span className="v mono">{item.endpoint_key}</span>
      </p>
      <p className="hash-line">
        <span className="k">Field</span> <span className="v mono">{item.field_path}</span>
      </p>
      <p className="hash-line">
        <span className="k">Unit</span> <span className="v mono">{item.unit}</span>{" "}
        <span className="k">Subject</span>{" "}
        <span className="v mono">
          {item.subject_type} {item.subject_id}
        </span>
      </p>
      <p className="hash-line">
        <span className="k">As of</span> <span className="v mono">{item.as_of}</span>{" "}
        <span className="k">Fetched</span> <span className="v mono">{item.fetched_at}</span>
      </p>
      <p className="hash-line">
        <span className="k">Value</span> <span className="v mono">{item.value}</span>
      </p>
    </div>
  );
}

export function ReceiptPanel({
  line,
  bundleHash = null,
  signature = null,
  name = null,
  citationText = null,
}: {
  line: LineView;
  bundleHash?: string | null;
  signature?: string | null;
  name?: string | null;
  citationText?: string | null;
}) {
  const copied = citationText ?? citation(line, bundleHash, signature, name);
  return (
    <article className="receipt-panel" aria-label={`${line.label} receipt`}>
      <div className="cardhead">
        <span className="k">{line.label} receipt</span>
        <CopyButton value={copied} label="Copy citation" />
      </div>
      {line.kind === "calc" ? (
        <>
          <p className="meta-line">
            Calculator {line.fn} · version {line.fn_version} · shown as {line.button_text}
          </p>
          {line.inputs.map((item) => (
            <Fields key={`${item.receipt_id}:${item.field_path}`} item={item} />
          ))}
        </>
      ) : line.receipt ? (
        <Fields item={line.receipt} />
      ) : (
        <p className="meta-line">{line.button_text}</p>
      )}
    </article>
  );
}
