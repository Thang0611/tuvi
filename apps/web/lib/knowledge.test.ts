import assert from "node:assert/strict";
import test from "node:test";
import {AccountRequestError} from "./accounts.ts";
import {AdminRequestError} from "./admin.ts";
import {knowledgeClient,latestPacks,nextVersion,servingText,type Board,type Pack} from "./knowledge.ts";

const id="65318b4c-9354-43ab-9b32-93c196c39a25";
const other="65318b4c-9354-43ab-9b32-93c196c39a26";
const pack:Pack={id,source:"tan-bien",title:"Sách thử",imported_at:"2026-12-31T00:00:00Z",ready:true,lines:86,
  kinds:{luat:30,ban_cau_truc:4,doan_van:2},quarantined:1,verified:0,rejected:0};
const board:Board={
  channel:{version:null,revision:4,changed_at:"2026-12-31T00:00:00Z"},
  sources:[{id:"tan-bien",title:"Sách thử",revoked_at:null,revoked_reason:""}],
  packs:[pack],releases:[],
};
const unit={position:0,id:"0123456789abcdef0123",scope:["menh"],path:["2. CUNG MỆNH"],pages:[3,3],quote:"Câu thử.",
  condition:"Tử Vi tọa thủ",kind:"luat",layer:"khung",polarity:"tot",care:[],notes:[],problems:[],expert:null};
const detail={pack,profile:{author:"Người viết",authorship:"co_ten",edition:"go_lai",lineage:"thu",school:"Tam Hợp",
  rights:"Tự đặt",options:{tu_hoa:["vn"]},differences:[],corrections:2},problems:{overlap:1},units:[unit],next:49};

test("S07 sends each knowledge command to its own path with the revision the page showed", async () => {
  const sent:[string,string,unknown][]=[];
  const client=knowledgeClient(async(input,options)=>{
    assert.equal(new Headers(options?.headers).get("X-Tuvi-Account"),"1");
    sent.push([String(input),String(options?.method),JSON.parse(String(options?.body))]);
    return Response.json(board);
  });
  await client.publish("tri-thuc-1",[id],4,"Bản đầu");
  await client.rollback(null,4,"Tạm dừng");
  await client.setSource("tan-bien",true,4,"Hết quyền");
  assert.deepEqual(sent,[
    ["/v1/admin/knowledge/releases","POST",{version:"tri-thuc-1",packs:[id],revision:4,reason:"Bản đầu"}],
    ["/v1/admin/knowledge/rollback","POST",{version:null,revision:4,reason:"Tạm dừng"}],
    ["/v1/admin/knowledge/sources/tan-bien","PUT",{revoked:true,revision:4,reason:"Hết quyền"}],
  ]);
});

test("S07 builds the page address from known filters only", async () => {
  const asked:string[]=[];
  const client=knowledgeClient(async input=>{asked.push(String(input));return Response.json(detail);});
  await client.pack(id,{scope:"",kind:"",after:null});
  await client.pack(id,{scope:"quan_loc",kind:"cach_ly",after:49});
  assert.deepEqual(asked,[`/v1/admin/knowledge/packs/${id}`,
    `/v1/admin/knowledge/packs/${id}?scope=quan_loc&kind=cach_ly&after=49`]);
  const quiet=knowledgeClient(async()=>assert.fail("must not send"));
  await assert.rejects(quiet.pack("../staff",{scope:"",kind:"",after:null}),AccountRequestError);
  await assert.rejects(quiet.setSource("../x",true,1,"a"),AccountRequestError);
});

test("S07 refuses a reply without the expert status or with an unknown kind", async () => {
  const read=(body:unknown)=>knowledgeClient(async()=>Response.json(body)).pack(id,{scope:"",kind:"",after:null});
  assert.deepEqual(await read(detail),detail);
  for (const wrong of [{...unit,expert:undefined},{...unit,kind:"other"},{...unit,expert:{verdict:"verified"}},{...unit,pages:[1]}])
    await assert.rejects(read({...detail,units:[wrong]}),AccountRequestError);
  const failed=knowledgeClient(async()=>Response.json({code:"PACK_NOT_READY"},{status:409}));
  await assert.rejects(failed.board(),(error:unknown)=>
    error instanceof AdminRequestError && /nguồn đã thu hồi/.test(error.message));
});

test("S07 offers one pack per source, the newest that can be used", () => {
  const packs=[{...pack,id:other,ready:false},pack,{...pack,id:other,source:"sach-khac"}];
  assert.deepEqual(latestPacks(packs).map(item=>[item.source,item.id]),[["tan-bien",id],["sach-khac",other]]);
  assert.equal(nextVersion([],"2026-12-31"),"tri-thuc-2026-12-31");
  const taken=["tri-thuc-2026-12-31","tri-thuc-2026-12-31.2"].map(version=>({version}));
  assert.equal(nextVersion(taken,"2026-12-31"),"tri-thuc-2026-12-31.3");
});

test("S07 says that nobody reads a release whose books are all withdrawn", () => {
  const release={version:"tri-thuc-1",reason:"",author:null,created_at:"2026-12-31T00:00:00Z",serving:true,packs:[id,other]};
  const second={...pack,id:other,source:"sach-khac",title:"Sách khác"};
  const at=(...revoked:string[])=>servingText({...board,channel:{...board.channel,version:"tri-thuc-1"},releases:[release],
    packs:[pack,second],sources:[board.sources[0]!,{...board.sources[0]!,id:"sach-khac",title:"Sách khác"}].map(source=>
      ({...source,revoked_at:revoked.includes(source.id)?"2026-12-31T01:00:00Z":null}))});
  assert.deepEqual(at(),{open:true,text:"Khách đang đọc bản tri-thuc-1, gồm Sách thử, Sách khác."});
  assert.deepEqual(at("tan-bien"),{open:true,text:"Khách đang đọc bản tri-thuc-1, gồm Sách khác. Đã thu hồi: Sách thử."});
  const none=at("tan-bien","sach-khac");
  assert.equal(none.open,false);
  assert.match(none.text,/bản tri-thuc-1.*thu hồi hết.*không đọc câu sách nào/);
  assert.equal(servingText(board).open,false);
  assert.match(servingText(board).text,/Chưa phục vụ tri thức nào/);
});
