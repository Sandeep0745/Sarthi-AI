// Runtime reverse proxy to the backend (BACKEND_URL is read per request, so it works with `output: standalone`).
// Streams bodies both ways, so SSE (/events) and multipart audio uploads pass through unbuffered.
import type { NextRequest } from "next/server";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const HOP = new Set(["connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade", "host", "content-length"]);

async function proxy(req: NextRequest, ctx: { params: Promise<{ path: string[] }> }) {
  const { path } = await ctx.params;
  const base = (process.env.BACKEND_URL || "http://backend:8000").replace(/\/$/, "");
  const url = `${base}/api/${path.map(encodeURIComponent).join("/")}${req.nextUrl.search}`;
  const headers = new Headers();
  req.headers.forEach((v, k) => { if (!HOP.has(k.toLowerCase())) headers.set(k, v); });
  const hasBody = !["GET", "HEAD"].includes(req.method);
  try {
    const upstream = await fetch(url, {
      method: req.method, headers, signal: req.signal, redirect: "manual",
      body: hasBody ? req.body : undefined,
      // @ts-expect-error Node fetch needs duplex for streamed request bodies
      duplex: hasBody ? "half" : undefined,
    });
    const out = new Headers();
    upstream.headers.forEach((v, k) => { if (!HOP.has(k.toLowerCase()) && k.toLowerCase() !== "content-encoding") out.set(k, v); });
    if ((upstream.headers.get("content-type") || "").includes("text/event-stream")) {
      out.set("cache-control", "no-cache, no-transform");
      out.set("x-accel-buffering", "no");
    }
    return new Response(upstream.body, { status: upstream.status, headers: out });
  } catch {
    return Response.json({ error: "backend_unreachable", detail: "The Sarthi backend did not respond." }, { status: 502 });
  }
}
export { proxy as GET, proxy as POST, proxy as PUT, proxy as PATCH, proxy as DELETE };
