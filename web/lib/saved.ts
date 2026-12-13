/** Disk-only compare targets. These ids match files under examples/bundles/. */

export const SAVED_MEMOS = [
  { id: "hand-built", label: "Bonk" },
  { id: "01a26f82-3781-78d5-bce3-bc7c13e4d913", label: "Bonk re-read" },
  { id: "01a2660d-6e70-7a22-9bb1-9c5ede23c4ac", label: "SLERF" },
  { id: "01a2660d-de1e-7fa3-b630-a26aecb2e507", label: "dogwifhat" },
] as const;

export type SavedId = (typeof SAVED_MEMOS)[number]["id"];
