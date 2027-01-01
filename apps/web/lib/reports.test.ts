import assert from "node:assert/strict";
import test from "node:test";
import broken from "../../../contracts/examples/report-failed.json" with {type:"json"};
import finished from "../../../contracts/examples/report-ready.json" with {type:"json"};
import library from "../../../contracts/examples/report-templates.json" with {type:"json"};
import listed from "../../../contracts/examples/reports.json" with {type:"json"};
import wanted from "../../../contracts/examples/report-create.json" with {type:"json"};
import writes from "../../../contracts/examples/report-writing.json" with {type:"json"};
import {AccountRequestError} from "./accounts.ts";
import {RefusedError} from "./readings.ts";
import {contentGroups,downloadPath,followReport,isOngoing,leftText,mailText,needsText,outlookOf,reportClient,reportPath,
  sectionName,sizeText,stateNames,stateText,toWrite,type Report,type ReportBoard} from "./reports.ts";

const board=listed as unknown as ReportBoard;
const writing=writes as unknown as Report;
const ready=finished as unknown as Report;
const failed=broken as unknown as Report;
const expired={...ready,state:"expired",file:null} as Report;
const stopped={...ready,state:"stopped",reason:"returned",file:null} as Report;
const {profile_id:profile,year}=wanted;
const client=(body:unknown,status=200)=>reportClient(async()=>Response.json(body,{status}));
const status=(wrong:number)=>(error:AccountRequestError)=>error.status===wrong;
const brief=(value:unknown)=>JSON.stringify(value)?.slice(0,120);

test("FR-65 FR-67 uses one path for each step, and sends what the contract names",async()=>{
  const sent:[string,string|undefined,unknown,string|null][]=[];
  const replies:unknown[]=[board,writing,ready,writing,ready];
  const api=reportClient(async(input,options)=>{
    const {method,body,headers}=options!;
    sent.push([String(input),method,body && JSON.parse(String(body)),new Headers(headers).get("X-Tuvi-Account")]);
    return Response.json(replies.shift());
  });
  assert.deepEqual(await api.board(profile),board);
  assert.deepEqual(await api.create(profile,year),writing);
  assert.deepEqual(await api.read(ready.id),ready);
  assert.deepEqual(await api.resume(writing.id),writing);
  assert.deepEqual(await api.mail(ready.id),ready);
  assert.deepEqual(sent,[
    [`/v1/profiles/${profile}/reports`,"GET",undefined,null],
    ["/v1/reports","POST",wanted,"1"],
    [`/v1/reports/${ready.id}`,"GET",undefined,null],
    [`/v1/reports/${writing.id}/resume`,"POST",{},"1"],
    [`/v1/reports/${ready.id}/mail`,"POST",{},"1"],
  ]);
  for (const call of [()=>api.board("../me"),()=>api.create("x",year),()=>api.read("x"),()=>api.resume("x"),()=>api.mail("x"),
    async()=>downloadPath("../me")]) await assert.rejects(call,status(422));
  assert.equal(sent.length,5);
  // Addresses hold the ID of the report alone: no name, no year, no code.
  assert.equal(reportPath(ready.id),`/bao-cao/${ready.id}`);
  assert.equal(downloadPath(ready.id),`/v1/reports/${ready.id}/download`);
});

test("FR-65 takes a missing list for no reports here, and nothing else",async()=>{
  assert.equal(await client({code:"NOT_FOUND"},404).board(profile),null);
  await assert.rejects(client({code:"NOT_FOUND"},404).read(ready.id),status(404));
  await assert.rejects(client({},503).board(profile),status(503));
  await assert.rejects(reportClient(async()=>{throw new TypeError("offline");}).board(profile),status(0));
});

test("FR-65 shows no list that is half there",async()=>{
  const [section]=board.sections;
  const [item]=board.items;
  const withSection=(patch:object)=>({...board,sections:[{...section,...patch}]});
  const withItem=(patch:object)=>({...board,items:[{...item,...patch}]});
  for (const wrong of [null,{...board,available:undefined},{...board,consent:"yes"},{...board,state:"paused"},{...board,sections:[]},
    {...board,years:null},{...board,years:{...board.years,default:1989}},{...board,years:{first:2100,last:1990,default:2027}},
    {...board,years:{...board.years,last:2101}},{...board,years:{...board.years,first:1990.5}},
    withSection({id:"than"}),withSection({name:" "}),withSection({kind:"other"}),withSection({written:null}),
    withItem({id:"1"}),withItem({code:"TVA7KQ2M9XC"}),withItem({code:"TVP0000"}),withItem({year:1899}),withItem({state:"lost"}),
    withItem({reason:"other"}),withItem({late:1}),withItem({total:0}),withItem({done:4}),withItem({done:-1}),
    withItem({created_at:"yesterday"})])
    await assert.rejects(client(wrong).board(profile),status(502),brief(wrong));
});

test("FR-67 FR-68 shows no report whose parts do not fit together",async()=>{
  const file=ready.file!;
  const mail=ready.mail!;
  const [first,...rest]=ready.sections;
  for (const right of [writing,ready,failed,expired,stopped,{...ready,mail:null},{...writing,seconds_left:null},
    {...expired,reason:"source_revoked"},{...ready,versions:{...ready.versions,knowledge:null}}])
    assert.deepEqual(await client(right).read(ready.id),right);
  for (const wrong of [null,{...ready,state:"done"},
    // A file is there when the report is ready, and only then.
    {...ready,file:null},{...writing,file},{...expired,file},
    {...ready,file:{...file,bytes:0}},{...ready,file:{...file,pages:0}},{...ready,file:{...file,expires_at:null}},
    // Every reason belongs to one state.
    {...failed,reason:null},{...failed,reason:"consent"},{...ready,reason:"build"},{...writing,reason:"section"},
    {...stopped,reason:null},{...stopped,reason:"damaged"},{...expired,reason:"replaced"},
    {...ready,finished_at:null},{...writing,finished_at:ready.finished_at},
    {...ready,profile:{id:"x",name:"A"}},{...ready,profile:{...ready.profile,name:""}},
    {...ready,sections:[]},{...ready,sections:[{...first,state:"lost"},...rest]},
    {...ready,sections:[{...first,state:null},...rest]},{...ready,sections:[{...first,kind:"thin"},...rest]},
    {...writing,seconds_left:0},{...writing,seconds_left:"130"},
    {...ready,mail:{...mail,state:"lost"}},{...ready,mail:{...mail,resends_left:-1}},{...ready,mail:undefined},
    {...ready,versions:{...ready.versions,template:""}}])
    await assert.rejects(client(wrong).read(ready.id),status(502),brief(wrong));
});

test("FR-66 gives every refusal a sentence of its own",async()=>{
  const told=async(call:Promise<unknown>,code:string)=>{
    const error=await call.then(()=>assert.fail("must refuse"),(failure:unknown)=>failure);
    assert.ok(error instanceof RefusedError);
    assert.equal(error.code,code);
    return error.message;
  };
  const seen=new Set<string>();
  for (const [code,number,words] of [["PAYMENT_REQUIRED",402,/mua trọn.*đủ mọi phần/],["CONSENT_REQUIRED",403,/đồng ý/],
    ["YEAR_OUT_OF_RANGE",422,/năm/],["AI_OFF",503,/tạm tắt/],["AI_BUDGET_REACHED",503,/mức chi/],
    ["NO_TURNS_LEFT",429,/24 giờ/],["NOT_ENOUGH_EVIDENCE",409,/câu sách/],["TOO_MANY_REPORTS",429,/báo cáo.*24 giờ/],
    ["REPORT_GONE",409,/báo cáo mới/],["REPORT_NOT_READY",409,/chưa tải được/],["TOO_MANY_MAILS",429,/gửi lại/],
    ["NOT_FOUND",404,/Không tìm thấy báo cáo/]] as const) {
    const text=await told(client({code},number).resume(ready.id),code);
    assert.match(text,words);
    assert.ok(!seen.has(text),text);
    seen.add(text);
  }
  // Asked for from a chart, what is missing is the chart.
  assert.match(await told(client({code:"NOT_FOUND"},404).create(profile,year),"NOT_FOUND"),/lá số/);
  // The reply never chooses the words.
  assert.equal(await told(client({code:"<b>x</b>"},503).resume(ready.id),"<b>x</b>"),new AccountRequestError(503).message);
});

test("FR-65 says before the button what would be written and why it cannot be",()=>{
  assert.deepEqual(toWrite(board),[]);
  assert.equal(outlookOf(board),"ready");
  const unwritten={...board,sections:board.sections.map(item=>item.id==="quan_loc"?{...item,written:false}:item)};
  assert.deepEqual(toWrite(unwritten).map(item=>item.id),["quan_loc"]);
  assert.equal(outlookOf(unwritten),"writes");
  for (const state of ["off","budget"] as const) {
    assert.equal(outlookOf({...unwritten,state}),state);
    // Everything is written, so nobody has to ask the AI.
    assert.equal(outlookOf({...board,state}),"ready");
  }
  assert.equal(outlookOf({...board,sections:board.sections.filter(item=>item.kind!=="article")}),"nothing");
});

test("FR-65 sorts the contents by what each section will be, and loses none",()=>{
  const groups=contentGroups(board.sections);
  assert.deepEqual(groups.map(group=>[group.label,group.items.length]),[["Đã có bài",3],["Sách chưa nói đủ nên không luận",10],
    ["Trang không luận vì nói về bệnh",1],["Chưa mở",1]]);
  const some=board.sections.map(item=>item.id==="menh"?{...item,written:false}:item);
  assert.deepEqual(contentGroups(some)[1]!.items.map(sectionName),["Cung Mệnh"]);
  assert.match(contentGroups(some)[1]!.label,/Chưa viết.*sẽ được viết/);
  assert.equal(contentGroups(some).flatMap(group=>group.items).length,board.sections.length);
  // On the page of a report the articles have rows of their own.
  assert.deepEqual(contentGroups(ready.sections.filter(item=>item.kind!=="article")).map(group=>group.items.length),[10,1,1]);
});

test("FR-67 asks again while something can still change, and then stops",()=>{
  assert.deepEqual([writing,{...writing,state:"waiting" as const},{...writing,state:"checking" as const},ready,failed,expired,stopped]
    .map(isOngoing),[true,true,true,false,false,false,false]);
  assert.ok(followReport(writing)>=2000);
  assert.equal(followReport(ready),0);
  assert.ok(followReport({...ready,mail:{...ready.mail!,state:"sending"}})>=2000);
  // The mail of a report that stopped or waits for somebody goes nowhere by itself.
  for (const still of [failed,expired,{...stopped,mail:{...ready.mail!,state:"held" as const}},{...ready,mail:null}])
    assert.equal(followReport(still),0);
});

test("FR-67 says how long in plain words, and only when it was measured",()=>{
  assert.equal(leftText(null),null);
  for (const [seconds,words] of [[1,"chưa tới 1 phút"],[59,"chưa tới 1 phút"],[60,"khoảng 1 phút"],[130,"khoảng 3 phút"],
    [3540,"khoảng 59 phút"],[3541,"khoảng 1 giờ"],[4300,"khoảng 1 giờ 20 phút"],[7000,"khoảng 2 giờ"]] as const)
    assert.equal(leftText(seconds),words,String(seconds));
});

test("FR-67 names every state and every reason",()=>{
  assert.equal(new Set(Object.values(stateNames)).size,7);
  assert.equal(stateText(writing),"Đang viết, đã xong 1/3 bài");
  assert.equal(stateText(ready),"Sẵn sàng để tải");
  const seen=new Set<string>();
  for (const report of [failed,{...failed,reason:"build"},{...failed,reason:"damaged"},expired,{...expired,reason:"source_revoked"},
    stopped,{...stopped,reason:"consent"},{...stopped,reason:"replaced"}] as Report[]) {
    const text=needsText(report)!;
    assert.ok(text && !seen.has(text),text);
    seen.add(text);
  }
  assert.equal(needsText(ready),null);
  assert.equal(needsText(writing),null);
});

test("FR-68 FR-69 says what the file is and where the mail is",()=>{
  assert.equal(sizeText(284113),"278 KB");
  assert.equal(sizeText(1),"1 KB");
  assert.equal(sizeText(1572864),"1,5 MB");
  const mail=ready.mail!;
  const said=(["none","held","sending","sent","failed"] as const).map(state=>mailText({...mail,state}));
  assert.equal(new Set(said).size,5);
  assert.match(mailText(mail),/09:06/);
  // A mail that did not arrive takes nothing away from the file.
  assert.match(mailText({...mail,state:"failed"}),/vẫn tải được/);
});

test("FR-71 reads the templates, and asks for the first one as before",async()=>{
  assert.deepEqual(await client(library).templates(),library.templates);
  assert.equal(await client({code:"NOT_FOUND"},404).templates(),null);
  for (const wrong of [{templates:[]},{templates:[{...library.templates[0],id:"bao-cao-9"}]},
    {templates:[{...library.templates[0],systems:["khac"]}]}])
    await assert.rejects(client(wrong).templates(),status(502),brief(wrong));
  const sent:unknown[]=[];
  const api=reportClient(async(_,options)=>{
    sent.push(JSON.parse(String(options!.body)));
    return Response.json(writing);
  });
  await api.create(profile,year,undefined,"bao-cao-1");
  await api.create(profile,year,undefined,"song-he-1");
  assert.deepEqual(sent,[wanted,{...wanted,template:"song-he-1"}]);
});

test("FR-52 says why the report of both systems is refused, and what still works",async()=>{
  for (const code of ["TERM_BOUNDARY","BAT_TU_UNSUPPORTED"]) {
    const error=await client({code},409).create(profile,year,undefined,"song-he-1")
      .then(()=>assert.fail("must refuse"),(failure:unknown)=>failure);
    assert.ok(error instanceof RefusedError);
    assert.match(error.message,/Trọn lá số/);
  }
});
