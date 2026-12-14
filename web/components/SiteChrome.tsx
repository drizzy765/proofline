"use client";

import Link from "next/link";
import { useEffect, useId, useRef, useState } from "react";

import { Mark } from "./Mark";
import { useTamperState } from "./TamperState";

const LINKS = [
  { href: "/", label: "Memo", external: false },
  { href: "/proof", label: "Proof", external: false },
  { href: "/compare", label: "Compare", external: false },
  { href: "/batch", label: "Batch", external: false },
  { href: "/blocks", label: "Blocks", external: false },
  { href: "https://github.com/drizzy765/proofline", label: "GitHub", external: true },
] as const;

export function SiteHeader({ current }: { current: string }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const buttonRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        buttonRef.current?.focus();
      }
    }
    function onPointer(event: PointerEvent) {
      const target = event.target;
      if (!(target instanceof Node)) {
        return;
      }
      if (panelRef.current?.contains(target) || buttonRef.current?.contains(target)) {
        return;
      }
      setOpen(false);
      buttonRef.current?.focus();
    }
    document.addEventListener("keydown", onKey);
    document.addEventListener("pointerdown", onPointer);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("pointerdown", onPointer);
    };
  }, [open]);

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
        <nav
          id={panelId}
          className={`nav${open ? " is-open" : ""}`}
          aria-label="Primary"
          ref={panelRef}
        >
          {LINKS.map((item) =>
            item.external ? (
              <a
                key={item.href}
                href={item.href}
                rel="noreferrer"
                onClick={() => setOpen(false)}
              >
                {item.label}
              </a>
            ) : (
              <Link
                key={item.href}
                href={item.href}
                aria-current={current === item.href ? "page" : undefined}
                onClick={() => setOpen(false)}
              >
                {item.label}
              </Link>
            ),
          )}
        </nav>
        <button
          ref={buttonRef}
          type="button"
          className="menu-btn"
          aria-expanded={open}
          aria-controls={panelId}
          onClick={() => setOpen((value) => !value)}
        >
          Menu
        </button>
      </div>
    </header>
  );
}

export function SiteFooter({ text, href }: { text: string; href: string }) {
  const { tampered } = useTamperState();
  return (
    <footer className="foot">
      <div className="page">
        {tampered ? (
          <span />
        ) : (
          <p className="verdict-copy">
            <b>VERIFIED</b> means the cited CoinGecko fields, the receipt chain, and the
            on-chain hash all match. It does not mean the full response was republished or
            that the price is still current. Freshness is a separate refetch check.
          </p>
        )}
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
