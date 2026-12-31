import assert from "node:assert/strict";
import test from "node:test";
import example from "../../../contracts/examples/chart.json" with {type:"json"};
import sample from "../../../contracts/examples/overview.json" with {type:"json"};
import type {Chart} from "./chart.ts";
import {coverageText,emptyText,exceptCut,gapText,groupStatements,isCut,loadOverview,oppositeText,reasonText,shownIn,
  type Overview,type Statement} from "./overview.ts";

const chart=example as unknown as Chart;
const overview=sample as unknown as Overview;
const profile="65318b4c-9354-43ab-9b32-93c196c39a25";
const never=new AbortController().signal;
const answer=(body:unknown,status=200)=>loadOverview(chart,null,never,async()=>Response.json(body,{status}));
const statement:Statement={...overview.sections[0]!.statements[0]!};

test("FR-25 reads the overview of a guest's chart and of a saved one from their own paths",async()=>{
  const sent:[string,RequestInit|undefined][]=[];
  const send=async(input:RequestInfo|URL,options?:RequestInit)=>{
    sent.push([String(input),options]);
    return Response.json(overview);
  };
  assert.deepEqual(await loadOverview(chart,null,never,send),{status:"ready",overview});
  assert.deepEqual(await loadOverview(chart,profile,never,send),{status:"ready",overview});
  assert.deepEqual(sent.map(([path])=>path),
    [`/v1/charts/${chart.chart_version_id}/overview`,`/v1/profiles/${profile}/overview`]);
  for (const [,options] of sent) {
    assert.equal(options?.credentials,"same-origin");
    assert.equal(options?.cache,"no-store");
    assert.equal(options?.redirect,"error");
  }
});

test("FR-25 refuses an overview of another chart, of other rules or with a missing piece",async()=>{
  const [menh,...rest]=overview.sections;
  const first={...menh!,statements:[statement]};
  const withStatement=(patch:object)=>({...overview,sections:[{...first,statements:[{...statement,...patch}]},...rest]});
  for (const wrong of [null,{...overview,chart_version_id:profile},{...overview,rules_version:"other"},
    {...overview,origin:"ai"},{...overview,knowledge_version:undefined},{...overview,sections:rest},
    {...overview,sections:[...overview.sections].reverse()},
    withStatement({facts:[]}),withStatement({pages:[4]}),withStatement({source:"unknown"}),withStatement({quote:" "}),
    withStatement({expert:undefined}),withStatement({expert:{verdict:"verified"}}),withStatement({general:"no"}),
    withStatement({partial:undefined}),
    {...overview,sections:[{...menh!,coverage:[{group:"chinh_tinh",facts:1,cited:1,label:"99%"}]},...rest]},
    {...overview,sections:[{...menh!,facts:[{text:"Cung Mệnh ở Sửu",facts:[]}]},...rest]}]) {
    const result=await answer(wrong);
    assert.equal(result?.status,"retry",JSON.stringify(wrong)?.slice(0,120));
  }
  assert.equal((await answer(withStatement({})))?.status,"ready");
});

test("FR-25 says what happened and offers another try only when it can help",async()=>{
  const failure=async(status:number,code?:string)=>{
    const result=await answer({code},status);
    assert.ok(result && result.status!=="ready");
    return result;
  };
  for (const status of [401,403,404,410]) assert.equal((await failure(status)).status,"review");
  const down=await failure(503,"OVERVIEW_UNAVAILABLE");
  assert.equal(down.status,"retry");
  assert.match(down.message,/Lá số/);
  assert.match(down.message,/503 OVERVIEW_UNAVAILABLE/);
  const offline=await loadOverview(chart,null,never,async()=>{throw new TypeError("offline");});
  assert.equal(offline?.status,"retry");
  const controller=new AbortController();
  const late=loadOverview(chart,null,controller.signal,async()=>{controller.abort();return Response.json(overview);});
  assert.equal(await late,null);
  assert.equal((await loadOverview(chart,"../staff",never,async()=>assert.fail("must not send")))?.status,"review");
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
  // What another section shows is not hidden.
  const elsewhere=new Map([["x","Cung Mệnh"]]);
  assert.match(oppositeText(list[2]!,list,elsewhere)!,/ở mục Cung Mệnh/);
  assert.doesNotMatch(oppositeText(list[2]!,list,elsewhere)!,/không hiện/);
  assert.match(oppositeText({...statement,opposed:["x","y"]},list,elsewhere)!,/ở mục Cung Mệnh.*không hiện/);
});

test("FR-25 tells a shortened quotation from a whole one",()=>{
  assert.equal(isCut([]),false);
  assert.equal(isCut([statement,{quote:"Người (nam) thường được giúp…"}]),false);
  assert.equal(isCut([statement,{quote:"Tử Vi ở đây (…) thì được quý nhân giúp."}]),true);
  assert.equal(exceptCut([statement]),"");
  assert.equal(exceptCut([statement,{quote:"Hay được giúp đỡ. (…)"}]),", trừ chỗ có dấu (…)");
});

test("FR-25 knows in which section every statement is shown",()=>{
  const [menh,than]=overview.sections;
  const both={...overview,sections:[{...menh!,statements:[{...statement,id:"a"}]},{...than!,statements:[{...statement,id:"b"}]}]};
  assert.deepEqual([...shownIn(both)],[["a","Cung Mệnh"],["b","Cung Thân"]]);
});

test("FR-25 tells missing knowledge, a book that casts differently and an empty match apart",()=>{
  const section=overview.sections[1]!;
  assert.equal(gapText(overview),null);
  assert.match(gapText({...overview,knowledge_version:null,sources:[]})!,/Chưa có tài liệu/);
  assert.match(gapText({...overview,sources:[]})!,/an sao khác/);
  assert.match(emptyText(section),/Chưa có câu sách nào khớp/);
  assert.match(emptyText({...section,hidden:2}),/không hiện/);
  assert.match(emptyText({...section,palace:"menh"}),/đọc chung với mục Cung Mệnh/);
  assert.match(emptyText(overview.sections[0]!),/Chưa có câu sách nào khớp/);
});

test("FR-25 words the coverage and the reasons without a score",()=>{
  assert.equal(coverageText({group:"tuan_triet",facts:2,cited:1,label:"mot_nguon"}),"Tuần, Triệt 1/2 (một nguồn)");
  assert.equal(coverageText({group:"sat_tinh",facts:3,cited:0,label:"chua_co"}),"Sát tinh 0/3 (chưa có tài liệu)");
  assert.equal(reasonText({text:"nghi sách in lỗi",detail:""}),"Nghi sách in lỗi");
  assert.equal(reasonText({text:"máy chưa có dữ kiện này",detail:"tuổi"}),"Máy chưa có dữ kiện này: tuổi");
});
