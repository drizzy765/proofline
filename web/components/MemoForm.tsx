"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { apiPost } from "@/lib/api";
import { displayTitle } from "@/lib/format";
import type { Candidate, CreateResult, RecordedGroup } from "@/lib/types";

const VISIBLE_CANDIDATES = 8;

export function MemoForm({
  recordedMint,
  recordedGroups,
  recordedCount,
  liveFree,
}: {
  recordedMint: string;
  recordedGroups: RecordedGroup[];
  recordedCount: number;
  liveFree: string[];
}) {
  const router = useRouter();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"replay" | "live">("replay");
  const [passcode, setPasscode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [recordedTotal, setRecordedTotal] = useState(recordedCount);
  const [pick, setPick] = useState<Candidate | null>(null);
  const [showAll, setShowAll] = useState(false);
  const [busy, setBusy] = useState(false);
  const empty = query.trim() === "";
  const liveAllowed = liveFree.includes(query.trim().toLowerCase());
  const needsPasscode = mode === "live" && !liveAllowed;
  const visibleCandidates = showAll
    ? candidates
    : candidates.slice(0, VISIBLE_CANDIDATES);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (empty) {
      return;
    }
    setBusy(true);
    setError(null);
    setCandidates([]);
    setPick(null);
    setShowAll(false);
    try {
      const payload: Record<string, string> = { query, mode };
      if (needsPasscode) {
        payload.passcode = passcode;
      }
      const { status, body } = await apiPost<CreateResult>(
        "/api/reports",
        payload,
        mode === "live" ? 60_000 : undefined,
      );
      if (status === 409 && body.kind === "ambiguous") {
        setCandidates(body.candidates);
        setRecordedTotal(body.recorded_count);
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

  function pickCandidate(row: Candidate) {
    if (row.report_id) {
      router.push(`/r/${row.report_id}`);
      return;
    }
    setPick(row);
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

      {candidates.length > 0 ? (
        <div className="field candidate-block">
          <p className="err-line" role="alert">
            <span className="glyph" aria-hidden="true">
              ✕
            </span>
            <span>More than one candidate. Proofline does not guess — pick one.</span>
          </p>
          <div className="candidate-scroll">
            <ul className="candidates" aria-label="Ticker candidates">
              {visibleCandidates.map((row, index) => (
                <li key={`${row.coin_id ?? row.symbol}-${index}`}>
                  <button
                    type="button"
                    className="candidate"
                    aria-label={`${row.name} (${row.symbol})`}
                    onClick={() => pickCandidate(row)}
                  >
                    <span className="candidate-name">{row.name}</span>{" "}
                    <span className="candidate-sym mono">({row.symbol})</span>
                    {row.recorded ? (
                      <span className="candidate-read">recorded</span>
                    ) : null}
                  </button>
                </li>
              ))}
            </ul>
          </div>
          {candidates.length > VISIBLE_CANDIDATES ? (
            <button
              type="button"
              className="link-btn"
              aria-expanded={showAll}
              onClick={() => setShowAll((value) => !value)}
            >
              {showAll ? "Show first 8" : `show all ${candidates.length}`}
            </button>
          ) : null}
          {pick ? (
            <p className="candidate-result" role="status">
              <strong>
                {pick.name} ({pick.symbol})
              </strong>{" "}
              — not recorded. Replay has {recordedTotal} memos.{" "}
              <Link href="/batch">See the recorded list</Link>.
            </p>
          ) : null}
        </div>
      ) : null}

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

      {needsPasscode ? (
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
      ) : mode === "live" ? (
        <p className="field-hint">
          Recorded token — the live CoinGecko run needs no passcode.
        </p>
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

      {recordedGroups.length > 0 ? (
        <div className="recorded">
          <span className="rlabel">{recordedGroups.length} recorded memos</span>
          {recordedGroups.slice(0, 3).map((group) => (
            <Link key={group.mint} className="chip" href={group.share_path}>
              {displayTitle(group.name, group.symbol)}
            </Link>
          ))}
          <details className="see-all">
            <summary>see all</summary>
            <div className="see-all-list">
              {recordedGroups.map((group) => {
                const first = group.reads[0];
                return (
                  <div className="recorded-row" key={group.mint}>
                    <Link className="recorded-name" href={group.share_path}>
                      {displayTitle(group.name, group.symbol)}
                    </Link>
                    <span className="recorded-age mono">
                      {first?.age || first?.recorded_at_text || ""}
                    </span>
                    {group.read_count > 1 ? (
                      <details className="reads">
                        <summary>{group.read_count} reads</summary>
                        <ul>
                          {group.reads.map((read) => (
                            <li key={read.report_id}>
                              <Link href={read.share_path}>
                                {read.recorded_at_text || read.created_at || read.name}
                              </Link>
                            </li>
                          ))}
                        </ul>
                      </details>
                    ) : null}
                  </div>
                );
              })}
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
    </form>
  );
}
