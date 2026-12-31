import {hasId} from "./accounts.ts";
import {errorCode,errorTag,type Chart} from "./chart.ts";
import {count,flag,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";
import {authorships,editions,isPages,isReview,type Review} from "./sources.ts";

export const sections={menh:"Cung Mệnh",than:"Cung Thân",menh_cuc:"Mệnh và Cục"} as const;
const groups={
  chinh_tinh:"Chính tinh",tu_hoa:"Tứ Hóa",sat_tinh:"Sát tinh",tuan_triet:"Tuần, Triệt",phu_tinh:"Phụ tinh khác",
} as const;
const labels={
  chua_co:"chưa có tài liệu",mot_nguon:"một nguồn",nhieu_nguon:"nhiều nguồn độc lập",trai_nhau:"các nguồn trái nhau",
} as const;

export type Line={text:string;facts:string[]};
type Quotation={id:string;quote:string;source:string;pages:number[];path:string[]};
export type Fact={id:string;text:string};
export type Statement=Quotation & {about:string|null;facts:Fact[];general:boolean;borrowed:boolean;
  /** It also names a star, a year or a place that nobody looked for in this chart. */
  partial:boolean;opposed:string[];expert:Review|null};
export type Reason={text:string;detail:string};
export type Open=Quotation & {reasons:Reason[]};
export type Coverage={group:keyof typeof groups;facts:number;cited:number;label:keyof typeof labels};
export type Section={id:keyof typeof sections;palace:string|null;facts:Line[];links:Line[];statements:Statement[];
  hidden:number;open:Open[];open_hidden:number;coverage:Coverage[]};
export type Book={id:string;title:string;author:string;authorship:keyof typeof authorships;edition:keyof typeof editions;
  school:string};
export type Overview={chart_version_id:string;rules_version:string;knowledge_version:string|null;origin:"template";
  sources:Book[];sections:Section[]};

export const words:Guard<string>=(value):value is string=>text(value) && !!value.trim();
export const some=<T>(guard:Guard<T>):Guard<T[]>=>(value):value is T[]=>list(guard)(value) && value.length>0;
export const isLines=list(shape<Line>({text:words,facts:some(words)}));
export const isFacts=some(shape<Fact>({id:words,text:words}));
export const isBooks=list(shape<Book>({id:words,title:words,author:text,authorship:one(...names(authorships)),
  edition:one(...names(editions)),school:text}));
const quotation={id:words,quote:words,source:words,pages:isPages,path:list(text)};
export const isStatements=list(shape<Statement>({...quotation,about:maybe(words),facts:isFacts,
  general:flag,borrowed:flag,partial:flag,opposed:list(words),expert:maybe(isReview)}));
const isOverview=shape<Overview>({
  chart_version_id:text,rules_version:text,knowledge_version:maybe(words),origin:one("template"),
  sources:isBooks,
  sections:list(shape<Section>({id:one(...names(sections)),palace:maybe(words),facts:isLines,links:isLines,
    statements:isStatements,
    hidden:count,open:list(shape<Open>({...quotation,reasons:some(shape<Reason>({text:words,detail:text}))})),
    open_hidden:count,
    coverage:list(shape<Coverage>({group:one(...names(groups)),facts:count,cited:count,label:one(...names(labels))}))})),
});

/** A quotation from a book the reply does not name has no source to show, so the reply is refused. */
export function readOverview(value:unknown,chart:Chart):Overview|null {
  if (!isOverview(value) || value.chart_version_id!==chart.chart_version_id || value.rules_version!==chart.rules_version ||
      value.sections.map(section=>section.id).join()!==names(sections).join()) return null;
  const books=new Set(value.sources.map(source=>source.id));
  return value.sections.every(({statements,open})=>
    [...statements,...open].every(item=>books.has(item.source)))?value:null;
}

export type OverviewResult={status:"ready";overview:Overview}|{status:"review"|"retry";message:string};
const unreachable="Chưa tải được phần đọc tổng quan. Lá số không bị ảnh hưởng. Hãy thử lại.";
const review:Record<number,string>={
  401:"Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại để đọc tổng quan.",
  403:"Phần đọc tổng quan không khả dụng cho phiên này.",
  404:"Lá số không còn trong phiên này nên không đọc được tổng quan.",
  410:"Bản nháp đã hết hạn. Hãy đối chiếu lại để đọc tổng quan.",
};

/** profile is the ID of a saved profile, or null for the guest's own chart. Null means the reader left. */
export async function loadOverview(chart:Chart,profile:string|null,signal:AbortSignal,send=fetch):
  Promise<OverviewResult|null> {
  if (profile!==null && !hasId(profile)) return {status:"review",message:review[404]!};
  const path=profile===null?`/v1/charts/${chart.chart_version_id}`:`/v1/profiles/${profile}`;
  try {
    const response=await send(`${path}/overview`,{
      method:"GET",credentials:"same-origin",redirect:"error",cache:"no-store",referrerPolicy:"no-referrer",
      signal:AbortSignal.any([signal,AbortSignal.timeout(10000)]),
    });
    if (response.status!==200) {
      const tag=errorTag(response.status,await errorCode(response));
      const message=review[response.status];
      if (signal.aborted) return null;
      return message?{status:"review",message:message+tag}:{status:"retry",message:unreachable+tag};
    }
    const overview=readOverview(await response.json(),chart);
    if (signal.aborted) return null;
    return overview?{status:"ready",overview}:
      {status:"retry",message:"Phần đọc tổng quan trả về không khớp hợp đồng. Hãy tải lại hoặc báo lỗi."};
  } catch {
    return signal.aborted?null:{status:"retry",message:unreachable};
  }
}

/** The API sorts statements by what they are about, so neighbours form the groups. */
export function groupStatements(statements:Statement[]) {
  const found:{about:string|null;items:Statement[]}[]=[];
  for (const item of statements) {
    const last=found.at(-1);
    if (last && last.about===item.about) last.items.push(item);
    else found.push({about:item.about,items:[item]});
  }
  return found;
}

/** The server puts this where a book speaks too harshly to be printed here. */
export const cut="(…)";
export const isCut=(items:{quote:string}[])=>items.some(item=>item.quote.includes(cut));
/** Goes on after the words that promise a quotation is whole. */
export const exceptCut=(items:{quote:string}[])=>isCut(items)?`, trừ chỗ có dấu ${cut}`:"";

/** Every statement on the page, with the title of the section that shows it. */
export const shownIn=({sections:parts}:Overview)=>
  new Map(parts.flatMap(part=>part.statements.map(item=>[item.id,sections[part.id]] as [string,string])));

/** Says that another sentence claims the opposite, also when that sentence is not shown.
 *  elsewhere is what other sections show, from shownIn(). */
export function oppositeText(statement:Statement,shown:Statement[],elsewhere:Map<string,string>=new Map()):string|null {
  if (!statement.opposed.length) return null;
  const here=new Set(shown.map(item=>item.id));
  const others=statement.opposed.filter(id=>!here.has(id));
  const titles=[...new Set(others.flatMap(id=>elsewhere.get(id)??[]))];
  const parts=[
    others.length<statement.opposed.length && "Có câu nói ngược lại ở cùng mục này.",
    titles.length>0 && `Có câu nói ngược lại ở mục ${titles.join(", ")}.`,
    others.some(id=>!elsewhere.has(id)) && "Có câu nói ngược lại nhưng không hiện vì lời nặng nề.",
  ];
  return parts.filter(Boolean).join(" ");
}

/** Why no book speaks in this overview, or null when one does. */
export function gapText({knowledge_version,sources}:Overview) {
  if (knowledge_version===null) return "Chưa có tài liệu nào được dùng, nên phần này chỉ có dữ kiện của lá số.";
  return sources.length?null:"Sách đang dùng an sao khác lá số này, nên máy không áp câu nào. Phần này chỉ có dữ kiện của lá số.";
}

export function emptyText({id,palace,hidden}:Section) {
  if (id==="than" && palace==="menh") return "Thân đóng ngay cung Mệnh, nên đọc chung với mục Cung Mệnh ở trên.";
  return hidden?"Các câu sách khớp với mục này đều không hiện.":"Chưa có câu sách nào khớp với mục này.";
}

export const coverageText=({group,facts,cited,label}:Coverage)=>`${groups[group]} ${cited}/${facts} (${labels[label]})`;

export function reasonText({text,detail}:Reason) {
  return text.charAt(0).toUpperCase()+text.slice(1)+(detail?`: ${detail}`:"");
}
