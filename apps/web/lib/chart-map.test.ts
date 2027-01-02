import assert from "node:assert/strict";
import test from "node:test";
import example from "../../../contracts/examples/chart.json" with {type:"json"};
import sample from "../../../contracts/examples/map.json" with {type:"json"};
import type {Chart} from "./chart.ts";
import {loadMap,palaceIds,palaceWords,type ChartMap} from "./chart-map.ts";
import {sample as sampled} from "./sample.ts";
import {placeOf} from "./year.ts";

const chart=example as unknown as Chart;
const map=sample as unknown as ChartMap;
const profile="65318b4c-9354-43ab-9b32-93c196c39a25";
const never=new AbortController().signal;
const answer=(body:unknown,status=200)=>loadMap(chart,null,never,async()=>Response.json(body,{status}));

test("the map of a guest's chart and of a saved one come from their own paths",async()=>{
  const sent:[string,RequestInit|undefined][]=[];
  const send=async(input:RequestInfo|URL,options?:RequestInit)=>{
    sent.push([String(input),options]);
    return Response.json(map);
  };
  assert.deepEqual(await loadMap(chart,null,never,send),{status:"ready",map});
  assert.deepEqual(await loadMap(chart,profile,never,send),{status:"ready",map});
  assert.deepEqual(sent.map(([path])=>path),
    [`/v1/charts/${chart.chart_version_id}/map`,`/v1/profiles/${profile}/map`]);
  for (const [,options] of sent) {
    assert.equal(options?.credentials,"same-origin");
    assert.equal(options?.cache,"no-store");
  }
});

test("every palace has a way to be read, also the one about hard times",()=>{
  assert.deepEqual(map.palaces.map(item=>item.id),[...palaceIds]);
  for (const item of map.palaces) assert.ok(item.points.length>0 && item.facts.length>0,item.id);
  assert.match(map.palaces.find(item=>item.id==="tat_ach")!.limits!,/khám chữa bệnh/);
});

test("a map of another chart or with a missing piece is refused",async()=>{
  const [first,...rest]=map.palaces;
  const patched=(patch:object)=>({...map,palaces:[{...first!,...patch},...rest]});
  for (const wrong of [null,{...map,chart_version_id:profile},{...map,rules_version:"other"},{...map,origin:"ai"},
    {...map,palaces:rest},{...map,palaces:[...map.palaces].reverse()},{...map,highlights:[...map.highlights,...map.highlights]},
    patched({coverage:"100%"}),patched({facts:[]}),patched({question:" "}),patched({limits:undefined}),
    patched({points:[{...first!.points[0]!,facts:[]}]})]) {
    assert.equal((await answer(wrong))?.status,"retry",JSON.stringify(wrong)?.slice(0,120));
  }
  assert.equal((await answer(patched({points:[]})))?.status,"ready");
});

test("it says what happened and offers another try only when it can help",async()=>{
  const failure=async(status:number,code?:string)=>{
    const result=await answer({code},status);
    assert.ok(result && result.status!=="ready");
    return result;
  };
  for (const status of [401,403,404,410]) assert.equal((await failure(status)).status,"review");
  const down=await failure(503,"MAP_UNAVAILABLE");
  assert.equal(down.status,"retry");
  assert.match(down.message,/MAP_UNAVAILABLE/);
  assert.equal((await loadMap(chart,"x",never))?.status,"review");
  assert.equal((await loadMap(chart,null,never,async()=>{throw new Error("offline");}))?.status,"retry");
  const gone=new AbortController();
  gone.abort();
  assert.equal(await loadMap(chart,null,gone.signal,async()=>{throw new Error("left");}),null);
});

test("the sample on the front page is what the map of the made-up chart says",()=>{
  const names:Record<string,string>={};
  for (const palace of chart.palaces) names[palace.id]=palace.branch;
  assert.deepEqual(sampled.palaces.map(({id})=>id),[...palaceIds]);
  for (const {id,branch,name,point,...told} of sampled.palaces) {
    const palace=map.palaces.find(item=>item.id===id)!;
    assert.equal(palace.name,name);
    assert.equal(palaceWords[id].name,name);
    assert.ok(placeOf(branch),branch);
    assert.equal(names[id],branch);
    const {title,text,example:scene,tip}=palace.points.find(item=>item.id===point)!;
    assert.deepEqual({title,text,example:scene,tip},told);
  }
  for (const id of sampled.asked) assert.ok(palaceWords[id].ask);
});
