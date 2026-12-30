import {readFileSync} from "node:fs";
import assert from "node:assert/strict";
import test from "node:test";
import {exampleDraft, initialDraft, leapAllowed, prepare, postPreview, removePreview, readPreview} from "./preview.ts";

function contract(name:string) {
  return JSON.parse(readFileSync(new URL(`../../../contracts/examples/${name}.json`,import.meta.url),"utf8"));
}
const draft = {...initialDraft, year:"2023",month:"4",day:"19",local:"22:59",sex:"female",target_year:"2027"};
const solar = {calendar:"solar",date:"2023-04-19",is_leap_month:false,
  time:{kind:"exact",local:"22:59"},zone:"Asia/Ho_Chi_Minh",system:"tuvi",sex:"female",target_year:2027};
const lunar = {year:2023,month:2,day:29,is_leap_month:true};
const id = crypto.randomUUID();
const response = {preview_id:id,solar:"2023-04-19",lunar,hour_branch:"hoi",time_precision:"exact",
  calendar_version:"vn-utc7-1900-2100-v1",rules_version:"tamhop-vn-0.1-dev",
  warnings:["Bản phát triển: lịch và quy tắc an sao chưa được chuyên gia đối chứng."],
  expires_at:"2030-01-01T00:00:00Z",can_create:true};

test("FR-03/07 separates optional context, skips empty fields and retains the entered time",()=>{
  assert.deepEqual(prepare(draft),{payload:solar});
  assert.deepEqual(prepare({...draft, nickname:" Thử ",work:"other",relationship:"single",kind:"estimated"}),
    {payload:{...solar,nickname:"Thử",context:{work:"other",relationship:"single"},time:{kind:"estimated",local:"22:59"}}});
  for (const [key,value] of [["nickname","a".repeat(61)],["sex",""],["target_year","202"],["target_year","2101"],
    ["target_year","1899"],["target_year","2021"],["calendar","other"]] as const)
    assert.equal(prepare({...draft,[key]:value}).issue?.field,key);
});

test("FR-04/09 catches only format errors and leaves the calendar to the server",()=>{
  for (const [patch,field] of [[{day:"31"},"day"],[{year:"2023",month:"2",day:"29"},"day"],
    [{year:"1900",month:"2",day:"29"},"day"],[{day:"0"},"day"],[{day:"1e1"},"day"],[{day:"32"},"day"],
    [{month:"13"},"month"],[{month:"0"},"month"],[{year:"202"},"year"],[{year:"1899"},"year"],
    [{year:"2101"},"year"]] as const)
    assert.equal(prepare({...draft,...patch}).issue?.field,field,JSON.stringify(patch));
  // Any real day from 1900 to 2100 is sent. The fixture years are no longer special.
  for (const [year,month,day] of [["1900","1","31"],["1968","02","29"],["1987","6","15"],["2000","2","29"],
    ["2024","02","10"],["2100","12","31"]] as const) {
    const target=String(Math.min(2100,Number(year)+30));
    assert.equal(prepare({...draft,year,month,day,target_year:target}).payload?.date,
      `${year}-${month.padStart(2,"0")}-${day.padStart(2,"0")}`);
  }
  const moon={...draft,calendar:"lunar",month:"02",day:"29",leap:true};
  assert.ok(leapAllowed(moon));
  assert.equal(leapAllowed({...moon,calendar:"solar"}),false);
  const {date,is_leap_month,...rest}=solar;
  assert.ok(date && !is_leap_month);
  assert.deepEqual(prepare(moon),{payload:{...rest,calendar:"lunar",lunar}});
  // Month lengths and leap months are the server's call: a 30th day and any leap month pass the form.
  for (const patch of [{day:"30"},{month:"3"},{year:"2000",target_year:"2000"},{month:"12",day:"30",leap:false},
    {year:"1900",target_year:"1900"},{year:"2100",target_year:"2100"}])
    assert.ok(prepare({...moon,...patch}).payload,JSON.stringify(patch));
  assert.deepEqual(prepare({...moon,month:"11",day:"30"}).payload?.lunar,{year:2023,month:11,day:30,is_leap_month:true});
  for (const [patch,field] of [[{day:"31"},"day"],[{month:"13"},"month"],[{year:"1899"},"year"]] as const)
    assert.equal(prepare({...moon,...patch}).issue?.field,field);
});

test("FR-09 allows a viewing year from the lunar birth year on",()=>{
  // A solar birth before Tết belongs to the previous lunar year. The server decides which.
  assert.ok(prepare({...draft,target_year:"2023"}).payload);
  assert.ok(prepare({...draft,month:"1",day:"10",target_year:"2022"}).payload);
  assert.equal(prepare({...draft,target_year:"2021"}).issue?.field,"target_year");
  const moon={...draft,calendar:"lunar",leap:false};
  assert.ok(prepare({...moon,target_year:"2023"}).payload);
  assert.equal(prepare({...moon,target_year:"2022"}).issue?.field,"target_year");
});

test("FR-05/06 accepts both Tý periods and distinguishes unknown and branch",()=>{
  for (const local of ["","24:00","01:60","9:1","23:5"," 23:00"])
    assert.equal(prepare({...draft,local}).issue?.field,"local");
  for (const local of ["23:00","23:59","00:00","00:59","01:00"])
    assert.deepEqual(prepare({...draft,local}).payload?.time,{kind:"exact",local});
  for (const branch of ["","ty","unknown"]) assert.equal(prepare({...draft,kind:"branch",branch}).issue?.field,"branch");
  for (const branch of ["ty_early","ty_late","suu","hoi"])
    assert.deepEqual(prepare({...draft,kind:"branch",branch}),{payload:{...solar,time:{kind:"branch",branch}}});
  assert.deepEqual(prepare({...draft,kind:"unknown"}),{payload:{...solar,time:{kind:"unknown"}}});
  assert.equal(prepare({...draft,kind:"other"}).issue?.field,"kind");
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

test("FR-08 reads the contract examples and any rule version the server names",()=>{
  const ok=contract("preview-ok");
  assert.deepEqual(readPreview(ok),ok);
  assert.equal(readPreview(ok)?.can_create,true);
  const unknown=contract("preview-unknown-hour");
  assert.deepEqual(readPreview(unknown),unknown);
  assert.equal(readPreview(unknown)?.can_create,false);
  for (const patch of [{rules_version:"next-rules_2.0"},{calendar_version:"another calendar"},
    {hour_branch:"ty_late",warnings:["Bản phát triển","Giờ Tý muộn: an sao theo ngày hôm sau."]},
    {hour_branch:"ty_early"},{time_precision:"estimated"},{time_precision:"branch"},{can_create:false},
    {solar:"1900-01-31",lunar:{year:1900,month:1,day:1,is_leap_month:false}},
    {solar:"2100-12-31",lunar:{year:2100,month:12,day:1,is_leap_month:false}},
    {lunar:{year:2020,month:4,day:30,is_leap_month:true}}])
    assert.ok(readPreview({...response,...patch}),JSON.stringify(patch));
});

test("FR-08 rejects malformed replies, reflects no network error details",async()=>{
  for (const patch of [{preview_id:"x"},{preview_id:"A".repeat(8)+id.slice(8)},{solar:"2023-04-31"},{solar:"1899-12-31"},
    {solar:20230419},{hour_branch:"ty"},{hour_branch:null},{time_precision:"guess"},
    {time_precision:"unknown"},{time_precision:"unknown",hour_branch:null},
    {lunar:{...lunar,day:31}},{lunar:{...lunar,month:13}},{lunar:{...lunar,year:1899}},{lunar:{...lunar,is_leap_month:1}},
    {lunar:null},{warnings:[5]},{warnings:[]},{warnings:[" "]},{warnings:"none"},{expires_at:"tomorrow"},
    {expires_at:"2030-01-01"},{rules_version:"bad version!"},{rules_version:""},{rules_version:7},
    {calendar_version:" "},{can_create:"yes"},{can_create:undefined}])
    assert.equal(readPreview({...response,...patch}),null,JSON.stringify(patch));
  assert.equal(readPreview(null),null);
  for (const reply of [{...response,warnings:[]},{nothing:true}]) {
    const result=await postPreview(solar,async()=>Response.json(reply));
    assert.equal(result.issue?.field,"body");
  }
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
    [{...solar,time:{kind:"unknown"}},{}],
  ] as const) {
    const result=await postPreview(payload,async()=>Response.json({...response,...patch}));
    assert.equal(result.issue?.field,"body");
  }
});

test("FR-04 shows the server's 422 message on the field it concerns",async()=>{
  const moon={...solar,calendar:"lunar",lunar};
  const plain={...moon,lunar:{...lunar,is_leap_month:false}};
  const branch={...solar,time:{kind:"branch",branch:"ty_late"}};
  const unknown={...solar,time:{kind:"unknown"}};
  const example=contract("preview-422");
  const cases:[Record<string,unknown>,Record<string,unknown>,string][]=[
    [solar,example,"day"],
    [solar,{code:"UNSUPPORTED_DATE",field:"date",message:"Lịch hỗ trợ ngày sinh từ 31/01/1900 đến 31/12/2100."},"year"],
    [moon,{code:"INVALID_DATE",field:"lunar",message:"Tháng nhuận này không tồn tại trong năm đã chọn."},"leap"],
    [plain,{code:"INVALID_DATE",field:"lunar",message:"Tháng âm này chỉ có 29 ngày."},"day"],
    [moon,{code:"UNSUPPORTED_DATE",field:"lunar",message:"Lịch hỗ trợ ngày sinh từ 31/01/1900 đến 31/12/2100."},"year"],
    [solar,{code:"VALIDATION_ERROR",field:"target_year",message:"Năm xem phải từ năm sinh âm lịch 2023 và không quá 120 tuổi."},"target_year"],
    [solar,{code:"INVALID_TIME",field:"time",message:"Hãy kiểm tra giờ sinh hoặc chọn chưa biết giờ."},"local"],
    [branch,{code:"UNSUPPORTED_DATE",field:"time",message:"Lịch hỗ trợ ngày sinh từ 31/01/1900 đến 31/12/2100."},"branch"],
    [unknown,{code:"INVALID_TIME",field:"time",message:"Hãy kiểm tra giờ sinh hoặc chọn chưa biết giờ."},"kind"],
    [solar,{code:"VALIDATION_ERROR",field:"sex",message:"Hãy chọn giới tính."},"sex"],
    [solar,{code:"VALIDATION_ERROR",field:"nickname",message:"Biệt danh cần từ 1 đến 60 ký tự."},"nickname"],
    [solar,{code:"VALIDATION_ERROR",field:"context",message:"Hãy kiểm tra bối cảnh đã chọn."},"work"],
    [solar,{code:"VALIDATION_ERROR",field:"body",message:"Thông tin có trường không được hỗ trợ."},"body"],
  ];
  for (const [payload,body,field] of cases) {
    const result=await postPreview(payload,async()=>Response.json(body,{status:422}));
    assert.deepEqual(result,{issue:{field,message:body.message}},JSON.stringify(body));
  }
  // An unknown field or an empty message falls back to the generic notice.
  for (const body of [{code:"INVALID_DATE",field:"secret",message:"private"},{code:"INVALID_DATE",field:"date",message:" "},
    {code:"INVALID_DATE",field:["date"],message:"private"}]) {
    const result=await postPreview(solar,async()=>Response.json(body,{status:422}));
    assert.equal(result.issue?.field,"body");
    assert.doesNotMatch(result.issue?.message??"",/private/);
  }
  for (const status of [403,410]) {
    const result=await postPreview(solar,async()=>Response.json({message:"private"},{status}));
    assert.equal(result.issue?.field,"body");
    assert.doesNotMatch(result.issue?.message??"",/private/);
  }
});

test("FR-13 follows the server's can_create for any matching input",async()=>{
  const ok=contract("preview-ok");
  const input=contract("preview-solar");
  const send=async()=>Response.json(ok);
  assert.deepEqual(await postPreview({...input,nickname:"Test",context:{work:"other"}},send),{preview:ok});
  // Sex, viewing year and the calendar entered do not gate the chart any more.
  for (const patch of [{sex:"male"},{target_year:2090},{time:{kind:"exact",local:"02:59"}}])
    assert.deepEqual(await postPreview({...input,...patch},send),{preview:ok});
  assert.deepEqual(await postPreview(contract("preview-lunar"),send),{preview:ok});
  const unknown=contract("preview-unknown-hour");
  const result=await postPreview({...input,time:{kind:"unknown"}},async()=>Response.json(unknown));
  assert.equal(result.preview?.can_create,false);
  // A reply that claims a chart without a birth hour is not accepted.
  assert.equal(readPreview({...unknown,can_create:true}),null);
});

test("FR-13 fills only a blank draft and matches the solar example without submitting",()=>{
  const example=exampleDraft({...initialDraft});
  assert.ok(example);
  assert.deepEqual(prepare(example),{payload:contract("preview-solar")});
  for (const key of Object.keys(initialDraft))
    assert.equal(exampleDraft({...initialDraft,[key]:key==="leap"?true:"changed"}),null);
});
