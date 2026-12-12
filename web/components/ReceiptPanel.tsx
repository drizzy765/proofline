import type { LineView, ReceiptDetail } from "@/lib/types";

function Fields({ item }: { item: ReceiptDetail }) {
  return (
    <>
      <h3>Receipt {item.receipt_id}</h3>
      <dl>
        <dt>Endpoint</dt>
        <dd className="mono">{item.endpoint_key}</dd>
        <dt>Field</dt>
        <dd className="mono">{item.field_path}</dd>
        <dt>Unit</dt>
        <dd>{item.unit}</dd>
        <dt>Subject</dt>
        <dd className="mono">
          {item.subject_type} {item.subject_id}
        </dd>
        <dt>As of</dt>
        <dd className="mono">{item.as_of}</dd>
        <dt>Fetched</dt>
        <dd className="mono">{item.fetched_at}</dd>
        <dt>Value</dt>
        <dd>{item.value}</dd>
      </dl>
    </>
  );
}

function citation(
  line: LineView,
  bundleHash: string | null,
  signature: string | null,
): string {
  const parts = [`${line.label} ${line.button_text}`];
  if (line.kind === "calc") {
    parts.push(`(calculator ${line.fn} ${line.fn_version})`);
  } else if (line.receipt) {
    const r = line.receipt;
    parts.push(`— CoinGecko ${r.endpoint_key} ${r.field_path}, as of ${r.as_of}`);
  }
  if (bundleHash) {
    parts.push(`bundle ${bundleHash.slice(0, 16)}…`);
  }
  if (signature) {
    parts.push(`Solana tx ${signature.slice(0, 20)}…`);
  }
  return parts.join(" ");
}

export function ReceiptPanel({
  line,
  bundleHash = null,
  signature = null,
}: {
  line: LineView;
  bundleHash?: string | null;
  signature?: string | null;
}) {
  return (
    <article className="receipt">
      <h2>{line.label}</h2>
      <p>
        Citation <code className="mono">{citation(line, bundleHash, signature)}</code>{" "}
        <button
          type="button"
          onClick={() => void navigator.clipboard.writeText(citation(line, bundleHash, signature))}
        >
          Copy citation
        </button>
      </p>
      {line.kind === "calc" ? (
        <>
          <p>
            Calculator {line.fn} version {line.fn_version}
          </p>
          <p>Shown as {line.button_text}</p>
          {line.inputs.map((item) => (
            <Fields key={`${item.receipt_id}:${item.field_path}`} item={item} />
          ))}
        </>
      ) : line.receipt ? (
        <Fields item={line.receipt} />
      ) : (
        <p>{line.button_text}</p>
      )}
    </article>
  );
}
