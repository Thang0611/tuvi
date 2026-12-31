/** How a book and a statement of it are described, on the public page and in the staff area. */
import {count,list,one,names,shape,text,type Guard} from "./guards.ts";

export const editions={
  trang_in:"Ảnh trang in",go_lai:"Bản gõ lại",ocr:"Máy đọc từ ảnh",dich:"Bản dịch",dich_may:"Máy dịch",
} as const;
export const authorships={co_ten:"có tên tác giả",gan_ten:"gán tên",khong_ro:"không rõ tác giả"} as const;
export const verdicts={verified:"Đã xác minh",rejected:"Bị bác bỏ"} as const;

export type Review={verdict:keyof typeof verdicts;reviewer:string;reference:string;reviewed_on:string};
export const isReview=shape<Review>({verdict:one(...names(verdicts)),reviewer:text,reference:text,reviewed_on:text});
/** First and last page. */
export const isPages:Guard<number[]>=(value):value is number[]=>list(count)(value) && value.length===2;
export const pageText=([from,to]:number[])=>`trang ${from===to?from:`${from}–${to}`}`;
