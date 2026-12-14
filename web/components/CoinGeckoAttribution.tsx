export function CoinGeckoAttribution({ className = "" }: { className?: string }) {
  return (
    <a
      className={`cg-attrib${className ? ` ${className}` : ""}`}
      href="https://www.coingecko.com/"
      target="_blank"
      rel="noopener noreferrer"
    >
      <span className="cg-attrib__text">Data powered by</span>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/coingecko-lockup.svg" alt="CoinGecko" width={100} height={22} />
    </a>
  );
}
