import assert from "node:assert/strict";
import test from "node:test";
import {isFinal,nextPause,retryText} from "./waiting.ts";

test("S07 asks a busy server less and less often, but never stops asking", () => {
  for (const asked of [0,10,20]) assert.equal(nextPause(2000,asked,0),2000);
  assert.ok(nextPause(2000,30,0)>nextPause(2000,29,0));
  assert.equal(nextPause(2000,0,1),4000);
  for (const [asked,missed] of [[500,0],[0,500],[500,500]] as const) assert.equal(nextPause(2000,asked,missed),30000);
  // Half an hour of waiting, after which the server ends the job itself, takes well under two hundred questions.
  let waited=0,asked=0;
  while (waited<30*60*1000) waited+=nextPause(1500,asked++,0);
  assert.ok(asked<200,String(asked));
});

test("S07 blames the connection only when there is none", () => {
  assert.match(retryText(0),/^Mất kết nối/);
  for (const status of [429,500,502,503]) assert.doesNotMatch(retryText(status),/kết nối/);
  assert.deepEqual([402,403,404].map(isFinal),[true,true,true]);
  assert.deepEqual([0,401,409,503].map(isFinal),[false,false,false,false]);
});
