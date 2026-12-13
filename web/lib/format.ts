export function displayTitle(
  name: string | null | undefined,
  symbol: string | null | undefined,
): string {
  if (!name) {
    return "Token memo";
  }
  if (!symbol || name === symbol) {
    return name;
  }
  return `${name} · ${symbol}`;
}

const MONTHS = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "May",
  "Jun",
  "Jul",
  "Aug",
  "Sep",
  "Oct",
  "Nov",
  "Dec",
] as const;

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** "RE-READ 13 DEC 13:05" from the second read's created-at stamp. */
export function rereadStamp(iso: string | null | undefined): string {
  if (!iso) {
    return "RE-READ";
  }
  const value = new Date(iso);
  if (Number.isNaN(value.getTime())) {
    return "RE-READ";
  }
  const day = value.getUTCDate();
  const month = MONTHS[value.getUTCMonth()].toUpperCase();
  const hh = pad2(value.getUTCHours());
  const mm = pad2(value.getUTCMinutes());
  return `RE-READ ${day} ${month} ${hh}:${mm}`;
}

function relativeAge(seconds: number): string {
  if (seconds < 60) {
    return "just now";
  }
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return `${minutes} minute${minutes === 1 ? "" : "s"} ago`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return `${hours} hour${hours === 1 ? "" : "s"} ago`;
  }
  const days = Math.floor(hours / 24);
  if (days < 14) {
    return `${days} day${days === 1 ? "" : "s"} ago`;
  }
  const weeks = Math.floor(days / 7);
  return `${weeks} week${weeks === 1 ? "" : "s"} ago`;
}

/** Absolute UTC plus relative age. Matches ``proofline.timestamps.format_stamp``. */
export function formatStamp(iso: string | null | undefined, now = new Date()): string {
  if (!iso) {
    return "";
  }
  const value = new Date(iso);
  if (Number.isNaN(value.getTime())) {
    return "";
  }
  const day = value.getUTCDate();
  const month = MONTHS[value.getUTCMonth()];
  const year = value.getUTCFullYear();
  const hh = pad2(value.getUTCHours());
  const mm = pad2(value.getUTCMinutes());
  const base = `${day} ${month} ${year}, ${hh}:${mm} UTC`;
  const seconds = Math.floor((now.getTime() - value.getTime()) / 1000);
  if (seconds < 0) {
    return base;
  }
  return `${base} (${relativeAge(seconds)})`;
}
