import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { relay } from "./gateway.ts";

const rid = crypto.randomUUID();
const auth = "Basic " + Buffer.from("admin:" + crypto.randomUUID()).toString("base64");
const request = new Request("http://localhost/?untrusted=1", {
  headers: { authorization: auth, cookie: "private", "x-forwarded-host": "other.invalid" }
});
const fixture = (file: string) =>
  JSON.parse(readFileSync(new URL(`../../../contracts/examples/${file}.json`, import.meta.url), "utf8"));
function upstream(status: number, payload: unknown) {
  return Response.json(payload, {status, headers: {
    "X-Request-ID": rid, "Set-Cookie": "private", "Location": "https://other.invalid"
  }});
}

for (const [path, status, file] of [
  ["/health/live",200,"live"], ["/health/ready",200,"ready"],
  ["/health/ready",503,"database"], ["/health/ready",503,"schema_error"],
  ["/v1/internal/status",200,"internal"], ["/v1/internal/status",401,"unauthorized"],
  ["/v1/internal/status",403,"forbidden"]
] as const) {
  test(`gateway ${file} preserves contract and isolates credentials`, async () => {
    let target, options: RequestInit | undefined;
    const response = await relay(request,path,async (url, init) => {
      target = String(url);
      options = init;
      return upstream(status,fixture(file));
    });
    assert.equal(target, "http://api:8000" + path);
    assert.equal(options?.redirect,"error");
    assert.equal(options?.cache,"no-store");
    assert.ok(options?.signal);
    const headers = new Headers(options?.headers);
    assert.equal(headers.get("authorization"),path.startsWith("/v1") ? auth : null);
    assert.equal(headers.get("cookie"),null);
    assert.equal(headers.get("x-forwarded-host"),null);
    assert.equal(response.status,status);
    assert.deepEqual(await response.json(),fixture(file));
    assert.equal(response.headers.get("cache-control"),"no-store");
    assert.equal(response.headers.get("x-request-id"),rid);
    assert.equal(response.headers.get("set-cookie"),null);
    assert.equal(response.headers.get("location"),null);
    if(status===401) assert.equal(response.headers.get("www-authenticate"),'Basic realm="tuvi-internal"');
    if(status===503) assert.equal(response.headers.get("retry-after"),"5");
  });
}
test("upstream failures and malformed success fail closed without details", async () => {
  for(const send of [
    async () => {throw new Error("private");},
    async () => upstream(200,{...fixture("internal"),secret:"private"}),
    async () => upstream(500,{message:"private"}),
    async () => new Response("private",{status:200}),
  ]) {
    const out = await relay(request,"/v1/internal/status",send);
    assert.equal(out.status,502);
    assert.equal(out.headers.get("cache-control"),"no-store");
    assert.doesNotMatch(await out.text(),/private|redis|api:8000/i);
  }
});

test("timeout becomes a private 504", async () => {
  const out = await relay(request, "/v1/internal/status", async () => {
    throw new DOMException("private", "TimeoutError");
  });
  assert.equal(out.status, 504);
  assert.deepEqual(await out.json(), {code: "GATEWAY_TIMEOUT"});
});

test("readiness enforces its end-to-end deadline and retry contract", async () => {
  const before = performance.now();
  const out = await relay(request,"/health/ready", async (_, options) => {
    const signal = options?.signal;
    if (!signal) throw new Error("missing deadline");
    return new Promise((_, reject) => {
      const timer = setTimeout(()=>reject(new Error("hung")),3000);
      signal.addEventListener("abort",()=>{clearTimeout(timer); reject(signal.reason)});
    });
  });
  assert.equal(out.status,503);
  assert.ok(performance.now()-before < 2000);
  assert.equal(out.headers.get("retry-after"),"5");
  assert.deepEqual(await out.json(),fixture("database"));
});
