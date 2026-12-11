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

export function ReceiptPanel({ line }: { line: LineView }) {
  return (
    <article className="receipt">
      <h2>{line.label}</h2>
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
