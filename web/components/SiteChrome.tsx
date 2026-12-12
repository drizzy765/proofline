"use client";

import Link from "next/link";
import { useState } from "react";

import { Mark } from "./Mark";

const LINKS = [
  { href: "/", label: "Memo" },
  { href: "/proof", label: "Proof" },
  { href: "/compare", label: "Compare" },
  { href: "/blocks", label: "Blocks" },
] as const;

export function SiteHeader({ current }: { current: string }) {
  const [open, setOpen] = useState(false);
  return (
    <header className="topbar">
      <a className="skip" href="#main">
        Skip to content
      </a>
      <div className="page">
        <Link className="brand" href="/" aria-label="Proofline home">
          <Mark />
          <span className="wordmark">Proofline</span>
        </Link>
        <nav className={`nav${open ? " is-open" : ""}`} aria-label="Primary">
          {LINKS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              aria-current={current === item.href ? "page" : undefined}
              onClick={() => setOpen(false)}
            >
              {item.label}
            </Link>
          ))}
        </nav>
        <button
          type="button"
          className="btn btn-secondary btn-sm menu-btn"
          aria-expanded={open}
          onClick={() => setOpen((value) => !value)}
        >
          Menu
        </button>
      </div>
    </header>
  );
}

export function SiteFooter({ text, href }: { text: string; href: string }) {
  return (
    <footer className="foot">
      <div className="page">
        <p className="verdict-copy">
          <b>VERIFIED</b> means the cited CoinGecko fields, the receipt chain, and the
          on-chain hash all match. It does not mean the full response was republished or
          that the price is still current. Freshness is a separate refetch check.
        </p>
        <div className="attrib">
          <Link className="brand" href="/" aria-label="Proofline home">
            <Mark />
            <span className="wordmark">Proofline</span>
          </Link>
          <span className="powered">
            <a href={href} rel="noopener noreferrer">
              {text}
            </a>
          </span>
        </div>
      </div>
    </footer>
  );
}
