const DEFAULT_ORIGIN = "http://127.0.0.1:8000";
const FETCH_MS = 20_000;

export function apiOrigin(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL;
  if (raw) {
    return raw.replace(/\/$/, "");
  }
  if (process.env.VERCEL) {
    throw new Error("NEXT_PUBLIC_API_URL is required on Vercel.");
  }
  return DEFAULT_ORIGIN;
}

export function apiHref(path: string): string {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${apiOrigin()}${path.startsWith("/") ? path : `/${path}`}`;
}

async function readJson<T>(response: Response): Promise<T> {
  const text = await response.text();
  try {
    return JSON.parse(text) as T;
  } catch {
    throw new Error("The API did not return JSON.");
  }
}

function timedOut(err: unknown): boolean {
  return err instanceof Error && (err.name === "TimeoutError" || err.name === "AbortError");
}

async function send<T>(
  path: string,
  init: RequestInit,
  timeoutMs: number = FETCH_MS,
): Promise<{ status: number; body: T }> {
  let response: Response;
  try {
    response = await fetch(apiHref(path), {
      ...init,
      cache: "no-store",
      credentials: "include",
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (err) {
    if (timedOut(err)) {
      throw new Error(`The API at ${apiOrigin()} timed out.`);
    }
    throw new Error(
      `Cannot reach the API at ${apiOrigin()}. Start FastAPI on port 8000, or set NEXT_PUBLIC_API_URL.`,
    );
  }
  const body = await readJson<T>(response);
  return { status: response.status, body };
}

export async function apiGet<T>(path: string): Promise<{ status: number; body: T }> {
  return send<T>(path, { headers: { Accept: "application/json" } });
}

export async function apiPost<T>(
  path: string,
  payload: Record<string, string>,
  timeoutMs: number = FETCH_MS,
): Promise<{ status: number; body: T }> {
  return send<T>(
    path,
    {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    },
    timeoutMs,
  );
}
