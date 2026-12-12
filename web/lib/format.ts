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
