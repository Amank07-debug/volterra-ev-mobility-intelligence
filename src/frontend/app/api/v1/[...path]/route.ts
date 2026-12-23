import type { NextRequest } from "next/server";

/**
 * Server-side proxy: the browser only ever talks to /api/v1/*.
 * Requests are forwarded to `${BACKEND_URL}/v1/*` with the bearer token
 * (API_TOKEN) attached on the server, so no secret reaches the client.
 */
const BACKEND_URL = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/+$/, "");
const SAFE_SEGMENT = /^[A-Za-z0-9_.-]+$/;

function buildHeaders(req: NextRequest): Headers {
  const headers = new Headers({ accept: "application/json" });
  const contentType = req.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  if (process.env.API_TOKEN) headers.set("authorization", `Bearer ${process.env.API_TOKEN}`);
  return headers;
}

async function forward(req: NextRequest, path: string[]): Promise<Response> {
  if (!path.length || !path.every((s) => SAFE_SEGMENT.test(s) && s !== "..")) {
    return Response.json({ detail: "Invalid path" }, { status: 400 });
  }
  const target = `${BACKEND_URL}/v1/${path.map(encodeURIComponent).join("/")}${req.nextUrl.search}`;
  try {
    const upstream = await fetch(target, {
      method: req.method,
      headers: buildHeaders(req),
      body: req.method === "GET" ? undefined : await req.text(),
      cache: "no-store",
      signal: AbortSignal.timeout(60_000),
    });
    const body = await upstream.text();
    return new Response(body, {
      status: upstream.status,
      headers: {
        "content-type": upstream.headers.get("content-type") ?? "application/json",
        "cache-control": "no-store",
      },
    });
  } catch (err) {
    const message = err instanceof Error ? err.message : "unknown error";
    return Response.json({ detail: `Backend unavailable: ${message}` }, { status: 502 });
  }
}

export async function GET(req: NextRequest, ctx: RouteContext<"/api/v1/[...path]">) {
  const { path } = await ctx.params;
  return forward(req, path);
}

export async function POST(req: NextRequest, ctx: RouteContext<"/api/v1/[...path]">) {
  const { path } = await ctx.params;
  return forward(req, path);
}
