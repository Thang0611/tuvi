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
