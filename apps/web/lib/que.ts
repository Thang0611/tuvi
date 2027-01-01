/** Gieo quẻ ba đồng xu và tra 64 quẻ. Chạy hoàn toàn trong trình duyệt, không gọi máy chủ. */

export const CAST_RULES = "ba-dong-xu-1";
export const DRAFT_KEY = "tuvi.que.dang-gieo";
export const SAVED_KEY = "tuvi.que.da-luu";
export const SAVE_DAYS = 30;
export const QUESTION_LIMIT = 300;
/** Hai lần bấm gần nhau hơn mức này được coi là một. */
export const PRESS_GAP_MS = 500;

/** Bát quái. `lines` đọc từ hào dưới lên, 1 là dương. */
export const TRIGRAMS = [
  {lines: "111", name: "Càn", image: "Thiên", thing: "trời"},
  {lines: "110", name: "Đoài", image: "Trạch", thing: "đầm"},
  {lines: "101", name: "Ly", image: "Hỏa", thing: "lửa"},
  {lines: "100", name: "Chấn", image: "Lôi", thing: "sấm"},
  {lines: "011", name: "Tốn", image: "Phong", thing: "gió"},
  {lines: "010", name: "Khảm", image: "Thủy", thing: "nước"},
  {lines: "001", name: "Cấn", image: "Sơn", thing: "núi"},
  {lines: "000", name: "Khôn", image: "Địa", thing: "đất"},
] as const;
export type Trigram = (typeof TRIGRAMS)[number];

// Tên đầy đủ và sáu hào (từ dưới lên) theo thứ tự Văn Vương.
const ROWS: readonly (readonly [string, string])[] = [
  ["Thuần Càn","111111"],
  ["Thuần Khôn","000000"],
  ["Thủy Lôi Truân","100010"],
  ["Sơn Thủy Mông","010001"],
  ["Thủy Thiên Nhu","111010"],
  ["Thiên Thủy Tụng","010111"],
  ["Địa Thủy Sư","010000"],
  ["Thủy Địa Tỷ","000010"],
  ["Phong Thiên Tiểu Súc","111011"],
  ["Thiên Trạch Lý","110111"],
  ["Địa Thiên Thái","111000"],
  ["Thiên Địa Bĩ","000111"],
  ["Thiên Hỏa Đồng Nhân","101111"],
  ["Hỏa Thiên Đại Hữu","111101"],
  ["Địa Sơn Khiêm","001000"],
  ["Lôi Địa Dự","000100"],
  ["Trạch Lôi Tùy","100110"],
  ["Sơn Phong Cổ","011001"],
  ["Địa Trạch Lâm","110000"],
  ["Phong Địa Quan","000011"],
  ["Hỏa Lôi Phệ Hạp","100101"],
  ["Sơn Hỏa Bí","101001"],
  ["Sơn Địa Bác","000001"],
  ["Địa Lôi Phục","100000"],
  ["Thiên Lôi Vô Vọng","100111"],
  ["Sơn Thiên Đại Súc","111001"],
  ["Sơn Lôi Di","100001"],
  ["Trạch Phong Đại Quá","011110"],
  ["Thuần Khảm","010010"],
  ["Thuần Ly","101101"],
  ["Trạch Sơn Hàm","001110"],
  ["Lôi Phong Hằng","011100"],
  ["Thiên Sơn Độn","001111"],
  ["Lôi Thiên Đại Tráng","111100"],
  ["Hỏa Địa Tấn","000101"],
  ["Địa Hỏa Minh Di","101000"],
  ["Phong Hỏa Gia Nhân","101011"],
  ["Hỏa Trạch Khuê","110101"],
  ["Thủy Sơn Kiển","001010"],
  ["Lôi Thủy Giải","010100"],
  ["Sơn Trạch Tổn","110001"],
  ["Phong Lôi Ích","100011"],
  ["Trạch Thiên Quải","111110"],
  ["Thiên Phong Cấu","011111"],
  ["Trạch Địa Tụy","000110"],
  ["Địa Phong Thăng","011000"],
  ["Trạch Thủy Khốn","010110"],
  ["Thủy Phong Tỉnh","011010"],
  ["Trạch Hỏa Cách","101110"],
  ["Hỏa Phong Đỉnh","011101"],
  ["Thuần Chấn","100100"],
  ["Thuần Cấn","001001"],
  ["Phong Sơn Tiệm","001011"],
  ["Lôi Trạch Quy Muội","110100"],
  ["Lôi Hỏa Phong","101100"],
  ["Hỏa Sơn Lữ","001101"],
  ["Thuần Tốn","011011"],
  ["Thuần Đoài","110110"],
  ["Phong Thủy Hoán","010011"],
  ["Thủy Trạch Tiết","110010"],
  ["Phong Trạch Trung Phu","110011"],
  ["Lôi Sơn Tiểu Quá","001100"],
  ["Thủy Hỏa Ký Tế","101010"],
  ["Hỏa Thủy Vị Tế","010101"],
];

export type Hexagram = {number: number; name: string; lines: string; lower: Trigram; upper: Trigram};

function trigram(lines: string): Trigram {
  const found = TRIGRAMS.find(item => item.lines === lines);
  if (!found) throw new Error("Không có quái này");
  return found;
}

export const HEXAGRAMS: readonly Hexagram[] = ROWS.map(([name, lines], index) =>
  ({number: index + 1, name, lines, lower: trigram(lines.slice(0, 3)), upper: trigram(lines.slice(3))}));

export function hexagramOf(lines: string): Hexagram {
  const found = HEXAGRAMS.find(item => item.lines === lines);
  if (!found) throw new Error("Không có quẻ này");
  return found;
}

/** Số quẻ trong địa chỉ trang: chỉ 1 đến 64, không số 0 đứng đầu. */
export function hexagramAt(text: string): Hexagram | null {
  return /^[1-9][0-9]?$/.test(text) ? HEXAGRAMS[Number(text) - 1] ?? null : null;
}

/** Bỏ dấu để tìm. */
export function plain(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").replace(/[đĐ]/g, "d").toLowerCase().trim().replace(/\s+/g, " ");
}

export function searchHexagrams(query: string, lower = "", upper = ""): Hexagram[] {
  const wanted = plain(query);
  return HEXAGRAMS.filter(item => {
    if (lower && item.lower.lines !== lower) return false;
    if (upper && item.upper.lines !== upper) return false;
    if (!wanted) return true;
    if (/^\d+$/.test(wanted)) return item.number === Number(wanted);
    return plain(item.name).includes(wanted);
  });
}

// Đồng xu

/** Chặn lần bấm thứ hai của một cú nhấn đúp hay phím bị giữ. */
export const pressAllowed = (now: number, last: number): boolean => now - last >= PRESS_GAP_MS;

export type RandomBytes = (bytes: Uint8Array<ArrayBuffer>) => unknown;
const secure: RandomBytes = bytes => crypto.getRandomValues(bytes);

/** Ba đồng xu, ngửa tính 3, sấp tính 2. Tổng 6, 7, 8, 9 có xác suất 1/8, 3/8, 3/8, 1/8. */
export function tossLine(random: RandomBytes = secure): number {
  const coins = new Uint8Array(3);
  random(coins);
  return coins.reduce((total, byte) => total + 2 + (byte & 1), 0);
}

export type Cast = {rules: typeof CAST_RULES; question: string; lines: number[]};

/**
 * Gieo thêm đúng một hào. `step` là số hào người bấm đang nhìn thấy: nếu lượt gieo đã đi tiếp thì
 * không gieo nữa. Câu hỏi chỉ được nhận ở hào đầu và không đi vào nguồn ngẫu nhiên.
 */
export function castOne(cast: Cast, step: number, question: string, random: RandomBytes = secure): Cast {
  if (cast.lines.length !== step || step >= 6) return cast;
  return {
    rules: CAST_RULES,
    question: step === 0 ? question.trim().slice(0, QUESTION_LIMIT) : cast.question,
    lines: [...cast.lines, tossLine(random)],
  };
}

/** Gieo nốt các hào còn thiếu, giữ nguyên hào đã có. */
export function castRest(cast: Cast, question: string, random: RandomBytes = secure): Cast {
  let next = cast;
  while (next.lines.length < 6) next = castOne(next, next.lines.length, question, random);
  return next;
}

export const emptyCast = (): Cast => ({rules: CAST_RULES, question: "", lines: []});

export const lineName = (value: number): string =>
  value === 6 ? "Âm động" : value === 7 ? "Dương" : value === 8 ? "Âm" : "Dương động";

export type Reading = {primary: Hexagram; moving: number[]; changed: Hexagram | null};

/** Quẻ chủ, các hào động (đánh số 1 đến 6 từ dưới lên) và quẻ biến. Chỉ hào 6 và 9 đổi. */
export function readCast(values: readonly number[]): Reading {
  if (values.length !== 6 || !values.every(value => [6, 7, 8, 9].includes(value))) throw new Error("Cần đủ sáu hào");
  const primary = values.map(value => value % 2).join("");
  const changed = values.map(value => value === 6 ? 1 : value === 9 ? 0 : value % 2).join("");
  const moving = values.flatMap((value, index) => value === 6 || value === 9 ? [index + 1] : []);
  return {primary: hexagramOf(primary), moving, changed: moving.length ? hexagramOf(changed) : null};
}

// Lưu trên máy

function isCast(value: unknown): value is Cast {
  if (typeof value !== "object" || value === null) return false;
  const cast = value as Record<string, unknown>;
  return cast.rules === CAST_RULES && typeof cast.question === "string" && cast.question.length <= QUESTION_LIMIT &&
    Array.isArray(cast.lines) && cast.lines.length <= 6 && cast.lines.every(line => [6, 7, 8, 9].includes(line as number));
}

function json(raw: string | null): unknown {
  try { return raw === null ? null : JSON.parse(raw); } catch { return null; }
}

export function parseDraft(raw: string | null): Cast {
  const value = json(raw);
  return isCast(value) ? {rules: CAST_RULES, question: value.question, lines: value.lines} : emptyCast();
}

export type SavedCast = Cast & {id: string; savedAt: number; expiresAt: number};

/** Bản đã lưu còn hạn. Bản hỏng hoặc quá hạn bị bỏ hẳn, kể cả câu hỏi. */
export function parseSaved(raw: string | null, now: number): SavedCast[] {
  const value = json(raw);
  if (!Array.isArray(value)) return [];
  return value.filter((item): item is SavedCast => isCast(item) && item.lines.length === 6 &&
    typeof (item as SavedCast).id === "string" && Number.isFinite((item as SavedCast).savedAt) &&
    Number.isFinite((item as SavedCast).expiresAt) && (item as SavedCast).expiresAt > now);
}

export function saveCast(items: SavedCast[], cast: Cast, id: string, now: number): SavedCast[] {
  if (cast.lines.length !== 6 || items.some(item => item.id === id)) return items;
  return [{...cast, id, savedAt: now, expiresAt: now + SAVE_DAYS * 86_400_000}, ...items];
}

export type Store = Pick<Storage, "getItem" | "setItem" | "removeItem">;

/** Đọc danh sách đã lưu và ghi lại ngay để bản quá hạn không còn nằm trên máy. */
export function loadSaved(store: Store, now: number): SavedCast[] {
  const items = parseSaved(store.getItem(SAVED_KEY), now);
  storeSaved(store, items);
  return items;
}

export function storeSaved(store: Store, items: SavedCast[]): void {
  if (items.length) store.setItem(SAVED_KEY, JSON.stringify(items));
  else store.removeItem(SAVED_KEY);
}

// Chép

export const DISCLAIMER = "Gieo quẻ để tham khảo và giải trí.";

const hexagramLine = (label: string, item: Hexagram) =>
  `${label}: ${item.number}. ${item.name} (trên ${item.upper.name}, dưới ${item.lower.name})`;

/** Câu hỏi chỉ có trong bản chép khi khách chọn đưa vào. */
export function castText(cast: Cast, withQuestion: boolean): string {
  const {primary, moving, changed} = readCast(cast.lines);
  return [
    ...(withQuestion && cast.question ? ["Câu hỏi: " + cast.question] : []),
    "Sáu hào từ dưới lên: " + cast.lines.join(", "),
    hexagramLine("Quẻ chủ", primary),
    changed ? "Hào động: " + moving.join(", ") : "Quẻ tĩnh, không có hào động.",
    ...(changed ? [hexagramLine("Quẻ biến", changed)] : []),
    DISCLAIMER,
  ].join("\n");
}

export function hexagramText(item: Hexagram, text: {han: string; judgment: string; idea: string}): string {
  return [
    `Quẻ ${item.number}. ${item.name} (${text.han})`,
    `Ngoại quái: ${item.upper.name} (${item.upper.thing}). Nội quái: ${item.lower.name} (${item.lower.thing}).`,
    "Ý chính: " + text.idea,
    "Lời Thoán (chữ Hán): " + text.judgment,
    DISCLAIMER,
  ].join("\n");
}
