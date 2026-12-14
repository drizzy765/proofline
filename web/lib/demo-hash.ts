import { createHash } from "node:crypto";

export type DemoBundleHashes = {
  publishedHash: string;
  tamperedHash: string;
  originalPrice: string;
  tamperedPrice: string;
  originalDisplay: string;
  tamperedDisplay: string;
};

function expandExponent(value: string): string {
  const [mantissa, exponentText] = value.toLowerCase().split("e");
  const exponent = Number.parseInt(exponentText, 10);
  const negative = mantissa.startsWith("-");
  const digits = negative ? mantissa.slice(1) : mantissa;
  const [whole, fraction = ""] = digits.split(".");
  const raw = whole + fraction;
  const point = whole.length + exponent;
  let rendered: string;
  if (point <= 0) {
    rendered = `0.${"0".repeat(-point)}${raw}`;
  } else if (point >= raw.length) {
    rendered = raw + "0".repeat(point - raw.length);
  } else {
    rendered = `${raw.slice(0, point)}.${raw.slice(point)}`;
  }
  if (rendered.includes(".")) {
    rendered = rendered.replace(/0+$/, "").replace(/\.$/, "");
  }
  return negative ? `-${rendered}` : rendered;
}

function encodeNumber(value: number): string {
  if (!Number.isFinite(value)) {
    throw new Error("non-finite number");
  }
  if (Object.is(value, -0)) {
    return "0";
  }
  if (Number.isInteger(value)) {
    return String(value);
  }
  const raw = String(value);
  return raw.includes("e") || raw.includes("E") ? expandExponent(raw) : raw;
}

function encodeString(value: string): string {
  return JSON.stringify(value);
}

export function canonicalJson(value: unknown): string {
  if (value === null) {
    return "null";
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  if (typeof value === "number") {
    return encodeNumber(value);
  }
  if (typeof value === "string") {
    return encodeString(value);
  }
  if (Array.isArray(value)) {
    return `[${value.map((item) => canonicalJson(item)).join(",")}]`;
  }
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    const parts = Object.keys(record)
      .sort()
      .map((key) => `${encodeString(key)}:${canonicalJson(record[key])}`);
    return `{${parts.join(",")}}`;
  }
  throw new Error(`unsupported value type: ${typeof value}`);
}

export function bundleHash(document: Record<string, unknown>): string {
  const body: Record<string, unknown> = {};
  for (const [key, value] of Object.entries(document)) {
    if (key === "bundle_hash" || key === "anchor") {
      continue;
    }
    body[key] = value;
  }
  return createHash("sha256").update(canonicalJson(body), "utf8").digest("hex");
}

function formatUsdDisplay(value: string): string {
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return value;
  }
  const sign = number < 0 ? "-" : "";
  const magnitude = Math.abs(number);
  const scales: [number, string][] = [
    [1_000_000_000_000, "T"],
    [1_000_000_000, "B"],
    [1_000_000, "M"],
    [1_000, "K"],
  ];
  for (const [scale, suffix] of scales) {
    if (magnitude >= scale) {
      return `${sign}${(magnitude / scale).toFixed(2)}${suffix}`;
    }
  }
  if (magnitude > 0 && magnitude < 1) {
    const precision = magnitude.toPrecision(4);
    return sign + (precision.includes("e") ? expandExponent(precision) : precision);
  }
  return `${sign}${magnitude.toFixed(2)}`;
}

function flipThirdSignificantDigit(value: string): string {
  const chars = Array.from(value);
  let started = false;
  let significant = 0;
  for (let index = 0; index < chars.length; index += 1) {
    const char = chars[index];
    if (char < "0" || char > "9") {
      continue;
    }
    if (!started) {
      if (char === "0") {
        continue;
      }
      started = true;
    }
    significant += 1;
    if (significant === 3) {
      chars[index] = String((Number(char) + 1) % 10);
      return chars.join("");
    }
  }
  throw new Error("claim has fewer than three significant digits");
}

export function demoBundleHashes(document: Record<string, unknown>): DemoBundleHashes {
  const stored = document.bundle_hash;
  if (typeof stored !== "string") {
    throw new Error("bundle hash is missing");
  }
  const published = bundleHash(document);
  if (published !== stored) {
    throw new Error("bundle hash mismatch");
  }
  const tampered = structuredClone(document);
  const report = tampered.report as Record<string, unknown> | undefined;
  const claims = report?.claims as Record<string, unknown>[] | undefined;
  if (!Array.isArray(claims)) {
    throw new Error("claims are missing");
  }
  const claim = claims.find((item) => {
    const binding = item.binding as Record<string, unknown> | undefined;
    return binding?.kind === "receipt" && item.metric !== "holder_share_pct";
  });
  if (!claim || typeof claim.value !== "string" || typeof claim.unit !== "string") {
    throw new Error("no receipt claim can be flipped");
  }
  const binding = claim.binding as Record<string, unknown>;
  const receiptId = binding.receipt_id;
  const fieldPath = binding.field_path;
  if (typeof receiptId !== "string" || typeof fieldPath !== "string") {
    throw new Error("binding is missing");
  }
  const originalPrice = claim.value;
  const tamperedPrice = flipThirdSignificantDigit(originalPrice);
  claim.value = tamperedPrice;
  const receipts = tampered.receipts as Record<string, unknown>[] | undefined;
  if (!Array.isArray(receipts)) {
    throw new Error("receipts are missing");
  }
  const receipt = receipts.find((item) => item.receipt_id === receiptId);
  const excerpts = receipt?.excerpts as Record<string, unknown>[] | undefined;
  if (!Array.isArray(excerpts)) {
    throw new Error("excerpts are missing");
  }
  const excerpt = excerpts.find(
    (item) => item.path === fieldPath && item.value === originalPrice,
  );
  if (!excerpt) {
    throw new Error("excerpt is missing");
  }
  excerpt.value = tamperedPrice;
  const tamperedHash = bundleHash(tampered);
  return {
    publishedHash: published,
    tamperedHash,
    originalPrice,
    tamperedPrice,
    originalDisplay: formatUsdDisplay(originalPrice),
    tamperedDisplay: formatUsdDisplay(tamperedPrice),
  };
}

export function shortHash(value: string): string {
  if (value.length <= 12) {
    return value;
  }
  return `${value.slice(0, 8)}…${value.slice(-4)}`;
}
