"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { apiPost } from "@/lib/api";
import type { AmbiguousPayload, CreateResult, RecordedMemo } from "@/lib/types";

function uniqueByMint(recorded: RecordedMemo[]): RecordedMemo[] {
  const seen = new Set<string>();
  const unique: RecordedMemo[] = [];
  for (const memo of recorded) {
    if (seen.has(memo.mint)) {
      continue;
    }
    seen.add(memo.mint);
    unique.push(memo);
  }
  return unique;
}

function uniqueMintCount(recorded: RecordedMemo[]): number {
  return uniqueByMint(recorded).length;
}

export function MemoForm({
  recordedMint,
  recorded,
}: {
  recordedMint: string;
  recorded: RecordedMemo[];
}) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"replay" | "live">("replay");
  const [passcode, setPasscode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<AmbiguousPayload["candidates"]>([]);
  const [busy, setBusy] = useState(false);
  const empty = query.trim() === "";

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (empty) {
      return;
    }
    setBusy(true);
    setError(null);
    setCandidates([]);
    try {
      const payload: Record<string, string> = { query, mode };
      if (mode === "live") {
        payload.passcode = passcode;
      }
      const { status, body } = await apiPost<CreateResult>("/api/reports", payload);
      if (status === 409 && body.kind === "ambiguous") {
        setCandidates(body.candidates);
        return;
      }
      if (body.kind === "error" || body.kind === "rate_limited") {
        setError(body.error);
        return;
      }
      if (body.kind === "memo" || body.kind === "blocked") {
        const via =
          body.kind === "memo" && "via" in body && typeof body.via === "string" && body.via
            ? `?via=${encodeURIComponent(body.via)}`
            : "";
        router.push(`/r/${body.report_id}${via}`);
        return;
      }
      setError("The API returned an unexpected response.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The API request failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <form
      className="receipt form-receipt enter-card"
      aria-label="Write a memo"
      onSubmit={(event) => void onSubmit(event)}
    >
      <span className="perf-top" />
      <span className="perf-bottom" />
      <span className="stub-line" />
      <span className="punch t" />
      <span className="punch b" />

      <div className={`field${error ? " is-error" : ""}`}>
        <label htmlFor="query">Solana mint or ticker</label>
        <input
          className="input"
          id="query"
          name="query"
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={recordedMint}
          autoComplete="off"
          spellCheck={false}
          required
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "form-error" : empty ? "form-hint" : undefined}
        />
        {error ? (
          <p className="err-line" id="form-error" role="alert">
            <span className="glyph" aria-hidden="true">
              ✕
            </span>
            <span>{error}</span>
          </p>
        ) : empty ? (
          <p className="field-hint" id="form-hint">
            Paste a mint, or pick a recorded memo below.
          </p>
        ) : null}
      </div>

      <fieldset className="fieldset">
        <legend>Mode</legend>
        <label className="radio">
          <input
            type="radio"
            name="mode"
            value="replay"
            checked={mode === "replay"}
            onChange={() => setMode("replay")}
          />{" "}
          Replay recorded data
        </label>
        <label className="radio">
          <input
            type="radio"
            name="mode"
            value="live"
            checked={mode === "live"}
            onChange={() => setMode("live")}
          />{" "}
          Live CoinGecko run
        </label>
      </fieldset>

      {mode === "live" ? (
        <div className="field">
          <label htmlFor="passcode">Judge passcode</label>
          <input
            className="input"
            id="passcode"
            name="passcode"
            type="password"
            value={passcode}
            onChange={(event) => setPasscode(event.target.value)}
            autoComplete="off"
          />
        </div>
      ) : null}

      <button
        className="btn btn-primary"
        type="submit"
        style={{ width: "100%" }}
        disabled={busy}
        aria-busy={busy}
      >
        Write memo
      </button>

      {recorded.length > 0 ? (
        <div className="recorded">
          <span className="rlabel">{uniqueMintCount(recorded)} recorded memos</span>
          {uniqueByMint(recorded)
            .slice(0, 3)
            .map((memo) => (
              <Link key={memo.report_id} className="chip" href={`/r/${memo.report_id}`}>
                {memo.name}
              </Link>
            ))}
          <details className="see-all">
            <summary>see all</summary>
            <div className="chip-list">
              {recorded.map((memo) => (
                <Link key={memo.report_id} className="chip" href={`/r/${memo.report_id}`}>
                  {memo.name}
                </Link>
              ))}
            </div>
          </details>
          <p className="hint" style={{ margin: "12px 0 0" }}>
            <Link href="/batch">Ten recorded memos in one table</Link>
          </p>
        </div>
      ) : null}

      <ol className="how">
        <li>Paste a mint, or pick a recorded memo.</li>
        <li>
          Each of the six lines is bound to a CoinGecko field, or it reads not available
          from CoinGecko.
        </li>
        <li>The bundle hash is read back from a Solana Memo before VERIFIED.</li>
      </ol>

      {candidates.length > 0 ? (
        <div className="field" style={{ marginTop: "16px" }}>
          <p className="err-line" role="alert">
            <span className="glyph" aria-hidden="true">
              ✕
            </span>
            <span>More than one candidate. Proofline does not guess — pick one.</span>
          </p>
          <ul className="candidates">
            {candidates.map((row) => (
              <li key={`${row.symbol}-${row.name}`} className="mono">
                {row.name} ({row.symbol})
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </form>
  );
}
