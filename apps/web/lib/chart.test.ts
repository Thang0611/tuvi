import assert from "node:assert/strict";
import test from "node:test";
import {readFileSync} from "node:fs";
import {createElement} from "react";
import {renderToStaticMarkup} from "react-dom/server";
import {ChartBoard} from "./chart-board.tsx";
import {chartRequest,readChart,type Chart} from "./chart.ts";
import {readPreview} from "./preview.ts";

function fixture(name:string):unknown {
  return JSON.parse(readFileSync(new URL(`../../../contracts/examples/${name}.json`,import.meta.url),"utf8"));
}
const example=readPreview(fixture("preview-fixture"));
assert.ok(example?.can_create);
const preview=example;
const facts=fixture("chart") as Chart;
const version=facts.chart_version_id;
const palaces=facts.palaces;

test("FR-13 preserves all example facts tied to the confirmed version, calendar and year",()=>{
  assert.deepEqual(readChart(facts,version,preview,2027),facts);
  for (const patch of [{chart_version_id:crypto.randomUUID()},{is_example:false},{calendar_version:"old"},
    {rules_version:"old"},{target_year:2028},{heaven:{...facts.heaven,cuc:" "}},{heaven:null},
    {palaces:palaces.slice(1)}])
    assert.equal(readChart({...facts,...patch},version,preview,2027),null);
});

test("FR-13/14 refuses incomplete or ambiguous palace, star and relation data",()=>{
  for (const patch of [{id:"phu_mau"},{name:" Phụ Mẫu "},{branch:"Sửu"},{body:true},{markers:null},
    {stars:[]},{stars:[null]},{stars:[{name:"x",kind:"unknown"}]},{opposite:"missing"},
    {trine:["quan_loc","quan_loc"]},{opposite:"menh"},{trine:["quan_loc","thien_di"]},
    {trine:["quan_loc","tu_tuc"]}]) {
    const broken=[{...palaces[0],...patch},...palaces.slice(1)];
    assert.equal(readChart({...facts,palaces:broken},version,preview,2027),null);
  }
});

const self="/v1/charts/"+version;
const created=()=>Response.json(fixture("chart-created"),{status:201});
test("FR-13 deduplicates creation and reuses the key after a lost response, then retries only GET",async()=>{
  const calls:Request[]=[];
  const send:typeof fetch=async(path,init)=>{
    calls.push(new Request("https://test.invalid"+path,init));
    if (calls.length===1) throw Error("lost");
    if (calls.length===2) return created();
    if (calls.length===3) return Response.json({code:"CHART_UNAVAILABLE"},{status:503});
    return Response.json(facts);
  };
  const request=chartRequest(preview,2027,send);
  const first=request.open();
  assert.equal(request.open(),first);
  assert.equal((await first)?.status,"retry");
  assert.equal((await request.open())?.status,"retry");
  assert.deepEqual(await request.open(),{status:"ready",chart:facts});
  assert.deepEqual(calls.map(c=>[c.method,c.url.slice("https://test.invalid".length)]),
    [["POST","/v1/charts"],["POST","/v1/charts"],["GET",self],["GET",self]]);
  const key=calls[0]!.headers.get("Idempotency-Key");
  assert.match(key??"",/^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/);
  for (const call of calls) {
    assert.equal(call.credentials,"same-origin");
    assert.equal(call.cache,"no-store");
    assert.equal(call.redirect,"error");
    assert.equal(call.referrerPolicy,"no-referrer");
    if (call.method==="POST") {
      assert.equal(call.headers.get("Idempotency-Key"),key);
      assert.equal(call.headers.get("X-Tuvi-Preview"),"1");
      assert.deepEqual(await call.json(),{preview_id:preview.preview_id,expected_rules_version:"fixture-s03-v1",confirmed:true});
    }
  }
});

test("FR-13 stops on changed rules, expired drafts and denied requests, never follows untrusted links",async()=>{
  for (const status of [403,404,409,410,422]) {
    const send=async()=>Response.json({code:"RULES_CHANGED",message:"private"},{status});
    const result=await chartRequest(preview,2027,send).open();
    assert.equal(result?.status,"review");
    assert.doesNotMatch(JSON.stringify(result),/private/);
  }
  let calls=0;
  const unsafe=async()=>{
    calls++;
    return Response.json({chart_version_id:version,status:"ready",links:{self:"https://test.invalid/"}},{status:201});
  };
  assert.equal((await chartRequest(preview,2027,unsafe).open())?.status,"retry");
  assert.equal(calls,1);
});

test("FR-13 ignores late POST and GET results when editing or clearing a draft",async()=>{
  for (const block of [1,2]) {
    let calls=0;
    const hold=Promise.withResolvers<Response>();
    const sent=Promise.withResolvers<void>();
    const request=chartRequest(preview,2027,async()=>{
      if (++calls!==block) return created();
      sent.resolve();
      return hold.promise;
    });
    const reading=request.open();
    await Promise.race([sent.promise,reading]);
    assert.equal(calls,block);
    request.cancel();
    hold.resolve(block===1?created():Response.json(facts));
    assert.equal(await reading,null);
    assert.equal(calls,block);
  }
});

function render(grid:boolean,selected:string,lines=true) {
  const chart=readChart(facts,version,preview,2027);
  assert.ok(chart);
  return renderToStaticMarkup(createElement(ChartBoard,{chart,grid,selected,lines,onSelect:()=>{}}));
}

test("FR-13 renders each star under its own palace in both views, with non-color labels",()=>{
  for (const grid of [true,false]) {
    const html=render(grid,"menh");
    const buttons:string[]=html.match(/<button\b[^>]*data-palace=.*?<\/button>/gs)??[];
    assert.equal(buttons.length,12);
    for (const p of palaces) {
      const button:string|undefined=buttons.find(b=>b.includes('data-palace="'+p.id+'"'));
      assert.ok(button && button.includes(p.name) && button.includes(p.branch));
      assert.deepEqual(Array.from(button.matchAll(/data-star="([^"]+)"/g),m=>m[1]),p.stars.map(s=>s.name));
      for (const s of p.stars) assert.ok(button.includes(s.brightness) && button.includes(s.name));
      for (const marker of p.markers) assert.ok(button.includes(marker));
      if (p.body) assert.match(button,/Cung Thân/);
      if (!p.stars.some(s=>s.kind==="major")) assert.match(button,/Vô chính diệu/);
    }
    for (const label of ["Sao gốc","Lưu tinh",...Object.values(facts.heaven)])
      assert.ok(html.includes(String(label)));
  }
});

test("FR-14 changes pressed state, labels and SVG connections for all 12 selections",()=>{
  for (const p of palaces) {
    const html=render(true,p.id);
    const tags=html.match(/<button[^>]*data-palace=[^>]+>/g)??[];
    assert.equal(tags.filter(t=>t.includes('aria-pressed="true"')).length,1);
    assert.ok(tags.find(t=>t.includes('data-palace="'+p.id+'"'))?.includes('aria-pressed="true"'));
    const edges:string[]=html.match(/<line [^>]*data-from=[^>]+>/g)??[];
    assert.equal(edges.length,3);
    const positions=new Map(Array.from(html.matchAll(/<g transform="translate\((\d+) (\d+)\)">.*?<text [^>]*>([^<]+)<\/text>/g),
      ([,x,y,branch])=>[branch,[x,y]]));
    assert.equal(positions.size,12);
    for (const id of [...p.trine,p.opposite]) {
      const link=id===p.opposite?"opposite":"trine";
      assert.ok(tags.find(t=>t.includes('data-palace="'+id+'"'))?.includes('data-relation="'+link+'"'));
      const edge:string|undefined=edges.find(e=>e.includes('data-from="'+p.id+'"') && e.includes('data-to="'+id+'"'));
      assert.ok(edge);
      const coords=(end:1|2)=>["x","y"].map(axis=>edge.match(new RegExp(axis+end+'="(\\d+)"'))?.[1]);
      assert.deepEqual(coords(1),positions.get(p.branch));
      assert.deepEqual(coords(2),positions.get(palaces.find(target=>target.id===id)!.branch));
    }
  }
  const off=render(true,"menh",false);
  assert.doesNotMatch(off,/data-chart-lines/);
  assert.match(off,/Tam hợp/);
  assert.match(off,/Xung chiếu/);
});

test("FR-13 rejects extra fields and an invalid age in a chart reply",()=>{
  for (const patch of [{heaven:{...facts.heaven,age:0}},{nickname:"extra"},
    {heaven:{...facts.heaven,extra:true}},
    {palaces:[{...palaces[0],extra:true},...palaces.slice(1)]},
    {palaces:[{...palaces[0],stars:palaces[0]!.stars.map(s=>({...s,extra:true}))},...palaces.slice(1)]}])
    assert.equal(readChart({...facts,...patch},version,preview,2027),null);
});

test("FR-10–14 rejects altered contents of the only supported example before rendering",async()=>{
  const variants=Array.from({length:6},()=>structuredClone(facts));
  variants[0]!.heaven.age=999;
  variants[1]!.palaces[0]!.markers=[];
  variants[2]!.palaces[0]!.stars=palaces[0]!.stars.filter(s=>s.kind!=="transit");
  variants[3]!.palaces[0]!.stars[0]!.name="Thay thế";
  for (const [a,b] of [[0,7],[1,6]] as const) {
    const altered=variants[4]!.palaces;
    altered[a]!.opposite=altered[b]!.id;
    altered[b]!.opposite=altered[a]!.id;
  }
  variants[5]!.palaces[0]!.stars[0]!.brightness="Khác";
  const statuses=[];
  for(const chart of variants) {
    const send=async(path:RequestInfo|URL)=>path==="/v1/charts"?created():Response.json(chart);
    statuses.push((await chartRequest(preview,2027,send).open())?.status);
  }
  assert.deepEqual(statuses,variants.map(()=>"retry"));
});
