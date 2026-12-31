import assert from "node:assert/strict";
import test from "node:test";
import create from "../../../contracts/examples/ticket-create.json" with {type:"json"};
import created from "../../../contracts/examples/ticket-created.json" with {type:"json"};
import status from "../../../contracts/examples/ticket-status.json" with {type:"json"};
import ticket from "../../../contracts/examples/ticket.json" with {type:"json"};
import tickets from "../../../contracts/examples/tickets.json" with {type:"json"};
import {AccountRequestError} from "./accounts.ts";
import {AdminRequestError} from "./admin.ts";
import {birthLines,deskClient,madeWith} from "./ticket-desk.ts";
import {answerText,kindNames,stateNames,ticketClient,tidy,type Report} from "./tickets.ts";

const chart="00000000-0000-4000-8000-000000000003";
const report:Report={kind:"chart_wrong",message:create.message,about:{chart},share:true};
type Sent=[string,RequestInit|undefined];
function wired(body:unknown,code=200) {
  const sent:Sent[]=[];
  const send:typeof fetch=async(input,options)=>{
    sent.push([String(input),options]);
    return Response.json(body,{status:code});
  };
  return {sent,api:ticketClient(send),desk:deskClient(send)};
}
const said=([,options]:Sent)=>JSON.parse(String(options?.body)) as unknown;
async function refused(request:Promise<unknown>) {
  try {
    await request;
  } catch (error) {
    assert.ok(error instanceof AccountRequestError);
    return error.message;
  }
  return assert.fail("must refuse");
}

test("FR-72 sends exactly what the contract names, under a key",async()=>{
  const {sent,api}=wired(created,201);
  assert.deepEqual(await api.send(report,"key-1"),{code:created.code,help:false});
  const [path,options]=sent[0]!;
  assert.equal(path,"/v1/tickets");
  assert.equal(options?.method,"POST");
  const headers=new Headers(options?.headers);
  assert.equal(headers.get("Idempotency-Key"),"key-1");
  assert.equal(headers.get("X-Tuvi-Preview"),"1");
  assert.equal(headers.get("X-Tuvi-Account"),null);
  assert.deepEqual(said(sent[0]!),create);
});

test("FR-32 ties a report on an article to that article, and shares nothing unasked",async()=>{
  const {sent,api}=wired(created,201);
  await api.send({kind:"useful",message:"",about:{reading:chart},share:false},"k");
  await api.send({kind:"unclear",message:"x",about:{reading:chart},share:true},"k");
  await api.send({kind:"privacy",message:"x",about:null,share:false},"k");
  const none={share_excerpt:false,share_birth:false};
  assert.deepEqual(sent.map(said),[
    {kind:"useful",message:"",about:{reading_id:chart},...none},
    {kind:"unclear",message:"x",about:{reading_id:chart},...none,share_excerpt:true},
    {kind:"privacy",message:"x",about:null,...none},
  ]);
});

test("FR-72 offers help beside the code when the server says so",async()=>{
  assert.deepEqual(await wired({...created,need_help:true},201).api.send(report,"k"),{code:created.code,help:true});
  // Whatever is odd about the offer, the code is shown: it is there only once.
  assert.deepEqual(await wired({...created,need_help:"x"},201).api.send(report,"k"),{code:created.code,help:false});
});

test("FR-72 looks a ticket up with the code in the body, never in the address",async()=>{
  const {sent,api}=wired(status);
  assert.deepEqual(await api.look(created.code),status);
  assert.equal(sent[0]![0],"/v1/tickets/lookup");
  assert.deepEqual(said(sent[0]!),{code:created.code});
  for (const wrong of [null,{},{...status,state:"done"},{...status,answer:3},{...status,kind:"x"}])
    await assert.rejects(wired(wrong).api.look("x"));
  for (const wrong of [null,{},{code:7},{code:"<b>"}]) await assert.rejects(wired(wrong,201).api.send(report,"k"));
});

test("FR-72 says calmly why a report was not taken",async()=>{
  const why=(code:number,name:string)=>refused(wired({code:name,request_id:chart},code).api.send(report,"k"));
  assert.match(await why(404,"NOT_FOUND"),/đang tắt/);
  assert.match(await why(404,"ABOUT_NOT_FOUND"),/không còn thấy/);
  assert.match(await why(429,"TOO_MANY_TICKETS"),/5 phiếu/);
  assert.match(await why(429,"TICKETS_FULL_TODAY"),/ngày mai/);
  assert.match(await why(422,"VALIDATION_ERROR"),/1\.000/);
  assert.match(await why(503,"DEPENDENCY_UNAVAILABLE"),/Thử lại|thử lại/);
  assert.match(await refused(wired({code:"TICKET_NOT_FOUND"},404).api.look("x")),/Không có phiếu/);
  assert.match(await refused(wired({code:"TOO_MANY_LOOKUPS"},429).api.look("x")),/15 phút/);
  // An edge that answers with a page of its own, and no answer at all.
  const page=ticketClient(async()=>new Response("<html>",{status:404}));
  assert.match(await refused(page.look("x")),/đang tắt/);
  assert.match(await refused(ticketClient(()=>Promise.reject(new Error("x"))).look("x")),/mạng/);
  // Nothing a reply carries is shown as it came.
  assert.doesNotMatch(await why(400,"<script>"),/script/);
});

test("FR-32 somebody who only pressed Hữu ích is not told about tickets",async()=>{
  const thanks:Report={kind:"useful",message:"",about:{reading:chart},share:false};
  for (const code of ["TOO_MANY_TICKETS","TICKETS_FULL_TODAY"]) {
    const why=await refused(wired({code,request_id:chart},429).api.send(thanks,"k"));
    assert.match(why,/Hữu ích/);
    assert.doesNotMatch(why,/phiếu/);
  }
  // Everything else is said as for a report.
  assert.match(await refused(wired({code:"NOT_FOUND"},404).api.send(thanks,"k")),/đang tắt/);
});

test("FR-72 says that a message of spaces is empty, before anything is sent",async()=>{
  const {sent,api}=wired(created,201);
  for (const message of [""," \n\t "]) {
    const why=await refused(api.send({...report,message},"k"));
    assert.match(why,/trống/);
    assert.doesNotMatch(why,/1\.000/);
  }
  assert.equal(sent.length,0);
  await api.send({kind:"useful",message:"",about:{reading:chart},share:false},"k");
  assert.equal(sent.length,1);
});

test("FR-72 cleans pasted text so that the server can take it",()=>{
  assert.equal(tidy(" Dòng\u00a0một\r\nDòng\thai\u200b \n"),"Dòng một\nDòng hai");
  assert.equal(tidy("Tiếng Việt đủ dấu: ngã, hỏi, nặng"),"Tiếng Việt đủ dấu: ngã, hỏi, nặng");
  assert.equal(tidy("\u0000\u2028"),"");
});

test("FR-72 tells the sender where a ticket stands",()=>{
  const at=(state:keyof typeof stateNames,answer:string|null=null)=>answerText({...status,kind:"site",state,answer});
  assert.equal(at("answered","Đã sửa."),null);
  assert.match(at("open")!,/Chưa có/);
  assert.match(at("in_progress")!,/Chưa có/);
  // Answered and nothing there: it was erased, after 90 days or because somebody asked.
  assert.match(at("answered")!,/90 ngày.*yêu cầu/);
  assert.match(at("closed")!,/không có câu trả lời/);
  assert.equal(Object.keys(kindNames).length,8);
});

test("FR-72 staff find by state and by the start of a code only",async()=>{
  const {sent,desk}=wired(tickets);
  assert.deepEqual(await desk.list("open",""),tickets);
  await desk.list("",created.code.toLowerCase());
  await desk.list("closed","wxyz");
  await desk.list("","");
  assert.deepEqual(sent.map(([path])=>path),["/v1/admin/tickets?state=open","/v1/admin/tickets?code=ABCD",
    "/v1/admin/tickets?state=closed&code=WXYZ","/v1/admin/tickets"]);
  await assert.rejects(desk.list("","ab"),/bốn ký tự/);
  await assert.rejects(desk.list("","O0I1"),/bốn ký tự/);
});

test("FR-72 staff answer the version they have read",async()=>{
  const {sent,desk}=wired(ticket);
  assert.deepEqual(await desk.read(ticket.id),ticket);
  await desk.change(ticket.id,{state:"answered",answer:"Đã sửa.",revision:1});
  assert.deepEqual(sent.map(([path,options])=>`${options?.method} ${path}`),
    [`GET /v1/admin/tickets/${ticket.id}`,`PUT /v1/admin/tickets/${ticket.id}`]);
  assert.deepEqual(said(sent[1]!),{state:"answered",answer:"Đã sửa.",revision:1});
  assert.equal(new Headers(sent[1]![1]?.headers).get("X-Tuvi-Account"),"1");
  await assert.rejects(desk.read("../staff"));
  for (const wrong of [{...ticket,revision:undefined},{...ticket,shared:"name"},{...ticket,made_with:null}])
    await assert.rejects(wired(wrong).desk.read(ticket.id));
  const late=wired({code:"TICKET_CHANGED",request_id:chart},409).desk.read(ticket.id);
  await assert.rejects(late,(error:unknown)=>error instanceof AdminRequestError && /Người khác/.test(error.message));
});

test("FR-72 what it was made with reads as words, also for a palace this page does not know",()=>{
  assert.deepEqual(madeWith({...ticket.made_with,palace:"quan_loc",reader:"gia-lap"}),
    [["Quy tắc",ticket.made_with.rules_version],["Cung hoặc chuyên đề","Quan Lộc"],["Mô hình đọc lại","gia-lap"]]);
  assert.deepEqual(madeWith({...ticket.made_with,rules_version:null,palace:"cong_viec"}),[["Cung hoặc chuyên đề","Công việc"]]);
  assert.deepEqual(madeWith({...ticket.made_with,rules_version:null,palace:"moi_co"}),[["Cung hoặc chuyên đề","moi_co"]]);
});

test("FR-72 shared birth data reads the way it was typed",()=>{
  assert.deepEqual(birthLines(ticket.birth),
    [["Lịch","Dương"],["Ngày","2023-01-22"],["Giờ","01:00, chính xác"],["Giới tính","Nữ"]]);
  const lunar={calendar:"lunar",lunar:{year:2023,month:2,day:1,is_leap_month:true},time:{kind:"branch",branch:"suu"},sex:"male"};
  assert.deepEqual(birthLines(lunar),
    [["Lịch","Âm"],["Ngày âm","1/2/2023, tháng nhuận"],["Giờ","Sửu (01:00–02:59), khung giờ"],["Giới tính","Nam"]]);
});
