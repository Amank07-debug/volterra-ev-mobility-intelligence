const BACKEND_URL = (process.env.BACKEND_URL ?? "http://localhost:8000").replace(/\/+$/, "");

/** Liveness for the frontend container plus a pass-through of the backend health check. */
export async function GET() {
  try {
    const res = await fetch(`${BACKEND_URL}/v1/health`, { cache: "no-store", signal: AbortSignal.timeout(5_000) });
    const backend: unknown = await res.json();
    return Response.json({ status: "ok", frontend: "up", backend }, { status: res.ok ? 200 : 503 });
  } catch {
    return Response.json({ status: "degraded", frontend: "up", backend: null }, { status: 503 });
  }
}
