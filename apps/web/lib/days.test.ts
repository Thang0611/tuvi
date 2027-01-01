import assert from "node:assert/strict";
import test from "node:test";
import {addDays,cellLunar,choose,compareBody,isFound,isMonth,keyStep,lunarText,searchBody,shiftMonth,sumText,
  vietnamToday,type Criteria} from "./days.ts";

const lunar={year:2025,month:6,day:1,leap:true};
const form:Criteria={viec:"cuoi_hoi",from:"2027-01-01",to:"2027-01-31",year:"",hour:"",clear:false};

test("FR-37 months go back and forth across the new year and stop at the ends",()=>{
  assert.equal(shiftMonth("2026-12",1),"2027-01");
  assert.equal(shiftMonth("2027-01",-1),"2026-12");
  assert.equal(shiftMonth("2027-03",-1),"2027-02");
  assert.equal(shiftMonth("1900-02",-1),"1900-02");
  assert.equal(shiftMonth("2100-12",1),"2100-12");
  assert.equal(addDays("2026-12-31",1),"2027-01-01");
  assert.equal(vietnamToday(new Date("2026-12-31T18:00:00Z")),"2027-01-01");
});

test("FR-37 lunar dates say when the month is a leap month",()=>{
  assert.equal(lunarText(lunar),"1/6 nhuận/2025");
  assert.equal(cellLunar(lunar),"1/6n");
  assert.equal(cellLunar({...lunar,day:15}),"15");
});

test("FR-37 the arrow keys stay inside the month",()=>{
  assert.equal(keyStep("ArrowDown",0,31),7);
  assert.equal(keyStep("ArrowUp",3,31),3);
  assert.equal(keyStep("End",3,31),30);
  assert.equal(keyStep("Enter",3,31),null);
});

test("FR-39 optional filters are left out and the birth year is a number",()=>{
  assert.deepEqual(searchBody(form),{viec:"cuoi_hoi",from:"2027-01-01",to:"2027-01-31"});
  const full=searchBody({...form,year:"1995",hour:"dan",clear:true});
  assert.deepEqual([full.nam_sinh_am,full.gio,full.khong_can_tro],[1995,"dan",true]);
  assert.deepEqual(compareBody({...form,clear:true},["2027-01-02","2027-01-03"]),
    {viec:"cuoi_hoi",days:["2027-01-02","2027-01-03"]});
});

test("FR-40 at most three different days are set side by side",()=>{
  const three=["a","b","c"].reduce(choose,[] as string[]);
  assert.deepEqual(three,["a","b","c"]);
  assert.deepEqual(choose(three,"d"),three);
  assert.deepEqual(choose(three,"b"),["a","c"]);
});

test("a day is described by counts, never by a score",()=>{
  assert.equal(sumText({du_can_cu:false,ung_ho:["x"],can_tro:[]}),"Chưa đủ căn cứ");
  assert.equal(sumText({du_can_cu:true,ung_ho:["x","y"],can_tro:["z"]}),"2 điều nên, 1 điều kỵ");
});

test("a reply that is not the promised shape is refused",()=>{
  const day={date:"2027-01-02",thu:5,lunar,can_chi_ngay:"Ất Mùi",du_can_cu:false,ung_ho:[],can_tro:["x"],
    thieu:["y"],ky:[],tuoi:null,gio:null};
  const found={status:"unverified",ten_viec:"Cưới hỏi",ghi_chu:"",results:[],chua_du:[day],loai:[],an_di:0};
  assert.equal(isFound(found),true);
  assert.equal(isFound({...found,status:"verified"}),false);
  assert.equal(isFound({...found,chua_du:[{...day,can_tro:[{ten:"x",diem:-2}]}]}),false);
  assert.equal(isMonth({status:"unverified",year:2027,month:1,days:[{date:"2027-01-01"}]}),false);
});
