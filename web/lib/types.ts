export type RecordedRead = {
  report_id: string;
  name: string;
  symbol: string;
  share_path: string;
  created_at: string;
  recorded_at_text: string;
  age: string;
};

export type RecordedMemo = RecordedRead & {
  mint: string;
  read_count: number;
};

export type RecordedGroup = {
  mint: string;
  name: string;
  symbol: string;
  share_path: string;
  read_count: number;
  reads: RecordedRead[];
};

export type Meta = {
  recorded_id: string;
  recorded_mint: string;
  recorded_count: number;
  recorded: RecordedMemo[];
  recorded_groups: RecordedGroup[];
  sentence: string;
  attribution_text: string;
  attribution_url: string;
  tamper_enabled: boolean;
  live_free: string[];
  github: string;
};

export type ReceiptDetail = {
  receipt_id: string;
  endpoint_key: string;
  field_path: string;
  unit: string;
  subject_type: string;
  subject_id: string;
  as_of: string;
  fetched_at: string;
  value: string;
};

export type LineView = {
  line_id: string;
  label: string;
  status: "bound" | "unavailable";
  kind: "receipt" | "calc" | "entity" | "unavailable";
  button_text: string;
  receipt: ReceiptDetail | null;
  fn: string | null;
  fn_version: string | null;
  inputs: ReceiptDetail[];
};

export type ReportView = {
  report_id: string;
  subject_id: string | null;
  created_at: string;
  lines: LineView[];
};

export type TickerReceipt = {
  title: string;
  query: string;
  candidate_count: number;
  chosen_id: string | null;
  as_of: string;
  as_of_text: string;
  endpoint_key: string;
  field_path: string;
};

export type MemoPayload = {
  kind: "memo";
  sentence: string;
  attribution_text: string;
  attribution_url: string;
  tamper_enabled: boolean;
  anchored: boolean;
  signature: string | null;
  explorer_url: string | null;
  bundle_hash: string | null;
  recorded_age: string;
  recorded_at_text: string;
  is_reread?: boolean;
  reread_stamp?: string | null;
  freshness_disclosure?: string | null;
  source_report_id?: string | null;
  ticker_receipt?: TickerReceipt | null;
  name: string | null;
  symbol: string | null;
  derived: { text: string; fn: string; fn_version: string }[];
  share_path: string;
  bundle_href: string;
  verify_command: string;
  report: ReportView;
};

export type BlockedPayload = {
  kind: "blocked";
  blocked: {
    report_id: string;
    rule: string;
    claim_id: string | null;
    detail: string;
    claim_value: string | null;
    receipt_value: string | null;
  };
  attribution_text: string;
  attribution_url: string;
};

export type MissingPayload = { kind: "missing"; error: string };
export type ErrorPayload = { kind: "error"; error: string };
export type CreatedPayload = {
  kind: "memo" | "blocked";
  report_id: string;
  share_path: string;
  via?: string | null;
};
export type Candidate = {
  name: string;
  symbol: string;
  coin_id: string | null;
  recorded: boolean;
  report_id: string | null;
};

export type AmbiguousPayload = {
  kind: "ambiguous";
  recorded_count: number;
  candidates: Candidate[];
};

export type ReportGet = MemoPayload | BlockedPayload | MissingPayload | ErrorPayload;

export type ReceiptPayload = { kind: "receipt"; line: LineView; citation?: string };

export type FreshnessPayload = {
  kind: "freshness";
  created_at: string | null;
  created_at_text?: string;
  claims: { id: string; status: string }[];
  note: string;
};

export type Step = { id: string; status: string; detail: string };
export type Readback = {
  slot: number | null;
  block_time: number | null;
  block_time_text: string | null;
  commitment: string;
  endpoint: string | null;
  signature: string | null;
  read_at: string | null;
  cached?: boolean;
  age_seconds?: number | null;
};
export type VerifyPayload = {
  status: string;
  steps: Step[];
  readback: Readback | null;
  message: string | null;
};

export type ProofRow = {
  report_id: string;
  subject_id: string;
  name: string | null;
  symbol: string | null;
  title: string | null;
  bundle_hash: string;
  signature: string;
  cluster: string;
  slot: number | null;
  block_time: number | null;
  block_time_text: string | null;
  block_time_iso: string | null;
  explorer_url: string;
  verify_command: string;
};

export type BlocksPayload = {
  baseline: {
    model: string | null;
    started_at: string | null;
    started_at_text?: string;
    text: string;
  };
  blocked: {
    rule: string | null;
    attempts: number | null;
    model: string | null;
    outcome: string | null;
    started_at: string | null;
    started_at_text?: string;
  };
  raw: { baseline: string; blocked: string };
  links: { baseline: string; blocked: string };
};

export type ComparePayload = {
  kind: "compare";
  a: MemoPayload;
  b: MemoPayload;
};

export type BatchRow = {
  kind: "memo" | "unknown";
  query: string;
  token: string;
  report_id: string | null;
  mint: string | null;
  share_path: string | null;
  message: string | null;
  price: string;
  mcap: string;
  liq_mcap: string;
  top10: string;
  verdict: string;
  age: string;
  age_relative: string | null;
};

export type BatchPayload = {
  kind: "batch";
  rows: BatchRow[];
};

export type RateLimitedPayload = {
  kind: "rate_limited";
  error: string;
  retry_after: number;
};

export type CreateResult =
  | CreatedPayload
  | AmbiguousPayload
  | ErrorPayload
  | RateLimitedPayload;
