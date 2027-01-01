import assert from "node:assert/strict";
import test from "node:test";
import {
  DRAFT_KEY, HEXAGRAMS, SAVED_KEY, SAVE_DAYS, TRIGRAMS, castOne, castRest, castText, emptyCast, hexagramAt,
  hexagramOf, loadSaved, parseDraft, parseSaved, pressAllowed, readCast, saveCast, searchHexagrams, storeSaved, tossLine,
  type Store,
} from "./que.ts";
import {QUE_TEXT} from "./que-text.ts";

const coins = (...faces: number[]) => (bytes: Uint8Array) => bytes.set(faces);
function memory(): Store & {data: Map<string, string>} {
  const data = new Map<string, string>();
  return {data, getItem: key => data.get(key) ?? null, setItem: (key, value) => void data.set(key, value),
    removeItem: key => void data.delete(key)};
}
const day = 86_400_000;

test("64 hexagrams are distinct and each name starts with its upper and lower images", () => {
  assert.equal(HEXAGRAMS.length, 64);
  assert.equal(new Set(HEXAGRAMS.map(item => item.lines)).size, 64);
  assert.equal(new Set(HEXAGRAMS.map(item => item.name)).size, 64);
  for (const item of HEXAGRAMS) {
    const start = item.upper === item.lower ? "Thuần " + item.upper.name : item.upper.image + " " + item.lower.image + " ";
    assert.ok(item.name.startsWith(start), item.name);
  }
});

test("the King Wen order pairs each odd hexagram with its reverse or its complement", () => {
  for (let index = 0; index < 64; index += 2) {
    const first = HEXAGRAMS[index]!.lines, second = HEXAGRAMS[index + 1]!.lines;
    const reverse = [...first].reverse().join("");
    const complement = [...first].map(bit => bit === "1" ? "0" : "1").join("");
    assert.equal(second, reverse === first ? complement : reverse, String(index + 1));
  }
});

test("every one of the 64 still casts reads as itself", () => {
  for (const item of HEXAGRAMS) {
    const reading = readCast([...item.lines].map(bit => bit === "1" ? 7 : 8));
    assert.equal(reading.primary, item);
    assert.deepEqual(reading.moving, []);
    assert.equal(reading.changed, null);
  }
});

test("all 4096 line strings give the right primary, moving lines and changed hexagram", () => {
  for (let code = 0; code < 4096; code++) {
    const values = Array.from({length: 6}, (_, index) => 6 + ((code >> (2 * index)) & 3));
    const reading = readCast(values);
    const before = values.map(value => value === 7 || value === 9 ? "1" : "0").join("");
    const after = values.map(value => value === 6 || value === 7 ? "1" : "0").join("");
    assert.equal(reading.primary.lines, before);
    assert.deepEqual(reading.moving, values.flatMap((value, i) => value === 6 || value === 9 ? [i + 1] : []));
    assert.equal(reading.changed?.lines ?? null, reading.moving.length ? after : null);
  }
  assert.throws(() => readCast([7, 7, 7]));
  assert.throws(() => readCast([7, 7, 7, 7, 7, 5]));
});

test("three coins give 6 to 9 with the weights 1, 3, 3, 1", () => {
  const count = [0, 0, 0, 0];
  for (let code = 0; code < 8; code++) count[tossLine(coins(code & 1, (code >> 1) & 1, code >> 2)) - 6]!++;
  assert.deepEqual(count, [1, 3, 3, 1]);
  const seen = [0, 0, 0, 0];
  const total = 80_000;
  for (let i = 0; i < total; i++) seen[tossLine() - 6]!++;
  [1, 3, 3, 1].forEach((weight, i) => assert.ok(Math.abs(seen[i]! / total - weight / 8) < 0.01, String(seen)));
});

test("changing mode keeps the lines already cast and the first question", () => {
  let cast = emptyCast();
  for (let step = 0; step < 3; step++) cast = castOne(cast, step, step ? "câu khác" : "  câu đầu ", coins(1, 1, 1));
  const full = castRest(cast, "câu khác nữa", coins(0, 0, 0));
  assert.deepEqual(full.lines, [9, 9, 9, 6, 6, 6]);
  assert.equal(full.question, "câu đầu");
  assert.equal(castRest(full, "x"), full);
});

test("a second press of the same step casts nothing", () => {
  const first = castOne(emptyCast(), 0, "");
  assert.equal(castOne(first, 0, ""), first);
  assert.equal(first.lines.length, 1);
  assert.equal(pressAllowed(1100, 1000), false);
  assert.equal(pressAllowed(1600, 1000), true);
});

test("saved casts expire after 30 days and take the question with them", () => {
  const store = memory();
  const cast = castRest(emptyCast(), "chuyện riêng", coins(1, 0, 0));
  storeSaved(store, saveCast([], cast, "a", 1000));
  assert.equal(loadSaved(store, 1000 + SAVE_DAYS * day - 1).length, 1);
  assert.deepEqual(loadSaved(store, 1000 + SAVE_DAYS * day), []);
  assert.equal(store.data.has(SAVED_KEY), false);
  assert.notEqual(DRAFT_KEY, SAVED_KEY);
});

test("saving twice keeps one copy and unfinished or damaged records are refused", () => {
  const cast = castRest(emptyCast(), "", coins(1, 0, 0));
  const once = saveCast([], cast, "a", 0);
  assert.equal(saveCast(once, cast, "a", 5), once);
  assert.deepEqual(saveCast([], castOne(emptyCast(), 0, ""), "b", 0), []);
  for (const raw of [null, "", "{", "{}", '[{"lines":[1]}]']) assert.deepEqual(parseSaved(raw, 0), []);
  assert.deepEqual(parseDraft('{"rules":"khac","lines":[7]}'), emptyCast());
  assert.deepEqual(parseDraft(JSON.stringify(cast)), cast);
});

test("the copied text holds the question only when asked", () => {
  const cast = castRest(emptyCast(), "chuyện riêng", coins(1, 1, 1));
  assert.ok(!castText(cast, false).includes("chuyện riêng"));
  assert.ok(castText(cast, true).includes("chuyện riêng"));
});

test("search works without accents, by number and by trigram; addresses stop at 64", () => {
  assert.deepEqual(searchHexagrams("thuy loi truan").map(item => item.number), [3]);
  assert.deepEqual(searchHexagrams("64").map(item => item.name), ["Hỏa Thủy Vị Tế"]);
  assert.equal(searchHexagrams("", TRIGRAMS[0].lines).length, 8);
  assert.deepEqual(searchHexagrams("", "100", "010").map(item => item.number), [3]);
  assert.equal(hexagramAt("1"), hexagramOf("111111"));
  for (const bad of ["0", "65", "99", "01", "1.5", "a", ""]) assert.equal(hexagramAt(bad), null, bad);
});

test("each hexagram has its own short text and a judgment in Han characters", () => {
  assert.equal(QUE_TEXT.length, 64);
  assert.equal(new Set(QUE_TEXT.map(text => text.idea)).size, 64);
  for (const text of QUE_TEXT) {
    const sentences = text.idea.split(/(?<=\.)\s+/).length;
    assert.ok(sentences >= 2 && sentences <= 4, text.idea);
    assert.match(text.judgment, /^[\p{Script=Han}\p{P}\s]+$/u);
  }
});
