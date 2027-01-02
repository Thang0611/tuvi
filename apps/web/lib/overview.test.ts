import assert from "node:assert/strict";
import test from "node:test";
import sample from "../../../contracts/examples/overview.json" with {type:"json"};
import {isStatements,type Statement} from "./overview.ts";

const statement=sample.sections[0]!.statements[0]! as unknown as Statement;

test("FR-25 refuses a quotation with a missing piece",()=>{
  assert.ok(isStatements([statement]));
  for (const patch of [{facts:[]},{pages:[4]},{quote:" "},{expert:undefined},{expert:{verdict:"verified"}},{general:"no"},
    {partial:undefined}]) assert.equal(isStatements([{...statement,...patch}]),false,JSON.stringify(patch));
});
