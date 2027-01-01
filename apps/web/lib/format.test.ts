import assert from "node:assert/strict";
import {test} from "node:test";
import {day,isoDay} from "./format.ts";

test("a day typed the way people write it reaches the server as it keeps it",()=>{
  assert.equal(isoDay("22/1/2023"),"2023-01-22");
  assert.equal(isoDay(day("1991-05-17")),"1991-05-17");
  for (const other of ["An","2023-01-22","22/1","1/2/20233"]) assert.equal(isoDay(other),other);
});
