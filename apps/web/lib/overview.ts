import {flag,list,maybe,names,one,shape,text,type Guard} from "./guards.ts";
import {authorships,editions,isPages,isReview,type Review} from "./sources.ts";

export type Line={text:string;facts:string[]};
type Quotation={id:string;quote:string;source:string;pages:number[];path:string[]};
export type Fact={id:string;text:string};
export type Statement=Quotation & {about:string|null;facts:Fact[];general:boolean;borrowed:boolean;
  /** It also names a star, a year or a place that nobody looked for in this chart. */
  partial:boolean;opposed:string[];expert:Review|null};
export type Book={id:string;title:string;author:string;authorship:keyof typeof authorships;edition:keyof typeof editions;
  school:string};
export const words:Guard<string>=(value):value is string=>text(value) && !!value.trim();
export const some=<T>(guard:Guard<T>):Guard<T[]>=>(value):value is T[]=>list(guard)(value) && value.length>0;
export const isLines=list(shape<Line>({text:words,facts:some(words)}));
export const isFacts=some(shape<Fact>({id:words,text:words}));
export const isBooks=list(shape<Book>({id:words,title:words,author:text,authorship:one(...names(authorships)),
  edition:one(...names(editions)),school:text}));
const quotation={id:words,quote:words,source:words,pages:isPages,path:list(text)};
export const isStatements=list(shape<Statement>({...quotation,about:maybe(words),facts:isFacts,
  general:flag,borrowed:flag,partial:flag,opposed:list(words),expert:maybe(isReview)}));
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

/** Says that another sentence claims the opposite, also when that sentence is not shown. */
export function oppositeText(statement:Statement,shown:Statement[]):string|null {
  if (!statement.opposed.length) return null;
  const here=new Set(shown.map(item=>item.id));
  const others=statement.opposed.filter(id=>!here.has(id));
  return [
    others.length<statement.opposed.length && "Có câu nói ngược lại ở cùng mục này.",
    others.length>0 && "Có câu nói ngược lại nhưng không hiện vì lời nặng nề.",
  ].filter(Boolean).join(" ");
}
