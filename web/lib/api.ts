const DEFAULT_ORIGIN = "http://127.0.0.1:8000";

export function apiOrigin(): string {
  const raw = process.env.NEXT_PUBLIC_API_URL ?? DEFAULT_ORIGIN;
  return raw.replace(/\/$/, "");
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

export async function apiGet<T>(path: string): Promise<{ status: number; body: T }> {
  let response: Response;
  try {
    response = await fetch(apiHref(path), {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });
  } catch {
    throw new Error(
      `Cannot reach the API at ${apiOrigin()}. Start FastAPI on port 8000, or set NEXT_PUBLIC_API_URL.`,
    );
  }
  const body = await readJson<T>(response);
  return { status: response.status, body };
}

export async function apiPost<T>(
  path: string,
  payload: Record<string, string>,
): Promise<{ status: number; body: T }> {
  let response: Response;
  try {
    response = await fetch(apiHref(path), {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
  } catch {
    throw new Error(
      `Cannot reach the API at ${apiOrigin()}. Start FastAPI on port 8000, or set NEXT_PUBLIC_API_URL.`,
    );
  }
  const body = await readJson<T>(response);
  return { status: response.status, body };
}
