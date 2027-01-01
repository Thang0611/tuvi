import assert from "node:assert/strict";
import {test} from "node:test";
import {birthBody,emptyBirth,plainDate} from "./birth.ts";
import {monthName} from "./luck.ts";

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
