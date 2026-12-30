import assert from "node:assert/strict";
import test from "node:test";
import {accountClient, AccountRequestError} from "./accounts.ts";

test("S05 sends a birth date search only in bounded JSON, without cache or redirects", async () => {
  const client=accountClient(async(input,options)=>{
    assert.equal(input,"/v1/me/history/search");
    assert.equal(options?.method,"POST");
    assert.equal(options.credentials,"same-origin");
    assert.equal(options.cache,"no-store");
    assert.equal(options.redirect,"error");
    assert.equal(options.referrerPolicy,"no-referrer");
    assert.equal(new Headers(options.headers).get("X-Tuvi-Account"),"1");
    assert.deepEqual(JSON.parse(String(options.body)),{search:"2023-01-22",sort:"name",page:2});
    return Response.json({items:[],page:2,has_more:false});
  });
  assert.deepEqual(await client.history("2023-01-22","name",2),{items:[],page:2,has_more:false});
});

test("S05 sends guest claim identifiers in the body only and refuses resource path injection", async () => {
  let calls=0;
  const id="65318b4c-9354-43ab-9b32-93c196c39a25";
  const client=accountClient(async(input,options)=>{
    calls++;
    assert.equal(input,"/v1/profiles/claim");
    assert.deepEqual(JSON.parse(String(options?.body)),{preview_id:id,name:"Hồ sơ thử"});
    return Response.json({id,name:"Hồ sơ thử",birth_date:"2023-01-22",created_at:"2026-12-30T01:00:00Z"});
  });
  assert.equal((await client.claim(id,"Hồ sơ thử")).name,"Hồ sơ thử");
  await assert.rejects(client.profile("../sessions"), AccountRequestError);
  assert.equal(calls,1);
});

test("S05 distinguishes expired session and never reflects untrusted error text", async () => {
  const client=accountClient(async()=>Response.json({code:"Dữ liệu thử không lưu",message:"hidden password"}, {status:401}));
  assert.equal(await client.me(),null);
  await assert.rejects(client.history("","newest",1),(error:unknown)=>{
    assert.ok(error instanceof AccountRequestError);
    assert.equal(error.status,401);
    assert.doesNotMatch(error.message,/hidden password|Dữ liệu thử/);
    return true;
  });
});
