"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { apiPost } from "@/lib/api";
import type { AmbiguousPayload, CreateResult } from "@/lib/types";

export function MemoForm({ recordedMint }: { recordedMint: string }) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"replay" | "live">("replay");
  const [passcode, setPasscode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<AmbiguousPayload["candidates"]>([]);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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
        router.push(`/r/${body.report_id}`);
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
    <form onSubmit={(event) => void onSubmit(event)}>
      {error ? (
        <p className="alert" role="alert">
          {error}
        </p>
      ) : null}
      <label htmlFor="query">Solana mint or ticker</label>
      <input
        id="query"
        name="query"
        type="text"
        required
        autoComplete="off"
        spellCheck={false}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder={recordedMint}
      />
      <fieldset>
        <legend>Mode</legend>
        <label>
          <input
            type="radio"
            name="mode"
            value="replay"
            checked={mode === "replay"}
            onChange={() => setMode("replay")}
          />{" "}
          Replay recorded data
        </label>
        <label>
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
        <>
          <label htmlFor="passcode">Judge passcode</label>
          <input
            id="passcode"
            name="passcode"
            type="password"
            autoComplete="off"
            value={passcode}
            onChange={(event) => setPasscode(event.target.value)}
          />
        </>
      ) : null}
      <p>
        <button type="submit" disabled={busy}>
          {busy ? "Writing memo" : "Write memo"}
        </button>
      </p>
      {candidates.length > 0 ? (
        <section aria-live="polite">
          <h2>More than one candidate</h2>
          <p>Proofline does not guess. Pick a mint and paste it.</p>
          <ul className="candidates">
            {candidates.map((row) => (
              <li key={`${row.symbol}-${row.name}`}>
                {row.name} ({row.symbol})
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </form>
  );
}
