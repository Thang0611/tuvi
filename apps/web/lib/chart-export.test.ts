import assert from "node:assert/strict";
import test from "node:test";
import example from "../../../contracts/examples/chart.json" with {type:"json"};
import sample from "../../../contracts/examples/period.json" with {type:"json"};
import type {Chart} from "./chart.ts";
import {buildExport, exportFilename, exportText} from "./chart-export.ts";
import {presentPeriod, readPeriod} from "./periods.ts";

const chart = example as unknown as Chart;
const identity = {nickname:"Dấu cá nhân <ẩn>", birth:"2023-01-22 · 01:00 (giờ Việt Nam)"};
// Everything that says who the chart belongs to. The year pillar equals the year's Can Chi
// in the heaven block, which the export has always shown, so it is not listed here.
const {pillars} = chart.birth;
const personal = [identity.nickname, identity.birth, chart.chart_version_id, chart.birth.solar, "01/01/2023", "01:00",
  pillars.day, pillars.hour, "5 tuổi", "Dương lịch", "Âm lịch", "Giờ sinh", "Giới tính", "Trụ năm", "Trụ tháng",
  "Trụ ngày", "Trụ giờ", "An sao theo", "Biệt danh", "Tuổi năm xem"];

test("exports every palace fact and hides birth data, pillars, basis and age by default",()=>{
  const snapshot = buildExport(chart, {}, identity);
  const text = exportText(snapshot);
  assert.equal(snapshot.palaces.length, 12);
  for (const [i,palace] of chart.palaces.entries()) {
    const block = text.split("\n\n")[i+2]!;
    assert.ok(block.startsWith(`${palace.name} · ${palace.stem} ${palace.branch}\n`));
    for (const star of palace.stars) {
      assert.ok(block.includes(star.name + (star.brightness ? ` (${star.brightness})` : "")), star.name);
      if (star.hoa) assert.ok(block.includes(`${star.name} (${star.brightness}) · Hóa ${star.hoa}`));
    }
    assert.equal(block.includes("Cung Thân"), palace.body);
    assert.equal(block.includes("Vô chính diệu"), !palace.stars.some(star => star.kind === "major"));
    for (const marker of palace.markers) assert.ok(block.includes(marker));
    assert.ok(block.includes(`Tràng sinh: ${palace.life_stage}`));
    assert.ok(block.includes(`Đại vận của cung: ${palace.major_period.start_age}–${palace.major_period.end_age} tuổi`));
    const group = (label: string) => block.split("\n").find(line => line.startsWith(label + ": "))?.slice(label.length + 2);
    const names = (filter: (star: Chart["palaces"][number]["stars"][number]) => boolean) =>
      palace.stars.filter(filter).map(star => star.name);
    const listed = (label: string) => (group(label) ?? "").split(", ").filter(Boolean).map(entry => entry.replace(/ \(.*| · .*/, ""));
    assert.deepEqual(listed("Phụ tinh cát"), names(star => star.kind === "minor" && !star.ring && star.nature === "good"));
    assert.deepEqual(listed("Phụ tinh hung"), names(star => star.kind === "minor" && !star.ring && star.nature === "bad"));
    assert.deepEqual(listed("Vòng Thái Tuế"), names(star => star.ring === "thai_tue"));
    assert.deepEqual(listed("Vòng Bác Sĩ"), names(star => star.ring === "bac_si"));
  }
  for (const shown of [...Object.values(chart.heaven).filter(value => typeof value === "string" && !/^(forward|reverse)$/.test(value)),
    "Chiều đại vận: Thuận", ...chart.tu_hoa.natal.map(item => `Hóa ${item.type}: ${item.star}`), "Cung Lai Nhân: Phu Thê",
    chart.rules_version, chart.calendar_version, "UTC+7"]) assert.ok(text.includes(String(shown)), String(shown));
  for (const hidden of personal) {
    assert.ok(!text.includes(hidden), hidden);
    assert.ok(!JSON.stringify(snapshot).includes(hidden), hidden);
  }
  assert.equal(exportFilename, "tu-vi-la-so.png");
  assert.equal(snapshot.title, "Lá số tử vi · Năm 2027");
  assert.ok(text.startsWith("Lá số tử vi · Năm 2027\nBản phát triển: quy tắc an sao chưa được chuyên gia đối chứng."));
  assert.equal(buildExport({...chart, status:"verified"}).notice, null);
});

test("identity toggles are independent and include only the selected fields",()=>{
  const annotations = {menh:["Tiểu hạn"]};
  const named = exportText(buildExport(chart, {showName:true}, identity, {annotations}));
  assert.ok(named.includes(`Biệt danh: ${identity.nickname}`));
  for (const hidden of personal.filter(value => value !== identity.nickname && value !== "Biệt danh"))
    assert.ok(!named.includes(hidden), hidden);
  assert.ok(named.split("\n\n")[3]!.endsWith("\nTiểu hạn"));
  const dated = exportText(buildExport(chart, {showBirth:true}, identity));
  assert.ok(!dated.includes(identity.nickname) && !dated.includes("Biệt danh"));
  for (const line of [`Ngày giờ sinh: ${identity.birth}`, "Dương lịch: 2023-01-22", "Âm lịch: 01/01/2023", "Giờ sinh: Sửu · Chính xác", "Đã nhập: Dương lịch · 01:00",
    "Giới tính: Nữ", `Trụ năm: ${pillars.year}`, `Trụ tháng: ${pillars.month}`, `Trụ ngày: ${pillars.day}`, `Trụ giờ: ${pillars.hour}`,
    "An sao theo: Ngày 1 tháng 1 năm 2023 âm lịch · giờ Sửu", "Tuổi năm xem: 5 tuổi"])
    assert.ok(dated.split("\n").includes(line), line);
  // A saved profile has no entered time. The chart's own birth block is still opt-in.
  const saved = exportText(buildExport(chart, {showBirth:true}));
  assert.ok(saved.includes("Dương lịch: 2023-01-22") && !saved.includes("Ngày giờ sinh"));
  const late = structuredClone(chart);
  late.birth.notes = ["Giờ Tý muộn (23:00–23:59): an sao theo ngày âm lịch hôm sau, 2/1/2023."];
  assert.ok(!exportText(buildExport(late, {}, identity)).includes("Giờ Tý muộn (23:00"));
  assert.ok(exportText(buildExport(late, {showBirth:true}, identity)).includes(`Ghi chú: ${late.birth.notes[0]}`));
});

test("exports the layers that are switched on and nothing from the ones that are off",()=>{
  const period = readPeriod(sample, chart, 2027);
  assert.ok(period);
  const view = presentPeriod(chart, period, {major:true, minor:true, transit:true});
  const full = buildExport(view.chart, {flights:true}, identity, view);
  const text = exportText(full);
  assert.ok(text.includes(`Năm xem: 2027 · ${period.can_chi}`));
  for (const item of period.hoa) assert.ok(text.includes(`Lưu Hóa ${item.type}: ${item.star}`));
  for (const [i,palace] of chart.palaces.entries()) {
    const lines = text.split("\n\n")[i+2]!.split("\n");
    assert.deepEqual(lines.filter(line => line.startsWith("Lưu tinh: ")),
      period.stars.filter(star => star.palace_id === palace.id).map(star => `Lưu tinh: ${star.name}`));
    assert.deepEqual(lines.filter(line => line.startsWith("Lưu Hóa ")),
      period.hoa.filter(item => item.palace_id === palace.id).map(item => `Lưu Hóa ${item.type}: ${item.star}`));
    const flights = lines.filter(line => line.startsWith("Phi hóa: "));
    assert.equal(flights.length, 4);
    for (const [index,flight] of palace.flights.entries()) {
      const target = chart.palaces.find(other => other.id === flight.to)!.name;
      assert.equal(flights[index], flight.to === palace.id ? `Phi hóa: Tự Hóa ${flight.type} (${flight.star})` :
        `Phi hóa: Hóa ${flight.type} → ${target} (${flight.star})`);
    }
    for (const label of view.annotations[palace.id] ?? []) assert.ok(lines.includes(label));
    assert.deepEqual(full.palaces[i]!.rest.filter(entry => entry.startsWith("Lưu tinh: ")).length,
      period.stars.filter(star => star.palace_id === palace.id).length);
  }
  for (const hidden of personal) assert.ok(!text.includes(hidden), hidden);
  const natal = exportText(buildExport(chart, {rings:false}, identity,
    presentPeriod(chart, period, {major:false, minor:false, transit:false})));
  assert.doesNotMatch(natal, /Lưu tinh|Lưu Hóa|Phi hóa|Tiểu hạn|Vòng Thái Tuế|Vòng Bác Sĩ|Chiều thuận/);
  assert.ok(natal.includes(`Năm xem: 2027 · ${period.can_chi}`));
  assert.doesNotMatch(exportText(buildExport(chart, {}, identity)), /Năm xem|Lưu tinh|Phi hóa/);
});
