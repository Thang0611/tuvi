import {accountRequests,AccountRequestError,hasId} from "./accounts.ts";
import {refuse} from "./admin.ts";
import {count,flag,id,list,maybe,names,one,record,shape,text} from "./guards.ts";
import {authorships,editions,isPages,isReview,type Review} from "./sources.ts";

export const places={
  menh:"Mệnh",phu_mau:"Phụ Mẫu",phuc_duc:"Phúc Đức",dien_trach:"Điền Trạch",quan_loc:"Quan Lộc",no_boc:"Nô Bộc",
  thien_di:"Thiên Di",tat_ach:"Tật Ách",tai_bach:"Tài Bạch",tu_tuc:"Tử Tức",phu_the:"Phu Thê",
  huynh_de:"Huynh Đệ",than:"Thân",
} as const;
export type Place=keyof typeof places;
export const kinds={
  luat:"Luật, xét được trọn điều kiện",
  ban_cau_truc:"Xét được một phần điều kiện",
  doan_van:"Đoạn văn, chỉ để giải thích",
} as const;
export type Kind=keyof typeof kinds;
export const filters={...kinds,cach_ly:"Bị cách ly, không dùng"} as const;
export const problems:Record<string,string>={
  impossible:"Không lá số nào thỏa được điều kiện, nên câu chữ có lỗi",
  overlap:"Hai gạch cùng đề mục nhận cùng một trường hợp mà nói khác nhau",
  casting:"Câu dạy cách an sao, không phải lời luận",
  naming:"Câu chỉ đặt tên cho một thế sao, không có lời luận",
};
const layers={khung:"",rieng:"",nen:""} as const;
const polarities={tot:"",xau:"",lan:"",khong_ro:""} as const;

export type Pack={id:string;source:string;title:string;imported_at:string;ready:boolean;lines:number;
  kinds:Record<Kind,number>;quarantined:number;verified:number;rejected:number};
export type Source={id:string;title:string;revoked_at:string|null;revoked_reason:string};
export type KnowledgeRelease={version:string;reason:string;author:string|null;created_at:string;serving:boolean;
  packs:string[]};
export type Board={channel:{version:string|null;revision:number;changed_at:string};sources:Source[];packs:Pack[];
  releases:KnowledgeRelease[]};
export type Unit={position:number;id:string;scope:Place[];path:string[];pages:number[];quote:string;
  condition:string|null;kind:Kind;layer:keyof typeof layers;polarity:keyof typeof polarities;care:string[];
  notes:string[];problems:string[];expert:Review|null};
export type PackDetail={
  pack:Pack;
  profile:{author:string;authorship:keyof typeof authorships;edition:keyof typeof editions;lineage:string;
    school:string;rights:string;options:Record<string,string[]>;differences:string[];corrections:number};
  problems:Record<string,number>;units:Unit[];next:number|null;
};
export type Filter={scope:string;kind:string;after:number|null};

const isPack=shape<Pack>({id,source:text,title:text,imported_at:text,ready:flag,lines:count,
  kinds:shape<Pack["kinds"]>({luat:count,ban_cau_truc:count,doan_van:count}),quarantined:count,verified:count,
  rejected:count});
const isBoard=shape<Board>({
  channel:shape<Board["channel"]>({version:maybe(text),revision:count,changed_at:text}),
  sources:list(shape<Source>({id:text,title:text,revoked_at:maybe(text),revoked_reason:text})),
  packs:list(isPack),
  releases:list(shape<KnowledgeRelease>({version:text,reason:text,author:maybe(text),created_at:text,serving:flag,
    packs:list(id)})),
});
const isDetail=shape<PackDetail>({
  pack:isPack,
  profile:shape<PackDetail["profile"]>({author:text,authorship:one(...names(authorships)),
    edition:one(...names(editions)),lineage:text,school:text,rights:text,options:record(list(text)),
    differences:list(text),corrections:count}),
  problems:record(count),
  units:list(shape<Unit>({position:count,id:text,scope:list(one(...names(places))),path:list(text),pages:isPages,quote:text,
    condition:maybe(text),kind:one(...names(kinds)),layer:one(...names(layers)),polarity:one(...names(polarities)),
    care:list(text),notes:list(text),problems:list(text),expert:maybe(isReview)})),
  next:maybe(count),
});

export function knowledgeClient(send:typeof fetch=fetch) {
  const {json}=accountRequests(send,refuse);
  const path="/v1/admin/knowledge";
  return {
    board:(signal?:AbortSignal)=>json(path,{signal},isBoard),
    async pack(ident:string,{scope,kind,after}:Filter,signal?:AbortSignal) {
      if (!hasId(ident)) throw new AccountRequestError(422);
      const query=new URLSearchParams();
      if (scope) query.set("scope",scope);
      if (kind) query.set("kind",kind);
      if (after!==null) query.set("after",String(after));
      return json(`${path}/packs/${ident}${query.size?`?${query}`:""}`,{signal},isDetail);
    },
    publish:(version:string,packs:string[],revision:number,reason:string,signal?:AbortSignal)=>
      json(`${path}/releases`,{method:"POST",body:{version,packs,revision,reason},signal},isBoard),
    rollback:(version:string|null,revision:number,reason:string,signal?:AbortSignal)=>
      json(`${path}/rollback`,{method:"POST",body:{version,revision,reason},signal},isBoard),
    async setSource(source:string,revoked:boolean,revision:number,reason:string,signal?:AbortSignal) {
      if (!/^[a-z0-9-]{2,40}$/.test(source)) throw new AccountRequestError(422);
      return json(`${path}/sources/${source}`,{method:"PUT",body:{revoked,revision,reason},signal},isBoard);
    },
  };
}
export const knowledgeApi=knowledgeClient();

/** What visitors read right now. open is false when no sentence of any book reaches them. */
export function servingText({channel,releases,packs,sources}:Board) {
  if (channel.version===null)
    return {open:false,text:"Chưa phục vụ tri thức nào. Lá số vẫn hiện, phần tổng quan ghi là chưa có tài liệu."};
  const release=releases.find(item=>item.serving);
  const used=packs.filter(item=>release?.packs.includes(item.id));
  const gone=new Set(sources.filter(item=>item.revoked_at!==null).map(item=>item.id));
  const list=(revoked:boolean)=>used.filter(item=>gone.has(item.source)===revoked).map(item=>item.title).join(", ");
  const left=list(false);
  if (!left) return {open:false,text:`Sách của bản ${channel.version} đã bị thu hồi hết, nên khách không đọc câu sách nào. `+
    "Hãy dùng lại sách hoặc phát hành bản khác."};
  const lost=list(true);
  return {open:true,text:`Khách đang đọc bản ${channel.version}, gồm ${left}.${lost?` Đã thu hồi: ${lost}.`:""}`};
}

/** The newest usable pack of each source. The API lists the newest first. */
export function latestPacks(packs:Pack[]):Pack[] {
  const found=new Map<string,Pack>();
  for (const pack of packs) if (pack.ready && !found.has(pack.source)) found.set(pack.source,pack);
  return [...found.values()];
}

/** A free name for today, so publishing needs no thinking about names. */
export function nextVersion(releases:{version:string}[],day:string):string {
  const taken=new Set(releases.map(item=>item.version));
  const base=`tri-thuc-${day}`;
  let version=base;
  for (let i=2;taken.has(version);i++) version=`${base}.${i}`;
  return version;
}
