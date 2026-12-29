import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { isReady } from "./health.ts";

function fixture(name: string): unknown {
  const url = new URL(`../../../contracts/examples/${name}.json`, import.meta.url);
  return JSON.parse(readFileSync(url, "utf8"));
}

test("only ready with HTTP 200 means ready", () => {
  assert.equal(isReady(200, fixture("ready")), true);
  assert.equal(isReady(200, fixture("live")), false);
  assert.equal(isReady(503, fixture("ready")), false);
  assert.equal(isReady(200, null), false);
});

test("DB and schema failures never mean ready", () => {
  for (const name of ["database", "schema_error"]) {
    assert.equal(isReady(503, fixture(name)), false);
    assert.equal(isReady(200, fixture(name)), false);
  }
});
