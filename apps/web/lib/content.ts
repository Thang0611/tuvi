export const topics = {
  "gioi-thieu":"Giới thiệu", "huong-dan":"Hướng dẫn", "cau-hoi":"Câu hỏi thường gặp",
  "lien-he":"Liên hệ", "don-vi":"Thông tin đơn vị", "dieu-khoan":"Điều khoản",
  "rieng-tu":"Quyền riêng tư", "bang-gia":"Bảng giá", "giao-nhan":"Giao nhận", "hoan-tien":"Hoàn tiền"
} as const;
export type Topic = keyof typeof topics;
export const isTopic = (slug:string): slug is Topic => Object.hasOwn(topics,slug);
export type Palace = {name:string; stars:string[]};
export type Example = {is_example:true; version:number; palaces:Palace[]};
type Page = {slug:Topic; version:number; title:string; body:string};
export const endpoint = (slug:Topic | null) => slug ? "/v1/pages/" + slug : "/v1/examples/default";

function fields(value:unknown, keys:string[]): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value) &&
    Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value,key));
}
function text(value:unknown,max:number): value is string {
  return typeof value === "string" && value.length <= 2 * max && !!value.trim() && [...value].length <= max;
}
function isPalace(value:unknown): value is Palace {
  return fields(value,["name","stars"]) && text(value.name,80) && Array.isArray(value.stars) &&
    value.stars.length <= 100 && value.stars.every(star => text(star,80));
}

export function parseContent(slug:Topic | null, value:unknown): Example | Page | null {
  if (!fields(value,slug ? ["slug","version","title","body"] : ["is_example","version","palaces"])) return null;
  const {version} = value;
  if (typeof version !== "number" || !Number.isInteger(version) || version < 1 || version > 2147483647) return null;
  if (slug) {
    if (value.slug !== slug || !text(value.title,200) || !text(value.body,20000)) return null;
    return {slug,version,title:value.title,body:value.body};
  }
  const {palaces} = value;
  if (value.is_example !== true || !Array.isArray(palaces) || palaces.length !== 12 ||
      !palaces.every(isPalace)) return null;
  // ECMAScript whitespace includes BOM but excludes Unicode NEXT LINE.
  const names = new Set(palaces.map(p => p.name.replace(/[\s\u0085]+/gu," ").trim().normalize("NFC")));
  if (names.has("") || names.size !== 12) return null;
  return {is_example:true,version,palaces};
}

/** The text of a page: a line that starts with "## " is a heading, lines that start with "- " are a list. */
export type Block = {kind:"heading" | "text"; text:string} | {kind:"list"; items:string[]};
export function blocks(body:string): Block[] {
  return body.split(/\n\s*\n/).map(part => part.trim()).filter(Boolean).map((part):Block => {
    const lines = part.split("\n");
    if (lines.length === 1 && part.startsWith("## ")) return {kind:"heading",text:part.slice(3).trim()};
    if (lines.every(line => line.startsWith("- "))) return {kind:"list",items:lines.map(line => line.slice(2).trim())};
    return {kind:"text",text:part};
  });
}

export async function relayContent(slug:string | null, send:typeof fetch = fetch) {
  const headers = new Headers({"Cache-Control":"no-store","X-Request-ID":crypto.randomUUID()});
  const failure = (status:404 | 503) => {
    if (status === 503) headers.set("Retry-After","5");
    return Response.json({
      code: status===404 ? "NOT_FOUND" : "CONTENT_UNAVAILABLE", request_id:headers.get("X-Request-ID")
    }, {status,headers});
  };
  if (slug !== null && !isTopic(slug)) return failure(404);
  try {
    const response = await send("http://api:8000" + endpoint(slug), {
      cache:"no-store", redirect:"error", signal:AbortSignal.timeout(2500)
    });
    const id = response.headers.get("X-Request-ID");
    if (id && /^[\da-f]{8}-(?:[\da-f]{4}-){3}[\da-f]{12}$/i.test(id)) headers.set("X-Request-ID",id);
    if (response.status===404) return failure(404);
    if (response.status===200) {
      const content = parseContent(slug,await response.json());
      if (content) return Response.json(content,{headers});
    }
  } catch {
    return failure(503);
  }
  return failure(503);
}
