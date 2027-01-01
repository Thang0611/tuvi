import assert from "node:assert/strict";
import test from "node:test";
import {AccountRequestError} from "./accounts.ts";
import {circleClient,inviteLink,isCircle,readInvite,relationText,soundText} from "./circles.ts";

const secret="b".repeat(64),id="00000000-0000-4000-8000-000000000001";
const seat={seat:1,role:"ban",state:"accepted",mine:true,label:null,name:"An",expires_at:null};
const waiting={id,context:"ban_be",created_at:"2027-01-01T00:00:00+00:00",mine:true,status:"waiting",
  seats:[seat,{...seat,seat:2,state:"invited",mine:false,name:null}],charts:[],pairs:[],score:null,score_note:"Chưa chấm"};
const palaces=Array.from({length:12},(_,n)=>({id:"p"+n,name:"Cung",branch:"Tý",body:false,stars:[]}));
const chart={seat:1,name:"An",birth_date:null,palaces};

test("the token of an invitation stays after # and travels in the body",async()=>{
  assert.equal(readInvite(new URL(inviteLink("https://a.test",secret)).hash),secret);
  for (const hash of ["","#","#"+secret+"0"]) assert.equal(readInvite(hash),"");
  const calls:[string,RequestInit][]=[];
  const api=circleClient((async(path:string,init:RequestInit)=>{
    calls.push([path,init]);
    return Response.json({context:"ban_be",role:"ban",label:"Em",expires_at:"2027-01-08T00:00:00+00:00",notice_version:"circle-v1"});
  }) as typeof fetch);
  await api.look(secret);
  assert.equal(calls[0]![0],"/v1/invitations/look");
  assert.equal(calls[0]![1].body,JSON.stringify({token:secret}));
});
test("nothing compared is accepted before every seat agreed",()=>{
  assert.ok(isCircle(waiting));
  assert.ok(!isCircle({...waiting,charts:[chart]}));
  assert.ok(isCircle({...waiting,status:"ready",charts:[chart,{...chart,seat:2}]}));
  assert.ok(!isCircle({...waiting,score:5}));
});
test("a refusal is told in plain words",async()=>{
  for (const [status,code,words] of [[429,"TOO_MANY_CIRCLES","0 giờ"],[409,"DUPLICATE_PROFILE","hai chỗ"]] as const) {
    const api=circleClient((async()=>Response.json({code,request_id:id},{status})) as typeof fetch);
    await assert.rejects(api.list(),(error:unknown)=>
      error instanceof AccountRequestError && error.status===status && error.message.includes(words));
  }
});
test("facts read the same from either side",()=>{
  assert.equal(relationText([]),"Không thuộc quan hệ nào trong bảng");
  assert.equal(relationText(["luc_xung","tuong_hinh"]),"Lục xung, Tương hình");
  const sound={a:{name:"Hải Trung Kim",element:"Kim"},b:{name:"Lư Trung Hỏa",element:"Hỏa"}};
  assert.equal(soundText({...sound,kind:"khac",by:"b"}),"Hỏa (B) khắc Kim (A)");
  assert.equal(soundText({...sound,kind:"sinh",by:"a"}),"Kim (A) sinh Hỏa (B)");
});
