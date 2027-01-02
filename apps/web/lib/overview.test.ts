import assert from "node:assert/strict";
import test from "node:test";
import sample from "../../../contracts/examples/overview.json" with {type:"json"};
import {exceptCut,groupStatements,isCut,isStatements,oppositeText,type Statement} from "./overview.ts";

const statement=sample.sections[0]!.statements[0]! as unknown as Statement;

test("FR-25 refuses a quotation with a missing piece",()=>{
  assert.ok(isStatements([statement]));
  for (const patch of [{facts:[]},{pages:[4]},{quote:" "},{expert:undefined},{expert:{verdict:"verified"}},{general:"no"},
    {partial:undefined}]) assert.equal(isStatements([{...statement,...patch}]),false,JSON.stringify(patch));
});

test("FR-25 groups statements by what they are about, in the order received",()=>{
  const item=(id:string,about:string|null):Statement=>({...statement,id,about});
  const list=[item("a","Tử Vi"),item("b","Tử Vi"),item("c","Hóa Lộc"),item("d",null),item("e",null)];
  assert.deepEqual(groupStatements(list).map(group=>[group.about,group.items.map(i=>i.id)]),
    [["Tử Vi",["a","b"]],["Hóa Lộc",["c"]],[null,["d","e"]]]);
  assert.deepEqual(groupStatements([]),[]);
});

test("FR-25 never hides that another sentence says the opposite",()=>{
  const list=[{...statement,id:"a",opposed:["b"]},{...statement,id:"b",opposed:["a","x"]},{...statement,id:"c",opposed:["x"]}];
  assert.equal(oppositeText({...statement,opposed:[]},list),null);
  assert.match(oppositeText(list[0]!,list)!,/cùng mục/);
  assert.match(oppositeText(list[1]!,list)!,/cùng mục.*không hiện/);
  assert.match(oppositeText(list[2]!,list)!,/không hiện/);
  assert.doesNotMatch(oppositeText(list[2]!,list)!,/cùng mục/);
});

test("FR-25 tells a shortened quotation from a whole one",()=>{
  assert.equal(isCut([]),false);
  assert.equal(isCut([statement,{quote:"Người (nam) thường được giúp…"}]),false);
  assert.equal(isCut([statement,{quote:"Tử Vi ở đây (…) thì được quý nhân giúp."}]),true);
  assert.equal(exceptCut([statement]),"");
  assert.equal(exceptCut([statement,{quote:"Hay được giúp đỡ. (…)"}]),", trừ chỗ có dấu (…)");
});
