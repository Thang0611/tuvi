import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { parseStatus, type SystemStatus } from "./status.ts";

function fixture(name: string): unknown {
  const url = new URL(`../../../contracts/examples/${name}.json`, import.meta.url);
  return JSON.parse(readFileSync(url, "utf8"));
}

function healthy(): SystemStatus {
  const report = fixture("internal") as SystemStatus;
  report.status = "healthy";
  report.services.redis.status = "healthy";
  report.services.worker = { status: "healthy", last_success_at: "2026-12-29T07:59:59.123456Z" };
  return report;
}

test("accepts the internal report and rejects other endpoint and error bodies", () => {
  const report = fixture("internal");
  assert.deepEqual(parseStatus(report), report);
  for (const name of ["ready", "live", "database", "schema_error", "forbidden", "unauthorized"]) {
    assert.equal(parseStatus(fixture(name)), null);
  }
  for (const invalid of [null, undefined, false, 1, "healthy", [], {}]) {
    assert.equal(parseStatus(invalid), null);
  }
});

test("preserves the OpenAPI fields including a UTC timestamp with microseconds", () => {
  const report = healthy();
  for (const environment of ["local", "test", "staging"]) {
    const input = { ...report, build: { commit: "abcdef0123".repeat(4), environment } };
    assert.deepEqual(parseStatus(input), input);
  }
});

test("accepts worker startup, disabled worker, outages and schema mismatch", () => {
  const report = healthy();
  report.status = "degraded";
  for (const status of ["starting", "unknown", "degraded", "unavailable"] as const) {
    report.services.worker = { status, last_success_at: null };
    assert.deepEqual(parseStatus(report), report);
  }
  report.services.worker = healthy().services.worker;
  report.services.database = { status: "degraded", schema: "incompatible" };
  assert.deepEqual(parseStatus(report), report);
  report.services.database = { status: "unavailable", schema: "unknown" };
  assert.deepEqual(parseStatus(report), report);
});

test("rejects missing and additional properties at every level", () => {
  const report = healthy();
  const objects = [report, report.build, report.services, ...Object.values(report.services)];
  for (const object of objects) {
    Object.assign(object, { extra: "unexpected" });
    assert.equal(parseStatus(report), null);
    Reflect.deleteProperty(object, "extra");
    for (const [key, value] of Object.entries(object)) {
      Reflect.deleteProperty(object, key);
      assert.equal(parseStatus(report), null);
      Object.assign(object, { [key]: value });
    }
  }
});

test("rejects malformed builds, service shapes and enum values", () => {
  const report = healthy();
  for (const commit of ["a".repeat(39), "A".repeat(40), "a".repeat(41), [report.build.commit]]) {
    assert.equal(parseStatus({ ...report, build: { ...report.build, commit } }), null);
  }
  for (const build of [null, [], { ...report.build, environment: "production" }]) {
    assert.equal(parseStatus({ ...report, build }), null);
  }
  assert.equal(parseStatus({ ...report, status: "ok" }), null);
  for (const name of Object.keys(report.services)) {
    for (const service of [null, [], { status: "ok" }, { status: ["healthy"] }]) {
      const services = { ...report.services, [name]: service };
      assert.equal(parseStatus({ ...report, services }), null);
    }
  }
  const database = { status: "degraded", schema: "outdated" };
  assert.equal(parseStatus({ ...report, status: "degraded", services: { ...report.services, database } }), null);
});

test("checks real UTC dates in both fields and rejects future success", () => {
  const report = healthy();
  report.checked_at = "2028-02-29T00:00:00.123456Z";
  report.services.worker.last_success_at = "2028-02-29T00:00:00Z";
  assert.deepEqual(parseStatus(report), report);
  for (const invalid of [
    "2026-02-29T00:00:00Z", "2026-04-31T00:00:00Z", "2026-12-29T24:00:00Z",
    "2026-12-29T08:00:00+00:00", "2026-12-29", "invalidZ", 42,
  ]) {
    assert.equal(parseStatus({ ...report, checked_at: invalid }), null);
    const worker = { status: "healthy", last_success_at: invalid };
    assert.equal(parseStatus({ ...report, services: { ...report.services, worker } }), null);
  }
  report.services.worker.last_success_at = "2028-02-29T00:00:00.123457Z";
  assert.equal(parseStatus(report), null);
});

test("compares whole seconds and fractional seconds within the same second", () => {
  const report = healthy();
  report.services.worker.last_success_at = "2026-12-29T08:00:00.000000Z";
  assert.deepEqual(parseStatus(report), report);
  report.services.worker.last_success_at = "2026-12-29T08:00:00.000001Z";
  assert.equal(parseStatus(report), null);
});

test("rejects healthy totals with any unhealthy component", () => {
  for (const service of ["api", "database", "redis", "worker"] as const) {
    const report = healthy();
    report.services[service].status = "degraded";
    assert.equal(parseStatus(report), null);
  }
});

test("rejects inconsistent reports even when the overall status is degraded", () => {
  const report = healthy();
  report.status = "degraded";
  assert.equal(parseStatus(report), null);
  report.services.worker.status = "unknown";
  assert.equal(parseStatus(report), null);
  report.services.worker.last_success_at = null;
  for (const [name, service] of Object.entries(report.services)) {
    const services = { ...report.services, [name]: { ...service, status: "offline" } };
    assert.equal(parseStatus({ ...report, services }), null);
  }
});

test("rejects healthy services without supporting schema, probe or Redis", () => {
  const report = healthy();
  report.services.database.schema = "incompatible";
  assert.equal(parseStatus(report), null);
  report.services.database.schema = "compatible";
  report.services.worker.last_success_at = null;
  assert.equal(parseStatus(report), null);
  report.services.worker = healthy().services.worker;
  report.status = "degraded";
  report.services.redis.status = "unavailable";
  assert.equal(parseStatus(report), null);
});

test("rejects stale successful worker signals without rounding microseconds", () => {
  const report = healthy();
  for (const second of ["07:59:00.000001", "07:59:59"]) {
    report.services.worker.last_success_at = "2026-12-29T" + second + "Z";
    assert.deepEqual(parseStatus(report),report);
  }
  for (const second of ["07:59:00", "07:58:30", "07:00:00"]) {
    report.services.worker.last_success_at = "2026-12-29T" + second + "Z";
    assert.equal(parseStatus(report), null);
  }
  report.status = "degraded";
  report.services.worker.status = "degraded";
  report.services.worker.last_success_at = "2026-12-29T07:58:30Z";
  assert.equal(parseStatus(report), null);
  report.services.worker.status = "unavailable";
  assert.deepEqual(parseStatus(report),report);
});
