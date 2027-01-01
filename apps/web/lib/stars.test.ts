import assert from "node:assert/strict";
import test from "node:test";
import {STARS, isMajor, placement, placementTable, searchStars, starAt} from "./stars.ts";

test("14 major stars, unique addresses that the edge accepts", () => {
  assert.equal(STARS.filter(isMajor).length, 14);
  assert.equal(new Set(STARS.map(star => star.name)).size, STARS.length);
  assert.equal(new Set(STARS.map(star => star.slug)).size, STARS.length);
  for (const star of STARS) {
    assert.match(star.slug, /^[a-z0-9-]{1,80}$/);
    assert.equal(starAt(star.slug), star);
  }
  assert.equal(starAt("khong-co"), null);
});

test("every star says how it is placed, and table rules come with their table", () => {
  for (const star of STARS) {
    const words = placement(star);
    assert.ok(words.length && words.every(line => line.endsWith(".") && !line.includes("undefined")), star.name);
    const table = placementTable(star.place);
    assert.equal(table !== null, star.place.t === "table" || star.place.t === "hoalinh", star.name);
    if (table) assert.ok(table.rows.length === 10 || table.rows.length === 12, star.name);
    assert.ok(star.brightness === null || /^[MVĐBH]{12}$/.test(star.brightness), star.name);
  }
});

test("search ignores accents and can be limited to a group", () => {
  assert.deepEqual(searchStars("tu vi").map(star => star.name), ["Tử Vi"]);
  assert.equal(searchStars("", "bac_si").length, 12);
  assert.deepEqual(searchStars("dao hoa", "tu_vi"), []);
});
