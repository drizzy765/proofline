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
      <div className="row">
        <label htmlFor="left">
          First memo
          <select
            id="left"
            value={left}
            onChange={(event) => setLeft(event.target.value)}
          >
            {SAVED_MEMOS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <label htmlFor="right">
          Second memo
          <select
            id="right"
            value={right}
            onChange={(event) => setRight(event.target.value)}
          >
            {SAVED_MEMOS.map((item) => (
              <option key={item.id} value={item.id}>
                {item.label}
              </option>
            ))}
          </select>
        </label>
        <button type="submit" disabled={same}>
          Compare
        </button>
      </div>
      {same ? (
        <p className="alert" role="alert">
          Compare needs two different reports.
        </p>
      ) : null}
    </form>
  );
}
