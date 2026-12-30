import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import test from "node:test";
import {exampleDraft, initialDraft, leapAllowed, prepare, postPreview, removePreview, readPreview} from "./preview.ts";

const draft = {...initialDraft, year:"2023",month:"4",day:"19",local:"22:59",sex:"female",target_year:"2027"};
const solar = {calendar:"solar",date:"2023-04-19",is_leap_month:false,
  time:{kind:"exact",local:"22:59"},zone:"Asia/Ho_Chi_Minh",system:"tuvi",sex:"female",target_year:2027};
const lunar = {year:2023,month:2,day:29,is_leap_month:true};
const id = crypto.randomUUID();
const response = {preview_id:id,solar:"2023-04-19",lunar,hour_branch:"hoi",time_precision:"exact",
  calendar_version:"test",rules_version:"pending-d03",warnings:[],expires_at:"2030-01-01T00:00:00Z",can_create:false};

test("FR-03/07 separates optional context, skips empty fields and retains the entered time",()=>{
  assert.deepEqual(prepare(draft),{payload:solar});
  assert.deepEqual(prepare({...draft, nickname:" Thử ",work:"other",relationship:"single",kind:"estimated"}),
    {payload:{...solar,nickname:"Thử",context:{work:"other",relationship:"single"},time:{kind:"estimated",local:"22:59"}}});
  for (const [key,value] of [["nickname","a".repeat(61)],["sex",""],["target_year","202"],["target_year","2101"]] as const)
    assert.equal(prepare({...draft,[key]:value}).issue?.field,key);
});
test("FR-04/09 validates real days and the two test years without converting calendars",()=>{
  for (const patch of [{day:"31"}, {year:"2022"}, {year:"2000",month:"2",day:"4"},
    {year:"2024",month:"2",day:"10"}, {day:"1e1"}, {month:"13"}])
    assert.ok(prepare({...draft,...patch}).issue);
  for (const patch of [{year:"2000",month:"2",day:"29"}, {year:"2001",month:"1",day:"23"},
    {year:"2024",month:"02",day:"09"}]) assert.ok(prepare({...draft,...patch}).payload);
  const moon={...draft,calendar:"lunar",month:"02",day:"29",leap:true};
  assert.ok(leapAllowed(moon));
  assert.equal(leapAllowed({...moon,calendar:"solar"}),false);
  const {date,is_leap_month,...rest}=solar;
  assert.ok(date && !is_leap_month);
  assert.deepEqual(prepare(moon),{payload:{...rest,calendar:"lunar",lunar}});
  assert.ok(prepare({...moon,day:"30",leap:false}).payload);
  for (const patch of [{day:"30"},{month:"3"},{year:"2000"},{month:"1",day:"30",leap:false}])
    assert.ok(prepare({...moon,...patch}).issue);
});
test("FR-05/06 blocks both Tý periods and distinguishes unknown and branch",()=>{
  for (const local of ["","23:00","00:00","00:59","24:00","01:60","9:1"])
    assert.equal(prepare({...draft,local}).issue?.field,"local");
  assert.ok(prepare({...draft,local:"01:00"}).payload);
  for (const branch of ["","ty_early","ty_late"]) assert.equal(prepare({...draft,kind:"branch",branch}).issue?.field,"branch");
  assert.deepEqual(prepare({...draft,kind:"branch",branch:"suu"}),{payload:{...solar,time:{kind:"branch",branch:"suu"}}});
  assert.deepEqual(prepare({...draft,kind:"unknown"}),{payload:{...solar,time:{kind:"unknown"}}});
});
test("FR-08 sends guest POSTs with an opaque id only in the delete body",async()=>{
  const send:typeof fetch = async (path,init)=>{
    assert.equal(init?.method,"POST");
    assert.equal(init?.credentials,"same-origin");
    assert.equal(init?.cache,"no-store");
    assert.equal(init?.redirect,"error");
    assert.equal(new Headers(init?.headers).get("X-Tuvi-Preview"),"1");
    assert.equal(new Headers(init?.headers).get("Content-Type"),"application/json");
    const deleting = path === "/v1/charts/preview/delete";
    assert.ok(deleting || path === "/v1/charts/preview");
    assert.deepEqual(JSON.parse(String(init?.body)),deleting ? {preview_id:id} : solar);
    return Response.json(deleting ? {deleted:true} : response);
  };
  assert.deepEqual(await postPreview(solar,send),{preview:response});
  assert.equal(await removePreview(id,send),"deleted");
  for (const status of [404,410,503]) assert.equal(await removePreview(id,async()=>new Response(null,{status})),status===503?"failed":"gone");
});
test("FR-08 rejects malformed replies, reflects no network error details",async()=>{
  for (const patch of [{preview_id:"x"},{solar:"2023-04-31"},{can_create:true},{hour_branch:"ty_late"},
    {lunar:{...lunar,day:30}},{warnings:[5]},{expires_at:"tomorrow"}]) assert.equal(readPreview({...response,...patch}),null);
  const {issue}=await postPreview(solar,async()=>Response.json({message:"private"},{status:503}));
  assert.equal(issue?.field,"body");
  assert.doesNotMatch(issue?.message??"",/private/);
});
test("FR-08 refuses a confirmation for different inputs",async()=>{
  const moon={...solar,calendar:"lunar",lunar};
  for (const [payload,patch] of [
    [solar,{solar:"2023-04-18"}],
    [moon,{lunar:{...lunar,is_leap_month:false}}],
    [moon,{lunar:{...lunar,day:28}}],
    [solar,{time_precision:"estimated"}],
    [{...solar,time:{kind:"branch",branch:"suu"}},{time_precision:"branch",hour_branch:"hoi"}],
  ] as const) {
    const result=await postPreview(payload,async()=>Response.json({...response,...patch}));
    assert.equal(result.issue?.field,"body");
  }
});

test("FR-13 only enables a matching, explicitly enabled and labelled example",async()=>{
  const input={...solar,date:"2023-01-22",time:{kind:"exact",local:"01:00"}};
  const example={...response,solar:input.date,lunar:{year:2023,month:1,day:1,is_leap_month:false},
    calendar_version:"vn-fixture-2000-2023-v1",hour_branch:"suu",can_create:true,rules_version:"fixture-s03-v1",warnings:["Mẫu tổng hợp"]};
  const send=async()=>Response.json(example);
  assert.deepEqual(await postPreview({...input,nickname:"Test",context:{work:"other"}},send),{preview:example});
  for (const patch of [{can_create:false},{rules_version:"pending-d03"},{warnings:[]},{warnings:[" "]},
    {calendar_version:"other"},{expires_at:"2030-01-01"},{preview_id:"A".repeat(8)+id.slice(8)},
    {hour_branch:"dan"},{lunar:{...example.lunar,day:2}}])
    assert.equal(readPreview({...example,...patch}),null);
  for (const patch of [{sex:"male"},{target_year:2028},{time:{kind:"exact",local:"01:01"}},
    {calendar:"lunar",lunar:example.lunar}])
    assert.ok((await postPreview({...input,...patch},send)).issue);
});

test("FR-13 fills only a blank draft and matches the solar fixture without submitting",()=>{
  const file=new URL("../../../contracts/examples/preview-solar.json",import.meta.url);
  const example=exampleDraft({...initialDraft});
  assert.ok(example);
  assert.deepEqual(prepare(example),{payload:JSON.parse(readFileSync(file,"utf8"))});
  for (const key of Object.keys(initialDraft))
    assert.equal(exampleDraft({...initialDraft,[key]:key==="leap"?true:"changed"}),null);
});
