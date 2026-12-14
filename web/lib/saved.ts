/** Disk-only compare targets. These ids match files under examples/bundles/. */

export const SAVED_MEMOS = [
  { id: "hand-built", label: "Bonk" },
  { id: "01a26f82-3781-78d5-bce3-bc7c13e4d913", label: "Bonk re-read" },
  { id: "01a2660d-6e70-7a22-9bb1-9c5ede23c4ac", label: "SLERF" },
  { id: "01a2660d-de1e-7fa3-b630-a26aecb2e507", label: "dogwifhat" },
  { id: "01a26f89-ef73-7960-83e2-8dea8590a705", label: "POPCAT" },
  { id: "01a26f8a-2454-7d52-a0f7-634c1d92a16e", label: "MEW" },
  { id: "01a26f8a-5528-72d3-b364-48f02e2178a2", label: "PNUT" },
  { id: "01a26f8a-82b4-7cb8-8da9-043a2363db73", label: "BOME" },
  { id: "01a26f8a-b454-7365-96c7-d24684ec29f8", label: "Fartcoin" },
  { id: "01a26f8a-e55c-7b03-93cb-ec34defb4865", label: "GIGA" },
  { id: "01a26f8b-1654-7dc8-9b45-93be3bbd1d99", label: "PONKE" },
] as const;

export type SavedId = (typeof SAVED_MEMOS)[number]["id"];

/** Recorded page titles. Live-run ids fall back to a generic title. */
export const REPORT_TITLES: Record<string, string> = {
  "hand-built": "Bonk · BONK",
  "bonk-2026-12-05": "Bonk · BONK",
  "01a26f82-3781-78d5-bce3-bc7c13e4d913": "Bonk re-read · BONK",
  "01a2660d-6e70-7a22-9bb1-9c5ede23c4ac": "SLERF",
  "01a2660d-de1e-7fa3-b630-a26aecb2e507": "dogwifhat · WIF",
  "01a26f89-ef73-7960-83e2-8dea8590a705": "POPCAT",
  "01a26f8a-2454-7d52-a0f7-634c1d92a16e": "MEW",
  "01a26f8a-5528-72d3-b364-48f02e2178a2": "PNUT",
  "01a26f8a-82b4-7cb8-8da9-043a2363db73": "BOME",
  "01a26f8a-b454-7365-96c7-d24684ec29f8": "Fartcoin",
  "01a26f8a-e55c-7b03-93cb-ec34defb4865": "GIGA",
  "01a26f8b-1654-7dc8-9b45-93be3bbd1d99": "PONKE",
};

export function reportTitle(id: string): string {
  return REPORT_TITLES[id] ?? "Token memo";
}
