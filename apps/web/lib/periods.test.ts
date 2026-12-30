import assert from "node:assert/strict";
import test from "node:test";
import example from "../../../contracts/examples/chart.json" with {type:"json"};
import type {Chart} from "./chart.ts";
import {periodRequest, presentPeriod, readPeriod} from "./periods.ts";

const chart=example as Chart;
const facts=Object.freeze({
  chart_version_id:chart.chart_version_id, year:2028, age:6,
  period_id:"fixture-s04-v1-2028", version:"fixture-s04-v1", is_example:true, direction:"forward",
  major:{palace_id:"menh",start_age:2,end_age:11},
  minor:{palace_id:"dien_trach"},
  stars:[{palace_id:"phuc_duc",name:"Lưu Thái Tuế",kind:"transit",brightness:"Bình"}],
} as const);

test("FR-15 checks IDs, year, fixture version and palace references before display",()=>{
  assert.deepEqual(readPeriod(facts,chart,2028),facts);
  for (const patch of [
    {chart_version_id:crypto.randomUUID()}, {year:2027}, {version:"old"}, {is_example:false},
    {period_id:"fixture-s04-v1-2027"}, {age:0}, {direction:"other"},
    {major:{...facts.major,end_age:1}}, {minor:{palace_id:"missing"}}, {birth:"extra"},
    {stars:[null]}, {stars:[{...facts.stars[0],kind:"major"}]},
    {stars:[{...facts.stars[0],palace_id:"missing"}]},
  ]) assert.equal(readPeriod({...facts,...patch},chart,2028),null);
});

test("FR-15 keeps base stars and references intact and toggles layers independently",()=>{
  const base=structuredClone(chart);
  const period=readPeriod(facts,chart,2028);
  assert.ok(period);
  const layers={major:true,minor:true,transit:true};
  const present=presentPeriod(chart,period,layers);
  assert.equal(present.chart.target_year,2028);
  assert.equal(present.chart.chart_version_id,chart.chart_version_id);
  assert.equal(present.chart.heaven.age,6);
  assert.deepEqual(present.chart.palaces.flatMap(p=>p.stars.filter(s=>s.kind==="transit")),
    [{name:"Lưu Thái Tuế",kind:"transit",brightness:"Bình"}]);
  for (const [index,palace] of present.chart.palaces.entries()) {
    const original=chart.palaces[index]!;
    assert.deepEqual(palace.trine,original.trine);
    assert.equal(palace.opposite,original.opposite);
    assert.deepEqual(palace.stars.filter(s=>s.kind!=="transit"),original.stars.filter(s=>s.kind!=="transit"));
  }
  assert.match(present.annotations.menh![0]!,/Đại vận/);
  assert.match(present.annotations.dien_trach![0]!,/Tiểu hạn/);
  assert.deepEqual(presentPeriod(chart,period,{...layers,minor:false}).annotations,
    {menh:present.annotations.menh});
  assert.deepEqual(presentPeriod(chart,period,{...layers,major:false}).annotations,
    {dien_trach:present.annotations.dien_trach});
  assert.ok(presentPeriod(chart,period,{...layers,transit:false}).chart.palaces.every(p=>
    p.stars.every(s=>s.kind!=="transit")));
  assert.deepEqual(chart,base);
});

test("FR-15 ignores stale responses and uses only the year query in a session-bound read",async()=>{
  const calls:Request[]=[];
  const first=Promise.withResolvers<Response>();
  const request=periodRequest(chart,async(path,init)=>{
    calls.push(new Request("https://test.invalid"+path,init));
    return calls.length===1?first.promise:Response.json(facts);
  });
  const late=request.load(2026);
  const current=await request.load(2028);
  assert.equal(current?.status,"ready");
  first.resolve(Response.json({code:"PRIVATE"},{status:503}));
  assert.equal(await late,null);
  assert.ok(calls[0]?.signal.aborted);
  assert.deepEqual(calls.map(call=>new URL(call.url).pathname+new URL(call.url).search),
    [2026,2028].map(year=>`/v1/charts/${chart.chart_version_id}/periods?year=${year}`));
  for (const call of calls) {
    assert.equal(call.method,"GET");
    assert.equal(call.credentials,"same-origin");
    assert.equal(call.cache,"no-store");
    assert.equal(call.redirect,"error");
    assert.equal(call.referrerPolicy,"no-referrer");
  }
});

test("FR-15 ignores aborted replies and gives safe retry or review messages",async()=>{
  const hold=Promise.withResolvers<Response>();
  const request=periodRequest(chart,async()=>hold.promise);
  const pending=request.load(2028);
  request.cancel();
  hold.resolve(Response.json(facts));
  assert.equal(await pending,null);
  for (const status of [403,404,410,422,503]) {
    const loader=periodRequest(chart,async()=>Response.json({message:"PRIVATE"},{status}));
    const result=await loader.load(2028);
    assert.equal(result?.status,status===503?"retry":"review");
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE/);
  }
});
