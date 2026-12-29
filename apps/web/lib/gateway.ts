import { isReady } from "./health.ts";
import { parseStatus } from "./status.ts";

type Route = "/health/live" | "/health/ready" | "/v1/internal/status";

/** Fixed upstream. Do not forward cookies, query strings, redirects or error bodies. */
export async function relay(request: Request, path: Route, send: typeof fetch = fetch) {
  const headers = new Headers({ "Cache-Control": "no-store", "X-Request-ID": crypto.randomUUID() });
  const reply = (status: number, body: unknown) => Response.json(body, { status, headers });
  const forward = new Headers({ Accept: "application/json" });
  const auth = request.headers.get("authorization");
  if (path === "/v1/internal/status" && auth && /^Basic [a-z0-9+/=]{1,256}$/i.test(auth)) {
    forward.set("Authorization", auth);
  }
  const signal = AbortSignal.timeout(path === "/health/ready" ? 1850 : 2500);
  try {
    const response = await send("http://api:8000" + path, {
      cache: "no-store", redirect: "error", headers: forward, signal
    });
    const id = response.headers.get("x-request-id");
    if (id && /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(id)) {
      headers.set("X-Request-ID", id);
    }
    const status = response.status;
    if (path === "/v1/internal/status" && status === 401) {
      headers.set("WWW-Authenticate", 'Basic realm="tuvi-internal"');
      return reply(401, { code: "UNAUTHENTICATED" });
    }
    if (path === "/v1/internal/status" && status === 403) {
      return reply(403, { code: "FORBIDDEN" });
    }
    const data = await response.json();
    if (path === "/v1/internal/status" && status === 200) {
      const parsed = parseStatus(data);
      if (parsed) return reply(200, parsed);
    } else if (path === "/health/live" && status === 200 && data?.status === "alive") {
      return reply(200, { status: "alive" });
    } else if (path === "/health/ready") {
      if (isReady(status, data)) return reply(200, { status: "ready" });
      if (status === 503 && data?.status === "not_ready" &&
          ["DEPENDENCY_UNAVAILABLE", "SCHEMA_NOT_READY"].includes(data.code)) {
        headers.set("Retry-After", "5");
        return reply(503, { status: "not_ready", code: data.code });
      }
    }
  } catch (error) {
    if (path === "/health/ready") {
      headers.set("Retry-After", "5");
      return reply(503, { status: "not_ready", code: "DEPENDENCY_UNAVAILABLE" });
    }
    if (signal.aborted || (error instanceof DOMException && error.name === "TimeoutError")) {
      return reply(504, { code: "GATEWAY_TIMEOUT" });
    }
  }
  return reply(502, { code: "BAD_GATEWAY" });
}
