import assert from "node:assert/strict";
import {test} from "node:test";
import {birthBody,emptyBirth,plainDate} from "./birth.ts";
import {monthName} from "./luck.ts";
import {callSavedTool,callTool} from "./tools.ts";

test("a birth is sent the way the calendar was chosen",()=>{
  const one={...emptyBirth,day:"7",month:"5",year:"1991",hour:"ti",sex:"male" as const};
  assert.deepEqual(birthBody(one),{zone:"Asia/Ho_Chi_Minh",sex:"male",time:{kind:"branch",branch:"ti"},calendar:"solar",date:"1991-05-07",is_leap_month:false});
  assert.deepEqual(birthBody({...one,calendar:"lunar",leap:true}),{zone:"Asia/Ho_Chi_Minh",sex:"male",time:{kind:"branch",branch:"ti"},calendar:"lunar",
    lunar:{year:1991,month:5,day:7,is_leap_month:true}});
});
test("names and dates are plain",()=>{
  assert.equal(monthName({month:6,leap:true}),"Tháng 6 nhuận");
  assert.equal(plainDate("2027-02-06"),"06/02/2027");
});
test("a saved chart is asked about without its birth, and an ended session is told apart",async()=>{
  const sent:[string,RequestInit][]=[];
  const reply=(status:number,body:object)=>(async(path:string,init:RequestInit)=>{
    sent.push([path,init]);
    return Response.json(body,{status});
  }) as typeof fetch;
  const any=(value:unknown):value is object=>typeof value==="object";
  assert.deepEqual(await callSavedTool("p-1","bat-tu",{target_year:2027},any,undefined,reply(200,{a:1})),{ok:true,data:{a:1}});
  assert.equal(sent[0]![0],"/v1/profiles/p-1/tools/bat-tu");
  assert.equal((sent[0]![1].headers as Record<string,string>)["X-Tuvi-Account"],"1");
  assert.equal(sent[0]![1].body,'{"target_year":2027}');
  const over=await callSavedTool("p-1","bat-tu",{},any,undefined,reply(401,{}));
  assert.equal(!over.ok && over.ended,true);
  assert.deepEqual(await callTool("bat-tu",{},any,undefined,reply(422,{message:"Sai",field:"time"})),{ok:false,message:"Sai",field:"time"});
});
