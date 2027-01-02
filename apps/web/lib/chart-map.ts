import {hasId} from "./accounts.ts";
import {errorCode,errorTag,type Chart} from "./chart.ts";
import {list,maybe,one,shape,text,type Guard} from "./guards.ts";
import {isFacts,words,type Fact} from "./overview.ts";

/** The palaces as they follow each other from Mệnh. */
export const palaceIds=["menh","phu_mau","phuc_duc","dien_trach","quan_loc","no_boc","thien_di","tat_ach","tai_bach","tu_tuc",
  "phu_the","huynh_de"] as const;
export type PalaceId=(typeof palaceIds)[number];
/** What a palace is about in a word or two, and the question people bring to it. */
export const palaceWords:Record<PalaceId,{name:string;about:string;ask:string}>={
  menh:{name:"Mệnh",about:"con người",ask:"Tôi thật ra là người thế nào?"},
  phu_mau:{name:"Phụ Mẫu",about:"cha mẹ",ask:"Tôi và cha mẹ hiểu nhau tới đâu?"},
  phuc_duc:{name:"Phúc Đức",about:"tinh thần",ask:"Điều gì làm lòng tôi yên?"},
  dien_trach:{name:"Điền Trạch",about:"nhà cửa",ask:"Chỗ ở nào hợp với tôi?"},
  quan_loc:{name:"Quan Lộc",about:"công việc",ask:"Việc gì làm tôi lên tay?"},
  no_boc:{name:"Nô Bộc",about:"bạn bè",ask:"Ai thật sự đứng về phía tôi?"},
  thien_di:{name:"Thiên Di",about:"ra ngoài",ask:"Bước ra ngoài, tôi khác ở nhà ra sao?"},
  tat_ach:{name:"Tật Ách",about:"sức bền",ask:"Bị dồn thì tôi căng ở đâu trước?"},
  tai_bach:{name:"Tài Bạch",about:"tiền bạc",ask:"Tiền đến lối nào, hay rơi ở đâu?"},
  tu_tuc:{name:"Tử Tức",about:"con cái",ask:"Tôi chăm và dạy lớp sau kiểu gì?"},
  phu_the:{name:"Phu Thê",about:"tình cảm",ask:"Tôi hợp người thế nào, hay vướng ở đâu?"},
  huynh_de:{name:"Huynh Đệ",about:"anh em",ask:"Anh chị em tôi dựa vào nhau ra sao?"},
};
export const isPalaceId=(value:unknown):value is PalaceId=>palaceIds.includes(value as PalaceId);

export type MapPoint={id:string;title:string;tone:"sang"|"toi";text:string;example:string|null;why:string|null;
  tip:string|null;facts:Fact[]};
export type MapPalace={id:PalaceId;name:string;question:string;about:string;coverage:"ready"|"partial"|"insufficient";
  limits:string|null;facts:Fact[];points:MapPoint[]};
export type Highlight={palace:PalaceId;name:string;title:string;text:string};
export type ChartMap={chart_version_id:string;rules_version:string;points_version:string;origin:"template";
  highlights:Highlight[];palaces:MapPalace[]};

const isPalace=one(...palaceIds) as Guard<PalaceId>;
const isMap=shape<ChartMap>({
  chart_version_id:text,rules_version:text,points_version:words,origin:one("template"),
  highlights:list(shape<Highlight>({palace:isPalace,name:words,title:words,text:words})),
  palaces:list(shape<MapPalace>({id:isPalace,name:words,question:words,about:words,
    coverage:one("ready","partial","insufficient"),limits:maybe(words),facts:isFacts,
    points:list(shape<MapPoint>({id:words,title:words,tone:one("sang","toi"),text:words,example:maybe(words),why:maybe(words),
      tip:maybe(words),facts:isFacts}))})),
});

/** A map of another chart, or one with a palace missing, is refused. */
export function readMap(value:unknown,chart:Chart):ChartMap|null {
  return isMap(value) && value.chart_version_id===chart.chart_version_id && value.rules_version===chart.rules_version &&
    value.highlights.length<=3 && value.palaces.map(item=>item.id).join()===palaceIds.join()?value:null;
}

export const coverageNames={ready:"Sẵn sàng",partial:"Đọc được một phần",insufficient:"Cần thêm căn cứ"} as const;

/** The first points are read at once. The rest wait behind a line, so that a palace with many stars stays readable. */
export const firstPoints=4;

export type MapResult={status:"ready";map:ChartMap}|{status:"review"|"retry";message:string};
const unreachable="Chưa tải được bản đồ lá số. Lá số không bị ảnh hưởng. Hãy thử lại.";
const review:Record<number,string>={
  401:"Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại để đọc bản đồ.",
  403:"Bản đồ lá số không khả dụng cho phiên này.",
  404:"Lá số không còn trong phiên này nên không đọc được bản đồ.",
  410:"Bản nháp đã hết hạn. Hãy lập lại lá số để đọc bản đồ.",
};

/** profile is the ID of a saved profile, or null for the guest's own chart. Null means the reader left. */
export async function loadMap(chart:Chart,profile:string|null,signal:AbortSignal,send=fetch):Promise<MapResult|null> {
  if (profile!==null && !hasId(profile)) return {status:"review",message:review[404]!};
  const path=profile===null?`/v1/charts/${chart.chart_version_id}`:`/v1/profiles/${profile}`;
  try {
    const response=await send(`${path}/map`,{
      method:"GET",credentials:"same-origin",redirect:"error",cache:"no-store",referrerPolicy:"no-referrer",
      signal:AbortSignal.any([signal,AbortSignal.timeout(10000)]),
    });
    if (response.status!==200) {
      const tag=errorTag(response.status,await errorCode(response));
      const message=review[response.status];
      if (signal.aborted) return null;
      return message?{status:"review",message:message+tag}:{status:"retry",message:unreachable+tag};
    }
    const map=readMap(await response.json(),chart);
    if (signal.aborted) return null;
    return map?{status:"ready",map}:
      {status:"retry",message:"Bản đồ trả về không khớp hợp đồng. Hãy tải lại hoặc báo lỗi."};
  } catch {
    return signal.aborted?null:{status:"retry",message:unreachable};
  }
}
