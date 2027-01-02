import assert from "node:assert/strict";
import test from "node:test";
import {readFileSync} from "node:fs";
import {createElement} from "react";
import {renderToStaticMarkup} from "react-dom/server";
import {ChartBoard,FitBoard,PalaceFacts} from "./chart-board.tsx";
import {chartProblem,chartRequest,readChart,readSavedChart,type Chart,type Palace} from "./chart.ts";
import {readPeriod,presentPeriod} from "./periods.ts";
import {readPreview} from "./preview.ts";

function fixture(name:string):unknown {
  return JSON.parse(readFileSync(new URL(`../../../contracts/examples/${name}.json`,import.meta.url),"utf8"));
}
const example=readPreview(fixture("preview-ok"));
assert.ok(example?.can_create);
const preview=example;
const facts=fixture("chart") as Chart;
const version=facts.chart_version_id;
const palaces=facts.palaces;
const copy=()=>structuredClone(facts);
// Replace one palace, leaving the other eleven as the API sent them.
const withPalace=(index:number,patch:Partial<Record<keyof Palace,unknown>>)=>({...facts,
  palaces:palaces.map((p,i)=>i===index?{...p,...patch}:p)});
const text=(html:string)=>html.replace(/<[^>]+>/g,"");

test("FR-13 reads the contract example and ties it to the confirmed version, calendar, year and day",()=>{
  assert.deepEqual(readChart(facts,version,preview,2027),facts);
  assert.equal(chartProblem(facts),null);
  for (const patch of [{chart_version_id:crypto.randomUUID()},{calendar_version:"old"},{rules_version:"old"},
    {target_year:2028},{birth:{...facts.birth,solar:"2023-01-23"}}]) {
    assert.equal(readChart({...facts,...patch},version,preview,2027),null,JSON.stringify(patch));
    // Each of these is still a well-formed chart. Only the confirmation does not match.
    assert.equal(chartProblem({...facts,...patch}),null);
  }
  assert.equal(readChart(facts,version,preview,2028),null);
  assert.equal(readChart(facts,version,{...preview,rules_version:"next"},2027),null);
});

test("FR-13 accepts any well-formed chart, not only the published example",()=>{
  const other=copy();
  other.chart_version_id="11111111-2222-4333-8444-555555555555";
  other.is_example=true;
  other.status="verified";
  other.heaven={...other.heaven,can_chi:"Giáp Tý",age:42,direction:"reverse"};
  other.options={tu_hoa:"trung_chau",hoa_linh:"forward"};
  other.basis={lunar_year:1984,month:12,day:30,hour:11,sex:"male"};
  other.birth.notes=["Giờ Tý muộn (23:00–23:59): an sao theo ngày âm lịch hôm sau, 30/12/1984."];
  // Move a minor star, change a brightness and a transformation, empty a palace of minor stars.
  const moved=other.palaces[0]!.stars.shift()!;
  other.palaces[5]!.stars.push({...moved,brightness:"Miếu",hoa:"Khoa"});
  other.palaces[2]!.stars=[];
  other.palaces[2]!.markers=["Tuần","Triệt","Vô chính diệu"];
  other.palaces[1]!.flights[0]!.to=other.palaces[1]!.id;
  other.tu_hoa.origin="menh";
  assert.equal(chartProblem(other),null);
  assert.deepEqual(readSavedChart(other),other);
  assert.deepEqual(readChart(other,other.chart_version_id,preview,2027),other);
  assert.deepEqual(readSavedChart(facts),facts);
});

test("FR-13 rejects a reply whose top-level structure is not the contract",()=>{
  const {tu_hoa,...withoutHoa}=facts;
  const cases:[unknown,RegExp][]=[
    [{...facts,nickname:"extra"},/thừa trường nickname/],
    [withoutHoa,/thiếu trường tu_hoa/],
    [{...facts,chart_version_id:"not-a-uuid"},/chart_version_id/],
    [{...facts,is_example:"no"},/is_example/],
    [{...facts,status:"draft"},/status/],
    [{...facts,rules_version:"has space"},/rules_version/],
    [{...facts,calendar_version:" "},/calendar_version/],
    [{...facts,target_year:2101},/target_year/],
    [{...facts,target_year:"2027"},/target_year/],
    [{...facts,options:{tu_hoa:"vn"}},/options/],
    [{...facts,options:{...facts.options,extra:1}},/options/],
    [{...facts,basis:{...facts.basis,hour:12}},/basis/],
    [{...facts,basis:{...facts.basis,sex:"other"}},/basis/],
    [{...facts,basis:{...facts.basis,lunar_year:1899}},/basis/],
    [{...facts,birth:{...facts.birth,solar:"2023-02-30"}},/birth\.solar/],
    [{...facts,birth:{...facts.birth,lunar:{...facts.birth.lunar,day:31}}},/birth\.lunar/],
    [{...facts,birth:{...facts.birth,hour_branch:"suu"}},/birth\.hour_branch/],
    [{...facts,birth:{...facts.birth,time_precision:"unknown"}},/birth\.time_precision/],
    [{...facts,birth:{...facts.birth,pillars:{...facts.birth.pillars,hour:" "}}},/birth\.pillars/],
    [{...facts,birth:{...facts.birth,conventions:{zone:"UTC+7"}}},/birth\.conventions/],
    [{...facts,birth:{...facts.birth,notes:[7]}},/birth\.notes/],
    [{...facts,birth:{...facts.birth,input:null}},/birth\.input/],
    [{...facts,birth:{...facts.birth,name:"extra"}},/birth thừa trường name/],
    [{...facts,heaven:{...facts.heaven,cuc:" "}},/heaven\.cuc/],
    [{...facts,heaven:{...facts.heaven,age:0}},/heaven\.age/],
    [{...facts,heaven:{...facts.heaven,age:121}},/heaven\.age/],
    [{...facts,heaven:{...facts.heaven,direction:"up"}},/heaven\.direction/],
    [{...facts,heaven:{...facts.heaven,extra:true}},/heaven thừa trường extra/],
    [{...facts,heaven:null},/heaven/],
    [{...facts,palaces:palaces.slice(1)},/12 cung/],
    [{...facts,palaces:null},/12 cung/],
    [{...facts,tu_hoa:{...tu_hoa,origin:"missing"}},/tu_hoa\.origin/],
    [{...facts,tu_hoa:{...tu_hoa,natal:tu_hoa.natal.slice(1)}},/tu_hoa\.natal/],
    [{...facts,tu_hoa:{...tu_hoa,natal:tu_hoa.natal.map((n,i)=>i?n:{...n,type:"Phúc"})}},/tu_hoa\.natal\[0\]\.type/],
    [{...facts,tu_hoa:{...tu_hoa,natal:tu_hoa.natal.map((n,i)=>i?n:{...n,palace_id:"missing"})}},/tu_hoa\.natal\[0\]\.palace_id/],
    [{...facts,tu_hoa:{...tu_hoa,natal:tu_hoa.natal.map((n,i)=>i?n:{...n,extra:1})}},/tu_hoa\.natal\[0\] thừa trường extra/],
    [null,/không phải đối tượng/],
    [[],/không phải đối tượng/],
  ];
  for (const [data,reason] of cases) {
    assert.match(chartProblem(data)??"",reason);
    assert.equal(readChart(data,version,preview,2027),null);
    assert.equal(readSavedChart(data),null);
  }
});

test("FR-13/14 refuses incomplete or ambiguous palace, star and relation data",()=>{
  const first=palaces[0]!;
  const star=first.stars[0]!;
  const stars=(patch:Record<string,unknown>|null)=>[patch && {...star,...patch},...first.stars.slice(1)];
  const {nature,...withoutNature}=star;
  assert.ok(nature);
  const cases:[Partial<Record<keyof Palace,unknown>> & {extra?:unknown},RegExp][]=[
    [{id:"menh"},/\[1\]\.id/],[{id:"Huynh Đệ"},/\[0\]\.id/],[{name:" Mệnh "},/tên cung bị trùng/],[{name:" "},/\[0\]\.name/],
    [{branch:"Sửu"},/\[0\]\.branch/],[{stem:"Tý"},/\[0\]\.stem/],[{body:true},/một cung Thân/],[{body:"no"},/\[0\]\.body/],
    [{markers:null},/\[0\]\.markers/],[{markers:["Lạ"]},/\[0\]\.markers/],
    [{life_stage:" "},/\[0\]\.life_stage/],
    [{major_period:{start_age:1,end_age:10}},/\[0\]\.major_period/],
    [{major_period:{start_age:20,end_age:15}},/\[0\]\.major_period/],
    [{major_period:{start_age:4}},/\[0\]\.major_period/],
    [{stars:null},/\[0\]\.stars/],[{stars:stars(null)},/\[0\]\.stars\[0\] không phải đối tượng/],
    [{stars:[withoutNature,...first.stars.slice(1)]},/\[0\]\.stars\[0\] thiếu trường nature/],
    [{stars:stars({extra:true})},/\[0\]\.stars\[0\] thừa trường extra/],
    [{stars:stars({name:" "})},/stars\[0\]\.name/],[{stars:stars({kind:"transit"})},/stars\[0\]\.kind/],
    [{stars:stars({brightness:5})},/stars\[0\]\.brightness/],[{stars:stars({brightness:""})},/stars\[0\]\.brightness/],
    [{stars:stars({nature:"neutral"})},/stars\[0\]\.nature/],[{stars:stars({ring:"other"})},/stars\[0\]\.ring/],
    [{stars:stars({hoa:"Phúc"})},/stars\[0\]\.hoa/],
    // A fifteenth major star, or the same major star twice, is not a chart.
    [{stars:stars({kind:"major"})},/14 chính tinh/],
    [{opposite:"missing"},/\[0\]\.opposite/],[{opposite:first.id},/\[0\]\.trine\/opposite/],
    [{opposite:"menh"},/\[0\]\.opposite/],[{trine:[first.trine[0],first.trine[0]]},/\[0\]\.trine\/opposite/],
    [{trine:[first.trine[0]]},/\[0\]\.trine\/opposite/],[{trine:[first.trine[0],"menh"]},/\[0\]\.trine/],
    [{flights:first.flights.slice(1)},/\[0\]\.flights/],
    [{flights:first.flights.map((f,i)=>i?f:{...f,to:"missing"})},/\[0\]\.flights\[0\]\.to/],
    [{flights:first.flights.map((f,i)=>i?f:{...f,type:"Lộc "})},/\[0\]\.flights\[0\]\.type/],
    [{flights:first.flights.map((f,i)=>i?f:{...f,star:""})},/\[0\]\.flights\[0\]\.star/],
    [{extra:true},/\[0\] thừa trường extra/],
  ];
  for (const [patch,reason] of cases) {
    const broken=withPalace(0,patch);
    assert.match(chartProblem(broken)??"",reason,JSON.stringify(patch).slice(0,80));
    assert.equal(readChart(broken,version,preview,2027),null);
  }
  const missing=copy();
  delete (missing.palaces[3] as Partial<Palace>).stem;
  assert.match(chartProblem(missing)??"",/palaces\[3\] thiếu trường stem/);
});

test("FR-13 rejects tampered palace order and major-star sets",()=>{
  const swapped=copy();
  [swapped.palaces[0],swapped.palaces[1]]=[swapped.palaces[1]!,swapped.palaces[0]!];
  assert.match(chartProblem(swapped)??"",/palaces\[0\]\.branch/);
  const reversed={...facts,palaces:[...palaces].reverse()};
  assert.match(chartProblem(reversed)??"",/palaces\[0\]\.branch/);
  assert.equal(readChart(reversed,version,preview,2027),null);
  const where=palaces.findIndex(p=>p.stars.some(s=>s.kind==="major"));
  const fewer=copy();
  fewer.palaces[where]!.stars=fewer.palaces[where]!.stars.filter(s=>s.kind!=="major");
  assert.match(chartProblem(fewer)??"",/14 chính tinh/);
  const twice=copy();
  const majors=twice.palaces.flatMap(p=>p.stars.filter(s=>s.kind==="major"));
  majors[1]!.name=majors[0]!.name;
  assert.match(chartProblem(twice)??"",/14 chính tinh/);
  const noBody=copy();
  for (const p of noBody.palaces) p.body=false;
  assert.match(chartProblem(noBody)??"",/một cung Thân/);
  const noMenh=copy();
  noMenh.palaces.find(p=>p.id==="menh")!.id="menh_2";
  assert.ok(chartProblem(noMenh));
});

const self="/v1/charts/"+version;
const created=()=>Response.json(fixture("chart-created"),{status:201});
test("FR-13 deduplicates creation and reuses the key after a lost response, then retries only GET",async()=>{
  const calls:Request[]=[];
  const send:typeof fetch=async(path,init)=>{
    calls.push(new Request("https://test.invalid"+path,init));
    if (calls.length===1) throw Error("lost");
    if (calls.length===2) return created();
    if (calls.length===3) return Response.json({code:"CHART_UNAVAILABLE",message:"private"},{status:503});
    return Response.json(facts);
  };
  const request=chartRequest(preview,2027,send);
  const first=request.open();
  assert.equal(request.open(),first);
  assert.equal((await first)?.status,"retry");
  const down=await request.open();
  assert.equal(down?.status,"retry");
  assert.match(JSON.stringify(down),/503 CHART_UNAVAILABLE/);
  assert.doesNotMatch(JSON.stringify(down),/private/);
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
      assert.deepEqual(await call.json(),{preview_id:preview.preview_id,expected_rules_version:preview.rules_version,confirmed:true});
    }
  }
});

test("FR-13 stops on changed rules, expired drafts and denied requests, never follows untrusted links",async()=>{
  for (const status of [403,404,409,410,422]) {
    const send=async()=>Response.json({code:"RULES_CHANGED",message:"private"},{status});
    const result=await chartRequest(preview,2027,send).open();
    assert.equal(result?.status,"review");
    assert.doesNotMatch(JSON.stringify(result),/private/);
    assert.match(JSON.stringify(result),new RegExp(`mã ${status} RULES_CHANGED`));
  }
  // A code that is not a plain identifier is never echoed.
  const odd=await chartRequest(preview,2027,async()=>Response.json({code:"<b>private</b>"},{status:409})).open();
  assert.doesNotMatch(JSON.stringify(odd),/private/);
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

test("FR-13 names the first mismatch when the chart reply does not fit the contract",async()=>{
  const open=async(chart:unknown)=>chartRequest(preview,2027,
    async(path:RequestInfo|URL)=>path==="/v1/charts"?created():Response.json(chart)).open();
  const cases:[unknown,RegExp][]=[
    [withPalace(0,{stars:[{name:"x",kind:"unknown"}]}),/palaces\[0\]\.stars\[0\]/],
    [{...facts,target_year:2028},/target_year/],
    [{...facts,rules_version:"other-rules"},/rules_version/],
    [{...facts,secret:"private"},/thừa trường secret/],
    [{...facts,palaces:[...palaces].reverse()},/palaces\[0\]\.branch/],
  ];
  for (const [chart,reason] of cases) {
    const result=await open(chart);
    assert.equal(result?.status,"retry");
    assert.match(JSON.stringify(result),reason);
    assert.doesNotMatch(JSON.stringify(result),/private/);
  }
  // A different, well-formed chart for the same confirmation opens.
  const other=copy();
  other.heaven.age=6;
  other.palaces[0]!.stars.pop();
  assert.deepEqual(await open(other),{status:"ready",chart:other});
});

type Extra=Partial<React.ComponentProps<typeof ChartBoard>>;
function render(grid:boolean,selected:string|null,extra:Extra={},chart:Chart=facts) {
  assert.equal(chartProblem(chart),null);
  return renderToStaticMarkup(createElement(ChartBoard,{chart,grid,selected,lines:true,onSelect:()=>{},...extra}));
}
function cells(html:string) {
  const buttons:string[]=html.match(/<button\b[^>]*data-palace=.*?<\/button>/gs)??[];
  assert.equal(buttons.length,12);
  return (id:string)=>{
    const button=buttons.find(b=>b.includes('data-palace="'+id+'"'));
    assert.ok(button);
    return button;
  };
}
const starsIn=(html:string)=>Array.from(html.matchAll(/data-star="([^"]+)"/g),m=>m[1]!);

test("FR-13 renders every fact of each palace in both views, with non-color labels",()=>{
  for (const grid of [true,false]) {
    const html=render(grid,"menh");
    const cell=cells(html);
    for (const p of palaces) {
      const button=cell(p.id);
      const shown=text(button);
      assert.ok(shown.includes(p.name) && shown.includes(`${p.stem} ${p.branch}`));
      assert.deepEqual(starsIn(button).sort(),p.stars.map(s=>s.name).sort());
      for (const s of p.stars) {
        if (!s.brightness) continue;
        // The grid abbreviates brightness and keeps the full word as a title. The list spells it out.
        if (grid) assert.ok(button.includes(`title="${s.brightness}">(${[...s.brightness][0]})`),s.name);
        else assert.ok(shown.includes(`${s.name} (${s.brightness})`),s.name);
      }
      for (const s of p.stars.filter(s=>s.hoa))
        assert.match(button,new RegExp(`data-star="${s.name}".*?class="hoa"[^>]*>${grid?"":"Hóa "}${s.hoa}<`,"s"));
      for (const marker of p.markers) assert.ok(shown.includes(marker));
      assert.equal(shown.includes("Cung Thân"),p.body);
      assert.equal(shown.includes("Vô chính diệu"),!p.stars.some(s=>s.kind==="major"));
      assert.ok(shown.includes(p.life_stage));
      assert.ok(shown.includes(String(p.major_period.start_age)));
      assert.match(button,new RegExp(`aria-label="Cung ${p.name}, ${p.stem} ${p.branch}`));
      if (!grid) {
        assert.ok(shown.includes(`${p.major_period.start_age}–${p.major_period.end_age} tuổi`));
        for (const label of ["Chính tinh","Phi hóa từ cung này"]) assert.ok(shown.includes(label));
        if (p.stars.some(s=>s.ring==="thai_tue")) assert.ok(shown.includes("Vòng Thái Tuế"));
        if (p.stars.some(s=>s.ring==="bac_si")) assert.ok(shown.includes("Vòng Bác Sĩ"));
        if (p.stars.some(s=>s.kind==="minor" && !s.ring && s.nature==="good")) assert.ok(shown.includes("Phụ tinh cát"));
        if (p.stars.some(s=>s.kind==="minor" && !s.ring && s.nature==="bad")) assert.ok(shown.includes("Phụ tinh hung"));
      }
    }
  }
});

test("FR-13 the board of a telephone holds each palace once, in the place of its branch, with at most two main stars",()=>{
  const html=renderToStaticMarkup(createElement(FitBoard,{chart:facts,selected:"menh",onSelect(){},onInfo(){},
    year:{can_chi:"Đinh Mùi",hoa:[]}}));
  assert.equal(html.match(/data-palace=/g)?.length,12);
  const cell=cells(html);
  // Column and row of the twelve branches on a traditional chart.
  const places:Record<string,[number,number]>={Tỵ:[1,1],Ngọ:[2,1],Mùi:[3,1],Thân:[4,1],Thìn:[1,2],Dậu:[4,2],Mão:[1,3],Tuất:[4,3],
    Dần:[1,4],Sửu:[2,4],Tý:[3,4],Hợi:[4,4]};
  for (const p of palaces) {
    const button=cell(p.id),shown=text(button),[column,row]=places[p.branch]!;
    assert.ok(button.includes(`grid-column:${column};grid-row:${row}`),p.branch);
    assert.ok(shown.includes(p.name) && shown.includes(p.branch));
    const major=p.stars.filter(s=>s.kind==="major").map(s=>s.name);
    assert.equal(button.match(/class="fit-star"/g)?.length??0,Math.min(2,major.length));
    assert.equal(shown.includes("Vô chính diệu"),!major.length);
    // The name for a screen reader keeps every main star, also a third one.
    for (const name of major) assert.ok(button.includes(name));
    assert.match(button,new RegExp(`aria-label="Cung ${p.name}, ${p.stem} ${p.branch}`));
    assert.equal(button.includes('aria-pressed="true"'),p.id==="menh");
  }
  const middle=text(html.slice(html.indexOf('class="fit-middle"'),html.indexOf("data-palace=")));
  for (const value of ["2027","Đinh Mùi",facts.heaven.nap_am,facts.heaven.cuc,"Thông tin lá số"]) assert.ok(middle.includes(value),value);
});

test("FR-13 puts lucky minor stars left, unlucky right, and the two rings under their own toggle",()=>{
  const cell=cells(render(true,null));
  const plain=cells(render(true,null,{rings:false}));
  for (const p of palaces) {
    // A column runs until the next block of the cell starts.
    const column=(attribute:string)=>starsIn(cell(p.id).match(
      new RegExp(`<span class="cell-col" ${attribute}>.*?(?=<span class="(?:cell-|chart-marker)|$)`,"s"))?.[0]??"");
    const minor=p.stars.filter(s=>s.kind==="minor");
    assert.deepEqual(column('data-nature="good"'),minor.filter(s=>!s.ring && s.nature==="good").map(s=>s.name));
    assert.deepEqual(column('data-nature="bad"'),minor.filter(s=>!s.ring && s.nature==="bad").map(s=>s.name));
    assert.deepEqual(column('data-ring="thai_tue"'),minor.filter(s=>s.ring==="thai_tue").map(s=>s.name));
    assert.deepEqual(column('data-ring="bac_si"'),minor.filter(s=>s.ring==="bac_si").map(s=>s.name));
    assert.deepEqual(starsIn(plain(p.id)).sort(),p.stars.filter(s=>!s.ring).map(s=>s.name).sort());
  }
  assert.doesNotMatch(render(false,null,{rings:false}),/Vòng Thái Tuế|Vòng Bác Sĩ/);
});

test("FR-13 shows birth facts, heaven, natal transformations, options and versions in the centre",()=>{
  for (const grid of [true,false]) {
    const html=render(grid,null);
    const centre=text(html.match(/<section class="heaven".*?<\/section>/s)?.[0]??"");
    const {birth,heaven,tu_hoa}=facts;
    const name=(id:string)=>palaces.find(p=>p.id===id)!.name;
    for (const value of [`Năm ${facts.target_year} · ${heaven.age} tuổi`,birth.solar,"01/01/2023",`${birth.hour_branch} · Chính xác`,
      ...Object.values(birth.pillars),heaven.can_chi,heaven.polarity,heaven.nap_am,heaven.cuc,heaven.menh_lord,
      heaven.than_lord,heaven.menh_cuc,"Thuận",...tu_hoa.natal.flatMap(n=>[n.star,name(n.palace_id)]),
      "Cung Lai Nhân",name(tu_hoa.origin),"UTC+7",facts.rules_version,facts.calendar_version,"01:00"])
      assert.ok(centre.includes(String(value)),String(value));
  }
  const late=copy();
  late.birth.notes=["Giờ Tý muộn: an sao theo ngày âm lịch hôm sau."];
  late.heaven.direction="reverse";
  late.options.tu_hoa="bang-moi";
  const shown=text(render(true,null,{},late));
  for (const value of [late.birth.notes[0]!,"Nghịch","bang-moi"]) assert.ok(shown.includes(value));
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
  const off=render(true,"menh",{lines:false});
  assert.doesNotMatch(off,/data-chart-lines/);
  assert.match(off,/Tam hợp/);
  assert.match(off,/Xung chiếu/);
});

test("FR-14 shows where the selected palace flies its four transformations, and self-transformations",()=>{
  const chart=copy();
  // Make sure the example has a self-transformation to draw.
  chart.palaces[1]!.flights[0]!.to=chart.palaces[1]!.id;
  for (const source of chart.palaces) {
    const html=render(true,source.id,{},chart);
    const cell=cells(html);
    const drawn=Array.from(html.matchAll(/data-flight="[a-z]+" data-flight-to="([^"]+)"/g),m=>m[1]).sort();
    assert.deepEqual(drawn,source.flights.map(f=>f.to).sort());
    for (const target of chart.palaces) {
      const shown=text(cell(target.id));
      for (const flight of source.flights.filter(f=>f.to===target.id && target.id!==source.id))
        assert.ok(shown.includes(`${source.name} phi ${flight.type} ${flight.star}`),`${source.id}→${target.id}`);
      for (const flight of target.flights)
        assert.equal(shown.includes(`Tự hóa ${flight.type} ${flight.star}`),flight.to===target.id);
    }
  }
  const off=render(true,"menh",{flights:false},chart);
  assert.doesNotMatch(off,/data-flight|Tự hóa| phi /);
  assert.equal((off.match(/<line [^>]*data-from=/g)??[]).length,3);
  assert.doesNotMatch(render(false,"menh",{flights:false},chart),/Phi hóa từ cung này/);
});

test("FR-14 lists a palace's four flights and the flights into it in the detail",()=>{
  const chart=copy();
  chart.palaces[1]!.flights[0]!.to=chart.palaces[1]!.id;
  for (const p of chart.palaces) {
    const html=renderToStaticMarkup(createElement(PalaceFacts,{chart,palace:p,detail:true}));
    const shown=text(html);
    assert.doesNotMatch(html,/data-star=/);
    for (const s of p.stars) assert.ok(shown.includes(s.name));
    for (const f of p.flights) {
      const target=chart.palaces.find(t=>t.id===f.to)!.name;
      assert.ok(shown.includes(f.to===p.id?`Tự Hóa ${f.type} (${f.star})`:`Hóa ${f.type} → ${target} (${f.star})`));
    }
    const incoming=chart.palaces.filter(from=>from.id!==p.id).flatMap(from=>
      from.flights.filter(f=>f.to===p.id).map(f=>`${from.name}: Hóa ${f.type} (${f.star})`));
    for (const line of incoming) assert.ok(shown.includes(line),line);
    assert.equal(shown.includes("Không có cung nào phi hóa đến."),incoming.length===0);
    assert.equal((html.match(/data-group="incoming".*$/s)?.[0].match(/class="flight"/g)??[]).length,Math.max(1,incoming.length));
  }
});

test("FR-15 adds the year's stars, transformations and period marks without touching natal stars",()=>{
  const period=readPeriod(fixture("period"),facts,2027);
  assert.ok(period);
  const view=presentPeriod(facts,period,{major:true,minor:true,transit:true});
  for (const grid of [true,false]) {
    const html=render(grid,null,view,view.chart);
    assert.ok(text(html).includes(`Năm 2027 · ${period.can_chi} · ${period.age} tuổi`));
    assert.ok(text(html).includes("Lưu tứ hóa năm 2027"));
    const cell=cells(html);
    for (const p of palaces) {
      const button=cell(p.id);
      const transit:string[]=period.stars.filter(s=>s.palace_id===p.id).map(s=>s.name);
      assert.deepEqual(starsIn(button).sort(),[...p.stars.map(s=>s.name),...transit].sort());
      assert.deepEqual(Array.from(button.matchAll(/data-kind="transit"><span class="star-name" data-star="([^"]+)"/g),m=>m[1]),transit);
      for (const hoa of period.hoa)
        assert.equal(text(button).includes(`${grid?"Lưu":"Lưu Hóa"} ${hoa.type} ${hoa.star}`),hoa.palace_id===p.id);
      for (const label of view.annotations[p.id]??[]) assert.ok(text(button).includes(label));
    }
    assert.match(text(cell(period.major.palace_id)),/Đại vận 4–13 tuổi/);
    assert.match(text(cell(period.minor.palace_id)),/Tiểu hạn/);
  }
  const natal=render(true,null);
  assert.doesNotMatch(natal,/data-kind="transit"|Lưu tứ hóa|Tiểu hạn/);
});
