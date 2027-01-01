import assert from "node:assert/strict";
import test from "node:test";
import {isShared,readToken,shareClient,shareLink} from "./shares.ts";

const secret="a".repeat(64);
const palaces=Array.from({length:12},(_,n)=>({id:"p"+n,name:"Cung",branch:"Tý",body:false,stars:[{name:"Tử Vi",brightness:null}]}));
const shared={name:null,birth_date:null,palaces};

test("the token travels in the body and never in an address",async()=>{
  const calls:[string,RequestInit][]=[];
  const api=shareClient((async(path:string,init:RequestInit)=>{
    calls.push([path,init]);
    return Response.json({...shared,expires_at:"2027-01-08T00:00:00+00:00"});
  }) as typeof fetch);
  assert.equal((await api.open(secret)).palaces.length,12);
  assert.ok(!calls[0]![0].includes(secret));
  assert.equal(calls[0]![1].body,JSON.stringify({token:secret}));
  assert.equal(new Headers(calls[0]![1].headers).get("X-Tuvi-Preview"),"1");
});
test("a link gives its token back and anything else gives none",()=>{
  assert.equal(readToken(new URL(shareLink("https://a.test",secret)).hash),secret);
  for (const hash of ["","#","#abc","#"+secret+"0","#"+secret.toUpperCase()]) assert.equal(readToken(hash),"");
});
test("a chart without all twelve palaces is refused",()=>{
  assert.ok(isShared(shared));
  assert.ok(!isShared({...shared,palaces:palaces.slice(1)}));
});
