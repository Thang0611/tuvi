import assert from "node:assert/strict";
import test from "node:test";
import example from "../../../contracts/examples/chart.json" with {type:"json"};
import type {Chart} from "./chart.ts";
import {buildExport, exportFilename, exportText} from "./chart-export.ts";

const chart = example as Chart;
const identity = {nickname:"Dấu cá nhân <ẩn>", birth:"2023-01-22 01:00"};
test("exports only visible chart data and hides identity and age by default",()=>{
  const snapshot = buildExport(chart, {}, identity);
  const text = exportText(snapshot);
  assert.equal(snapshot.palaces.length, 12);
  for (const palace of chart.palaces) {
    assert.ok(text.includes(palace.name));
    for (const star of palace.stars) assert.ok(text.includes(star.name));
  }
  for (const hidden of [identity.nickname, identity.birth, chart.chart_version_id, "5 tuổi"]) {
    assert.ok(!text.includes(hidden));
    assert.ok(!JSON.stringify(snapshot).includes(hidden));
  }
  assert.equal(exportFilename, "tu-vi-la-so-mau.png");
});
test("identity toggles are independent and include only the selected fields",()=>{
  const annotations = {menh:["Tiểu vận mẫu"]};
  const named = exportText(buildExport(chart, {showName:true}, identity, annotations));
  assert.ok(named.includes(identity.nickname));
  assert.ok(!named.includes(identity.birth));
  assert.ok(named.includes("Tiểu vận mẫu"));
  const dated = exportText(buildExport(chart, {showBirth:true}, identity));
  assert.ok(!dated.includes(identity.nickname));
  assert.ok(dated.includes(identity.birth) && dated.includes("5 tuổi"));
});
