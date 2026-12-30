import assert from "node:assert/strict";
import test from "node:test";
import {AccountRequestError} from "./accounts.ts";
import {adminClient,AdminRequestError,changeText,everyDay,ruleDocument,scaleTop,today} from "./admin.ts";

const id="65318b4c-9354-43ab-9b32-93c196c39a25";
const channel={stable:"goc",candidate:null,percent:0,revision:3,builtin:"goc"};

test("S06 sends staff writes as same-origin JSON with the account header", async () => {
  const sent:[string,string,unknown][]=[];
  const client=adminClient(async(input,options)=>{
    assert.equal(options?.credentials,"same-origin");
    assert.equal(options.cache,"no-store");
    assert.equal(new Headers(options.headers).get("X-Tuvi-Account"),"1");
    sent.push([String(input),String(options.method),JSON.parse(String(options.body))]);
    return Response.json({channel,approved_samples:0,items:[]});
  });
  await client.rollback("goc",3,"Lỗi bảng");
  assert.deepEqual(sent,[["/v1/admin/releases/rollback","POST",{version:"goc",revision:3,reason:"Lỗi bảng"}]]);
});

test("S06 refuses path injection before any request", async () => {
  const client=adminClient(async()=>assert.fail("must not send"));
  for (const call of [client.release("../staff"),client.approve("x","","goc","a"),client.publish("",1,1,"a"),client.deletion("me")])
    await assert.rejects(call,AccountRequestError);
});

test("S06 explains known refusals and never shows text from the reply", async () => {
  const reply=(status:number,body:object)=>adminClient(async()=>Response.json(body,{status})).release(id);
  const failure=async(status:number,body:object)=>reply(status,body).then(()=>assert.fail(),(error:unknown)=>{
    assert.ok(error instanceof AdminRequestError);
    return error;
  });
  assert.match((await failure(403,{code:"SELF_APPROVAL"})).message,/không được tự duyệt/);
  assert.equal((await failure(403,{code:"MFA_REQUIRED"})).code,"MFA_REQUIRED");
  assert.match((await failure(422,{code:"RULE_INVALID",field:"tables.tu_hoa.Nhâm"})).message,/tables\.tu_hoa\.Nhâm/);
  assert.doesNotMatch((await failure(422,{code:"RULE_INVALID",field:"<b>x</b>"})).message,/<b>/);
  assert.doesNotMatch((await failure(503,{code:"X",message:"mật khẩu DB"})).message,/mật khẩu DB/);
});

test("S06 rejects a reply that lacks a field the screen decides on", async () => {
  const good={channel,approved_samples:0,items:[]};
  const read=(body:unknown)=>adminClient(async()=>Response.json(body)).releases();
  assert.deepEqual(await read(good),good);
  for (const bad of [{...good,approved_samples:undefined},{...good,channel:{...channel,revision:"3"}},
    {...good,items:[{id,version:"a",state:"published"}]},null])
    await assert.rejects(read(bad),AccountRequestError);
});

test("S06 builds the rule document with a twelve-letter brightness word", () => {
  const options={tu_hoa:"vn",hoa_linh:"vn"};
  assert.deepEqual(ruleDocument(options,[
    {table:"tu_hoa",row:"Nhâm",values:["Thiên Lương","Tử Vi","Tả Phù","Vũ Khúc"]},
    {table:"tu_hoa",row:"Canh",values:["Thái Dương","Vũ Khúc","Thái Âm","Thiên Đồng"]},
    {table:"brightness",row:"Thất Sát",values:[..."MVĐBHMVĐBHMV"]},
  ]),{options,tables:{
    tu_hoa:{"Nhâm":["Thiên Lương","Tử Vi","Tả Phù","Vũ Khúc"],"Canh":["Thái Dương","Vũ Khúc","Thái Âm","Thiên Đồng"]},
    brightness:{"Thất Sát":"MVĐBHMVĐBHMV"},
  }});
});

test("S06 names each Hóa in a diff", () => {
  assert.deepEqual(changeText({table:"tu_hoa",row:"Nhâm",before:["A","B","C","D"],after:["A","B","E","D"]}),
    ["Lộc A, Quyền B, Khoa C, Kỵ D","Lộc A, Quyền B, Khoa E, Kỵ D"]);
  assert.deepEqual(changeText({table:"brightness",row:"X",before:[],after:["M","V"]}),["Không có","M V"]);
});

test("S06 charts keep quiet days and round the scale up", () => {
  const days=everyDay([{day:"2026-03-01",requests:5,errors:1,preview:2,chart:1}],7,"2026-03-02");
  assert.equal(days.length,8);
  assert.deepEqual([days[0]?.day,days[7]?.day],["2026-02-23","2026-03-02"]);
  assert.deepEqual(days.map(item=>item.requests),[0,0,0,0,0,0,5,0]);
  assert.deepEqual([[],[0],[1],[3],[12],[501],[1000]].map(scaleTop),[1,1,1,5,20,1000,1000]);
  // 17:30 UTC is already the next day in Vietnam.
  assert.equal(today(new Date("2026-03-01T17:30:00Z")),"2026-03-02");
});
