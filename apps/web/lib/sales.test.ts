import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import priceList from "../../../contracts/examples/products.json" with {type:"json"};
import boardSample from "../../../contracts/examples/sales.json" with {type:"json"};
import ordersSample from "../../../contracts/examples/sales-orders.json" with {type:"json"};
import transfersSample from "../../../contracts/examples/transfers.json" with {type:"json"};
import {AccountRequestError} from "./accounts.ts";
import {AdminRequestError} from "./admin.ts";
import {bankState,codeHint,modes,modeTexts,orderStates,pricePreview,priceText,products,reasonNames,refundable,salesClient,
  settleCode,settledText,startsAt,tidyCode,transferStates,voucherState,typicalSections,type SalesBoard,type SalesOrder,
  type Transfer} from "./sales.ts";

const board=boardSample as unknown as SalesBoard;
const orders=ordersSample as unknown as {items:SalesOrder[]};
const transfers=transfersSample as unknown as {items:Transfer[];total:number};
const [paid,unknown,converted,refunding]=transfers.items as [Transfer,Transfer,Transfer,Transfer];
const [whole,section]=board.prices as [SalesBoard["prices"][number],SalesBoard["prices"][number]];
const answer=(body:unknown,status=200)=>salesClient(async()=>Response.json(body,{status}));

test("FR-76 reads the examples of the contract and sends what the contract asks for",async()=>{
  const sent:[string,unknown][]=[];
  const replies:Record<string,unknown>={"/v1/admin/sales":board,"/v1/admin/prices":board,"/v1/admin/orders":orders,
    "/v1/admin/transfers":transfers};
  const api=salesClient(async(input,options)=>{
    const path=String(input);
    sent.push([`${options?.method} ${path}`,options?.body?JSON.parse(String(options.body)):undefined]);
    if (options?.body) assert.equal(new Headers(options.headers).get("X-Tuvi-Account"),"1");
    return Response.json(replies[path.split("?")[0]!]??paid,{status:path.endsWith("/prices")?201:200});
  });
  assert.deepEqual(await api.board(),board);
  assert.deepEqual(await api.orders(""),orders);
  assert.deepEqual(await api.transfers("unknown"),transfers);
  await api.transfers("");
  await api.orders(" tvr 2345 abcd ");
  await api.setMode("paused",2,"Kiểm sổ");
  await api.setPrice("tron_la_so",10,null,"Đổi giá");
  await api.setPrice("mot_phan",16,"2027-02-01T00:00:00.000Z","Đổi giá");
  await api.settle(unknown,"tva2345abcd","Khách gửi ảnh");
  await api.settle(unknown,null,"Không phải tiền mua");
  await api.refund(paid.id,"Lỗi bài");
  await api.cancelRefund(refunding.refund!.id,"Mở nhầm");
  const transfer=`POST /v1/admin/transfers/${unknown.id}/settle`;
  assert.deepEqual(sent,[
    ["GET /v1/admin/sales",undefined],
    ["GET /v1/admin/orders",undefined],
    ["GET /v1/admin/transfers?state=unknown",undefined],
    ["GET /v1/admin/transfers",undefined],
    ["GET /v1/admin/orders?code=TVR2345ABCD",undefined],
    ["PUT /v1/admin/sales",{mode:"paused",revision:2,reason:"Kiểm sổ"}],
    ["POST /v1/admin/prices",{product:"tron_la_so",xu:10,starts_at:null,reason:"Đổi giá"}],
    ["POST /v1/admin/prices",{product:"mot_phan",xu:16,starts_at:"2027-02-01T00:00:00.000Z",reason:"Đổi giá"}],
    [transfer,{code:"TVA2345ABCD",reason:"Khách gửi ảnh"}],
    [transfer,{code:null,reason:"Không phải tiền mua"}],
    [`POST /v1/admin/transfers/${paid.id}/refund`,{reason:"Lỗi bài"}],
    [`POST /v1/admin/refunds/${refunding.refund!.id}/cancel`,{reason:"Mở nhầm"}],
  ]);
});

test("FR-76 refuses a wrong code or number before any request",async()=>{
  const api=salesClient(async()=>assert.fail("must not send"));
  for (const call of [api.orders("TVA123"),api.orders("?state=paid"),api.refund("../orders","x"),api.cancelRefund("1","x"),
    api.settle(unknown,"TVA0000000O","x"),api.settle({...unknown,id:"../sales"},null,"x")])
    await assert.rejects(call,AccountRequestError);
  // Money in belongs to an order and money out to a refund. The other code would be looked up in vain.
  await assert.rejects(api.settle(unknown,"TVR2345ABCD","x"),/TVA/);
  await assert.rejects(api.settle({...unknown,direction:"out",state:"out"},"TVA2345ABCD","x"),/TVR/);
});

test("FR-76 refuses a board with a missing number, and one that no longer says it is a test",async()=>{
  const {settings,pending,month,bank}=board;
  for (const wrong of [null,{...board,test:false},{...board,test:undefined},{...board,settings:{...settings,mode:"closed"}},
    {...board,settings:{...settings,revision:"2"}},{...board,prices:[{...whole,next:undefined}]},
    {...board,prices:[{...whole,product:"pdf"}]},{...board,prices:[{...whole,next:{xu:10,starts_at:"mai"}}]},
    {...board,pending:{...pending,open_refunds:-1}},{...board,month:{...month,refunded_vnd:null}},
    {...board,bank:{...bank,listed_at:undefined}},{...board,bank:{...bank,listed_at:"vừa xong"}}])
    await assert.rejects(answer(wrong).board(),AccountRequestError,JSON.stringify(wrong)?.slice(0,80));
});

test("FR-64 refuses an order or a transfer the screen would misread",async()=>{
  const list=(change:object)=>answer({items:[{...refunding,...change}],total:1}).transfers("");
  for (const wrong of [{amount_vnd:0},{amount_vnd:"27000"},{direction:"both"},{state:"lost"},{why:"early"},{content:undefined},
    {order_code:"TVA1"},{refund:undefined},{refund:{...refunding.refund,code:"TVA2345ABCD"}},
    {refund:{...refunding.refund,amount_vnd:null}},{refund:{...refunding.refund,state:"open"}}])
    await assert.rejects(list(wrong),AccountRequestError,JSON.stringify(wrong));
  const order=orders.items[0]!;
  for (const wrong of [{state:"done"},{pay:"card"},{opened:-1},{code:"abc"},{transfers:[{...paid,xu:null}]}])
    await assert.rejects(answer({items:[{...order,...wrong}]}).orders(""),AccountRequestError,JSON.stringify(wrong));
});

test("FR-64 finds one transfer again after somebody else settled it",async()=>{
  assert.deepEqual(await answer(transfers).transfer(refunding.id),refunding);
  assert.equal(await answer({items:[],total:0}).transfer(refunding.id),null);
});

test("FR-64 has its own plain sentence for every refusal of the shop",async()=>{
  const known=readFileSync(new URL("../../../contracts/openapi.yaml",import.meta.url),"utf8");
  const calls:[string,number][]=[["MFA_REQUIRED",403],["FORBIDDEN",403],["NOT_FOUND",404],["SETTINGS_CHANGED",409],
    ["PRICE_EXISTS",409],["ALREADY_SETTLED",409],["CODE_UNKNOWN",409],["ALREADY_OPEN",409],["XU_SPENT",409],
    ["NOTHING_LEFT",409],["VALIDATION_ERROR",422],["DEPENDENCY_UNAVAILABLE",503]];
  const said=new Set<string>();
  for (const [code,status] of calls) {
    assert.ok(known.includes(`- ${code}\n`),code);
    const failure=await answer({code,message:"SELECT 1"},status).refund(paid.id,"x").then(()=>assert.fail(),error=>error);
    assert.ok(failure instanceof AdminRequestError);
    assert.equal(failure.code,code);
    assert.equal(failure.status,status);
    assert.doesNotMatch(failure.message,/SELECT|[A-Z]+_[A-Z]+|cài đặt AI/);
    said.add(failure.message);
  }
  assert.equal(said.size,calls.length);
  assert.ok(!said.has(new AccountRequestError(409).message));
});

test("FR-76 can tell a shop that is not enabled from a shop that fails",async()=>{
  for (const status of [404,503]) {
    const api=answer({code:status===404?"NOT_FOUND":"DEPENDENCY_UNAVAILABLE"},status);
    for (const call of [api.board(),api.orders(""),api.transfers("unknown")])
      await assert.rejects(call,{status});
  }
});

test("FR-76 reads a code however it was typed, and nothing that is not a code",()=>{
  for (const typed of ["TVA2345ABCD","tva2345abcd"," TVA 2345 ABCD ","tva-2345-abcd","TVA2345 ABCD\n"])
    assert.equal(tidyCode(typed),"TVA2345ABCD",typed);
  assert.equal(tidyCode("tvr2345abcd"),"TVR2345ABCD");
  for (const typed of ["","TVA","TVA2345ABC","TVA2345ABCDE","TVA0345ABCD","TVA1345ABCD","TVAI345ABCD","TVAO345ABCD","TVB2345ABCD",
    "NGUYEN VAN THU TVA2345ABCD"]) assert.equal(tidyCode(typed),null,typed);
  assert.match(codeHint,/TVA.*TVR/);
  assert.equal(settleCode(unknown),"TVA");
  assert.equal(settleCode({...unknown,state:"ignored"}),"TVA");
  assert.equal(settleCode({...unknown,direction:"out",state:"out"}),"TVR");
  assert.equal(settleCode({...unknown,direction:"out",state:"ignored"}),"TVR");
  // One that closed a refund already is done.
  assert.equal(settleCode({...unknown,direction:"out",state:"refunded",refund:refunding.refund}),null);
  assert.equal(settleCode({...unknown,state:"ignored",why:"tiny"}),null);
  for (const transfer of [paid,converted,refunding]) assert.equal(settleCode(transfer),null);
  assert.deepEqual([paid,unknown,converted,refunding].map(refundable),[true,true,true,false]);
  assert.equal(refundable({...unknown,direction:"out",state:"out"}),false);
  assert.equal(refundable({...unknown,state:"refunded"}),false);
});

test("FR-64 warns when the list of the bank is not read any more, unless the shop is off",()=>{
  const read=Date.parse("2027-01-01T05:30:00Z");
  const at=(listed_at:string|null,mode:SalesBoard["settings"]["mode"]="open")=>
    bankState({...board,settings:{...board.settings,mode},bank:{...board.bank,listed_at}},read);
  assert.equal(at("2027-01-01T05:10:00Z"),"ok");
  assert.equal(at("2027-01-01T05:00:00Z"),"ok");
  assert.equal(at("2027-01-01T04:59:59Z"),"stale");
  assert.equal(at(null),"never");
  assert.equal(at(null,"paused"),"never");
  assert.equal(at("2026-12-31T00:00:00Z","paused"),"stale");
  assert.equal(at(null,"off"),"ok");
});

test("FR-76 reads the day of a price in Vietnam time and refuses the past and a year ahead",()=>{
  const now=new Date("2027-01-01T05:00:00Z");
  assert.deepEqual(startsAt("2027-02-01T07:00",now),{at:"2027-02-01T00:00:00.000Z"});
  // Noon in Vietnam is this very moment, whatever the clock of the computer is set to.
  assert.deepEqual(startsAt("2027-01-01T12:01",now),{at:"2027-01-01T05:01:00.000Z"});
  for (const [typed,why] of [["2027-01-01T12:00",/đã qua/],["2026-12-31T23:00",/đã qua/],["2028-01-02T00:00",/một năm/],
    ["",/ngày và giờ/],["2027-02-31T07:00",/ngày và giờ/],["mai",/ngày và giờ/]] as const) {
    const {problem}=startsAt(typed,now);
    assert.match(problem??"",why,typed);
  }
});

test("FR-76 says what a new price means before it is sent",()=>{
  assert.equal(typicalSections,priceList.typical_sections);
  const plain={...whole,next:null};
  assert.equal(pricePreview(plain,10,null),"Một lá số 11 phần: 99.000đ → 110.000đ.");
  assert.equal(pricePreview({...plain,xu:9},9,null),"Một lá số 11 phần: 99.000đ, không đổi.");
  assert.equal(pricePreview(section,18,null),"Một phần: 15.000đ → 18.000đ.");
  assert.match(pricePreview(board.prices.find(item=>item.product==="nap_nho")!,60,null),/^Nạp 50 xu: 50\.000đ → 60\.000đ\. Số xu khách nhận được không đổi\.$/);
  // A price that is waiting already takes over on its day all the same.
  assert.match(pricePreview(whole,12,null),/99\.000đ → 132\.000đ\. Giá đã hẹn 10 xu vẫn thay giá này từ 07:00 1\/2\/27\.$/);
  assert.match(pricePreview(whole,12,"2027-01-15T00:00:00Z"),/99\.000đ → 132\.000đ\. Giá đã hẹn 10 xu vẫn thay/);
  // After that day it is the waiting price that changes, not today's.
  assert.equal(pricePreview(whole,12,"2027-03-01T00:00:00Z"),"Một lá số 11 phần: 110.000đ → 132.000đ.");
  for (const wrong of [0,-1,1.5,10001,NaN]) assert.equal(pricePreview(whole,wrong,null),"");
  assert.equal(priceText("tron_la_so",9),"9 xu (9.000đ) mỗi phần");
  assert.equal(priceText("cau_hoi",20),"20 xu (20.000đ)");
});

test("FR-64 tells what became of a transfer",()=>{
  assert.match(settledText(paid),/Đơn TVA2345ABCD đã trả/);
  assert.match(settledText(converted),/26 xu.*TVA2345ABCE/);
  assert.match(settledText({...unknown,state:"ignored"}),/bỏ qua/);
  assert.match(settledText({...unknown,state:"ignored",why:"tiny",order_code:"TVA2345ABCD"}),/1\.000đ/);
  assert.match(settledText({...unknown,direction:"out",state:"refunded"}),/yêu cầu hoàn đã xong/i);
  assert.match(settledText({...unknown,direction:"out",state:"ignored"}),/bỏ qua/);
  // What the bank wrote may hold a name, so no sentence repeats it.
  for (const transfer of [unknown,{...unknown,state:"ignored"} as Transfer])
    assert.doesNotMatch(settledText(transfer),/NGUYEN/);
});

test("FR-76 has a name for every code of the contract",()=>{
  const text=readFileSync(new URL("../../../contracts/openapi.yaml",import.meta.url),"utf8");
  const listed=(name:string)=>{
    const found=new RegExp(`\n    ${name}:\n(?:      .*\n)*?      enum: \\[([^\\]]+)\\]`).exec(text);
    return found![1]!.split(",").map(word=>word.trim().replaceAll("'","")).filter(word=>word!=="null").sort();
  };
  for (const [name,labels] of [["ShopMode",modes],["OrderState",orderStates],["TransferState",transferStates],
    ["TransferReason",reasonNames]] as const) assert.deepEqual(Object.keys(labels).sort(),listed(name),name);
  assert.deepEqual([...products].sort(),listed("ProductId"));
  assert.deepEqual(Object.keys(modeTexts),Object.keys(modes));
});

test("FR-60 makes and closes codes that give xu",async()=>{
  const item={id:"00000000-0000-4000-8000-0000000000a1",code:"TET2027",campaign:"Tết",xu:10,uses:5,used:1,
    starts_at:"2027-01-01T00:00:00Z",ends_at:"2027-02-01T00:00:00Z",closed_at:null};
  const sent:unknown[]=[];
  const api=salesClient(async(input,options)=>{
    sent.push([String(input),options!.method,options!.body && JSON.parse(String(options!.body))]);
    return Response.json({items:[item]});
  });
  const draft={code:"TET2027",campaign:"Tết",xu:10,uses:5,ends_at:item.ends_at};
  assert.deepEqual(await api.vouchers(),[item]);
  assert.deepEqual(await api.makeVoucher(draft,"Quà"),[item]);
  assert.deepEqual(await api.closeVoucher(item.id,"Xong"),[item]);
  assert.deepEqual(sent,[["/v1/admin/vouchers","GET",undefined],
    ["/v1/admin/vouchers","POST",{...draft,starts_at:null,reason:"Quà"}],
    [`/v1/admin/vouchers/${item.id}/close`,"POST",{reason:"Xong"}]]);
  const at=Date.parse("2027-01-15T00:00:00Z");
  assert.deepEqual([item,{...item,closed_at:item.ends_at},{...item,ends_at:"2027-01-02T00:00:00Z"},{...item,used:5},
    {...item,starts_at:"2027-01-20T00:00:00Z"}].map(one=>voucherState(one,at)),
    ["Đang dùng được","Đã đóng","Hết hạn","Hết lượt","Chưa tới ngày"]);
});
