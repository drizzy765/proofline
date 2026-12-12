import Link from "next/link";

const LINKS = [
  { href: "/", label: "Memo" },
  { href: "/proof", label: "Proof" },
  { href: "/compare", label: "Compare" },
  { href: "/blocks", label: "Blocks" },
] as const;

export function SiteHeader({ current }: { current: string }) {
  return (
    <header className="mast">
      <a className="skip" href="#main">
        Skip to content
      </a>
      <Link className="wordmark" href="/">
        Proofline
      </Link>
      <nav className="nav" aria-label="Primary">
        {LINKS.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            aria-current={current === item.href ? "page" : undefined}
          >
            {item.label}
          </Link>
        ))}
      </nav>
    </header>
  );
}

export function SiteFooter({
  text,
  href,
}: {
  text: string;
  href: string;
}) {
  return (
    <footer className="site-foot">
      <a href={href} rel="noopener noreferrer">
        {text}
      </a>
    </footer>
  );
}
