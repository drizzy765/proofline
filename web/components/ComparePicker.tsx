"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { SAVED_MEMOS } from "@/lib/saved";

export function ComparePicker({ a, b }: { a: string; b: string }) {
  const router = useRouter();
  const [left, setLeft] = useState(a);
  const [right, setRight] = useState(b);
  const same = left === right;

  function go(event: FormEvent) {
    event.preventDefault();
    if (same) {
      return;
    }
    router.push(`/compare?a=${encodeURIComponent(left)}&b=${encodeURIComponent(right)}`);
  }

  return (
    <form onSubmit={go}>
      <div className="pair" style={{ gap: "20px" }}>
        <div className="field">
          <label htmlFor="left">First memo</label>
          <select
            id="left"
            className="input"
            value={left}
            onChange={(event) => setLeft(event.target.value)}
          >
            {SAVED_MEMOS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
        <div className="field">
          <label htmlFor="right">Second memo</label>
          <select
            id="right"
            className="input"
            value={right}
            onChange={(event) => setRight(event.target.value)}
          >
            {SAVED_MEMOS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div className="btn-row">
        <button className="btn btn-primary" type="submit" disabled={same}>
          Compare
        </button>
      </div>
      {same ? (
        <p className="err-line" role="alert">
          <span className="glyph" aria-hidden="true">
            ✕
          </span>
          <span>Compare needs two different reports.</span>
        </p>
      ) : null}
    </form>
  );
}
