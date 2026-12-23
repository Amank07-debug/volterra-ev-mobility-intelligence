import type { AnalystAnswer, Envelope } from "./types";

export type QueryValue = string | number | boolean | null | undefined;
export type Query = Record<string, QueryValue>;

/** Base path of the same-origin proxy (app/api/v1/[...path]/route.ts). */
export const API_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function buildUrl(path: string, query?: Query): string {
  const qs = new URLSearchParams();
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
  }
  const s = qs.toString();
  return `${API_BASE}${path.startsWith("/") ? path : `/${path}`}${s ? `?${s}` : ""}`;
}

async function parse<T, M = Record<string, unknown>>(res: Response): Promise<Envelope<T, M>> {
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body: unknown = await res.json();
      if (body && typeof body === "object" && "detail" in body) {
        const d = (body as { detail: unknown }).detail;
        detail = typeof d === "string" ? d : JSON.stringify(d);
      }
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(detail || `Request failed (${res.status})`, res.status);
  }
  return (await res.json()) as Envelope<T, M>;
}

export async function apiGet<T, M = Record<string, unknown>>(url: string): Promise<Envelope<T, M>> {
  return parse<T, M>(await fetch(url, { headers: { accept: "application/json" } }));
}

export async function askAnalyst(
  question: string,
  context?: { start_date?: string; end_date?: string },
): Promise<AnalystAnswer> {
  const res = await fetch(`${API_BASE}/ai-analyst/query`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ question, context: context ?? null }),
  });
  return (await parse<AnalystAnswer>(res)).data;
}
