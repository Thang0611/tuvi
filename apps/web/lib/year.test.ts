import assert from "node:assert/strict";
import {test} from "node:test";
import sample from "../../../contracts/examples/period.json" with {type:"json"};
import {isYearReading,monthOn,placeOf,shortDate,shortMark,tones,type YearReading} from "./year.ts";

const reading=sample.reading as unknown as YearReading;
test("the year of the contract example is read whole",()=>{
  assert.ok(isYearReading(reading));
  // Twelve branches, twelve different places around the square, none of them in the middle.
  const places=reading.palaces.map(palace=>placeOf(palace.branch));
  assert.ok(places.every(Boolean));
  assert.equal(new Set(places.map(place=>`${place![0]}-${place![1]}`)).size,12);
  assert.ok(places.every(place=>[1,4].includes(place![0]) || [1,4].includes(place![1])));
  assert.equal(placeOf("?"),null);
});
test("a day finds its lunar month, and a day outside the year finds none",()=>{
  const first=reading.months[0]!;
  assert.equal(monthOn(reading.months,first.to),first);
  assert.equal(monthOn(reading.months,"1999-01-01"),null);
  assert.equal(shortDate("2027-02-06"),"6/2");
});
test("marks are short in a cell and every tone has a word",()=>{
  assert.equal(shortMark("Hóa Lộc (Thái Âm)"),"Lộc");
  assert.equal(shortMark("Lưu Thiên Mã"),"Mã");
  assert.equal(shortMark("Lưu Kình Dương"),"Kình Dương");
  assert.ok(reading.palaces.every(palace=>tones[palace.tone]));
});
