import assert from "node:assert/strict";
import test from "node:test";
import { basicHeader } from "./signin.ts";

test("Basic Auth allows exactly 192 bytes and focuses password for excess", () => {
  for (const value of ["a".repeat(186), "ử".repeat(62)]) {
    const result = basicHeader("admin", value);
    assert.deepEqual(result, { header: "Basic " + Buffer.from("admin:" + value).toString("base64") });
    const rejected = basicHeader("admin", value + "a");
    assert.equal("field" in rejected && rejected.field, "password");
    assert.ok("message" in rejected && rejected.message.includes("186 byte"));
  }
});

test("missing or invalid username is highlighted before the password", () => {
  for (const value of ["", "admin:other", "ử".repeat(64)]) {
    const result = basicHeader(value, "test");
    assert.equal("field" in result && result.field, "account");
  }
  const missing = basicHeader("admin", "");
  assert.equal("field" in missing && missing.field, "password");
});
