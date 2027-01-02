import assert from "node:assert/strict";
import test from "node:test";
import example from "../../../contracts/examples/chart.json" with {type:"json"};
import sample from "../../../contracts/examples/period.json" with {type:"json"};
import type {Chart} from "./chart.ts";
import {periodRange, periodRequest, presentPeriod, readPeriod, type Period} from "./periods.ts";

const chart=example as unknown as Chart;
const facts=sample as unknown as Period;
// The same layer for another year of the same chart.
const year=(value:number,age:number,major=facts.major)=>({...facts,year:value,age,major,reading:{...facts.reading,year:value},
  period_id:`${facts.version}-${value}`});

test("FR-15 reads the contract example and checks IDs, year, version and palace references",()=>{
  assert.deepEqual(readPeriod(facts,chart,2027),facts);
  assert.equal(facts.version,chart.rules_version);
  const {hoa,...withoutHoa}=facts;
  for (const patch of [
    {chart_version_id:crypto.randomUUID()}, {year:2028}, {version:"old"}, {version:"fixture-s04-v1"},
    {period_id:`${facts.version}-2028`}, {period_id:"2027"}, {is_example:"no"}, {age:0}, {age:121}, {age:5.5},
    {direction:"other"}, {can_chi:" "}, {can_chi:null},
    {major:{...facts.major,end_age:4}}, {major:{...facts.major,start_age:6}}, {major:{...facts.major,palace_id:"missing"}},
    {major:{...facts.major,start_age:0}}, {major:{...facts.major,end_age:"13"}},
    {major:{...facts.major,extra:1}}, {minor:{palace_id:"missing"}}, {minor:{}}, {birth:"extra"},
    {stars:[null]}, {stars:[{...facts.stars[0],kind:"major"}]}, {stars:[{...facts.stars[0],palace_id:"missing"}]},
    {stars:[{...facts.stars[0],brightness:5}]}, {stars:[{...facts.stars[0],name:""}]},
    {stars:[{...facts.stars[0],hoa:"Lộc"}]}, {stars:"none"},
    {hoa:hoa.slice(1)}, {hoa:[...hoa,hoa[0]]}, {hoa:hoa.map((h,i)=>i?h:{...h,type:"Phúc"})},
    {hoa:hoa.map((h,i)=>i?h:{...h,palace_id:"missing"})}, {hoa:hoa.map((h,i)=>i?h:{...h,star:" "})}, {hoa:null},
  ]) assert.equal(readPeriod({...facts,...patch},chart,2027),null,JSON.stringify(patch).slice(0,80));
  assert.equal(readPeriod(withoutHoa,chart,2027),null);
  for (const patch of [{year:2028},{palaces:facts.reading.palaces.slice(1)},{points:[{}]},{headline:null},
    {palaces:facts.reading.palaces.map((one,i)=>i?one:{...one,id:"missing"})},{months:[{month:1}]}])
    assert.equal(readPeriod({...facts,reading:{...facts.reading,...patch}},chart,2027),null,Object.keys(patch)[0]);
  assert.equal(readPeriod(facts,chart,2028),null);
  assert.equal(readPeriod(null,chart,2027),null);
  // A layer computed under other rules does not belong to this chart.
  assert.equal(readPeriod(facts,{...chart,rules_version:"next-rules"},2027),null);
  // Transit stars carry no brightness today. A named one would still be shown.
  assert.ok(readPeriod({...facts,stars:[{...facts.stars[0],brightness:"Miếu"}]},chart,2027));
});

test("FR-15 accepts every year of the chart's life and nothing outside it",()=>{
  assert.deepEqual(periodRange(chart),{min:2023,max:2100});
  const older={...chart,basis:{...chart.basis,lunar_year:1950}};
  assert.deepEqual(periodRange(older),{min:1950,max:2069});
  assert.deepEqual(periodRange({...chart,basis:{...chart.basis,lunar_year:1900}}),{min:1900,max:2019});
  const palace=(age:number)=>{
    const p=chart.palaces.find(p=>p.major_period.start_age<=age && age<=p.major_period.end_age)!;
    return {palace_id:p.id,...p.major_period};
  };
  for (const [value,age] of [[2026,4],[2028,6],[2050,28],[2100,78]] as const) {
    const layer=year(value,age,palace(age));
    assert.deepEqual(readPeriod(layer,chart,value),layer);
  }
  // Before the first ten-year period the API names Mệnh from age one.
  const early=year(2023,1,{palace_id:"menh",start_age:1,end_age:3});
  assert.deepEqual(readPeriod(early,chart,2023),early);
  for (const layer of [year(2022,1,early.major),year(1899,1,early.major),year(2101,79,palace(79))])
    assert.equal(readPeriod(layer,chart,layer.year),null);
  // The last period of this chart runs from 114 to 123. Age 120 is the last year served.
  assert.deepEqual(palace(120),{palace_id:"huynh_de",start_age:114,end_age:123});
  assert.equal(readPeriod(year(2070,120,palace(120)),older,2070),null);
  assert.ok(readPeriod(year(2069,120,palace(120)),older,2069));
});

test("FR-15 keeps natal stars and references intact and toggles layers independently",()=>{
  const base=structuredClone(chart);
  const period=readPeriod(year(2028,6),chart,2028);
  assert.ok(period);
  const layers={major:true,minor:true,transit:true};
  const present=presentPeriod(chart,period,layers);
  assert.equal(present.chart.target_year,2028);
  assert.equal(present.chart.chart_version_id,chart.chart_version_id);
  assert.equal(present.chart.heaven.age,6);
  // The natal palaces are passed through untouched: the layers sit beside them.
  assert.equal(present.chart.palaces,chart.palaces);
  assert.equal(Object.values(present.transit).flat().length,period.stars.length);
  for (const p of chart.palaces) {
    assert.deepEqual(present.transit[p.id]??[],period.stars.filter(s=>s.palace_id===p.id));
    assert.deepEqual(present.hoa[p.id]??[],period.hoa.filter(h=>h.palace_id===p.id));
  }
  assert.deepEqual(present.year,{can_chi:period.can_chi,hoa:period.hoa});
  assert.match(present.annotations.menh![0]!,/Đại vận 4–13 tuổi · Chiều thuận/);
  assert.match(present.annotations.tai_bach![0]!,/Tiểu hạn/);
  assert.deepEqual(presentPeriod(chart,period,{...layers,minor:false}).annotations,
    {menh:present.annotations.menh});
  assert.deepEqual(presentPeriod(chart,period,{...layers,major:false}).annotations,
    {tai_bach:present.annotations.tai_bach});
  const plain=presentPeriod(chart,period,{...layers,transit:false});
  assert.deepEqual([plain.transit,plain.hoa,plain.year],[{},{},{can_chi:period.can_chi,hoa:[]}]);
  assert.match(presentPeriod(chart,{...period,direction:"reverse"},layers).annotations.menh![0]!,/Chiều nghịch/);
  // Without a loaded layer the chart keeps its own year and age.
  const natal=presentPeriod(chart,null,layers);
  assert.deepEqual([natal.annotations,natal.transit,natal.hoa,natal.year],[{},{},{},null]);
  assert.equal(natal.chart.target_year,chart.target_year);
  assert.equal(natal.chart.heaven.age,chart.heaven.age);
  assert.deepEqual(chart,base);
});

test("FR-15 ignores stale responses and uses only the year query in a session-bound read",async()=>{
  const calls:Request[]=[];
  const first=Promise.withResolvers<Response>();
  const request=periodRequest(chart,async(path,init)=>{
    calls.push(new Request("https://test.invalid"+path,init));
    return calls.length===1?first.promise:Response.json(year(2028,6));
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
  hold.resolve(Response.json(year(2028,6)));
  assert.equal(await pending,null);
  for (const status of [403,404,410,422,503]) {
    const loader=periodRequest(chart,async()=>Response.json({code:"CHART_UNAVAILABLE",message:"PRIVATE"},{status}));
    const result=await loader.load(2028);
    assert.equal(result?.status,status===503?"retry":"review");
    assert.doesNotMatch(JSON.stringify(result),/PRIVATE/);
    assert.match(JSON.stringify(result),new RegExp(`mã ${status} CHART_UNAVAILABLE`));
  }
  const outside=await periodRequest(chart,async()=>
    Response.json({code:"YEAR_OUT_OF_RANGE",field:"body",message:"PRIVATE"},{status:422})).load(2022);
  assert.equal(outside?.status,"review");
  assert.match(JSON.stringify(outside),/ngoài phạm vi.*YEAR_OUT_OF_RANGE/);
  assert.doesNotMatch(JSON.stringify(outside),/PRIVATE/);
  // A reply for another year, or one that breaks the contract, is not shown.
  for (const reply of [year(2027,5),{...year(2028,6),hoa:[]},"text"]) {
    const result=await periodRequest(chart,async()=>Response.json(reply)).load(2028);
    assert.equal(result?.status,"retry");
  }
});
