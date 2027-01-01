"use client";

import {useCallback} from "react";
import {accountApi,type Profile} from "../lib/accounts";
import {useLoaded} from "./loaded";

/** What taking a seat shows to the others. The same words for the one who invites and the one invited. */
export function SeatScope() {
  return <ul>
    <li>Người mời và mọi người trong vòng (nhiều nhất 5 người) thấy tên hồ sơ, 12 cung, chính tinh, Can và Chi của
      năm sinh âm lịch, mệnh nạp âm.</li>
    <li>Họ không thấy ngày giờ sinh, sao phụ, bài luận, câu hỏi hay tệp PDF. Dù vậy, người rành Tử Vi có thể đoán gần
      đúng ngày giờ sinh.</li>
    <li>Rút lại lúc nào cũng được. Phần đối chiếu đóng ngay ở lần mở kế tiếp. Điều họ đã xem hoặc chép thì không lấy
      lại được.</li>
  </ul>;
}

/** Every saved profile, a page of 20 at a time. */
export function useProfiles(sessionLost:()=>void) {
  const load=useCallback(async(signal:AbortSignal)=>{
    const found:Profile[]=[];
    for (let page=1;page<=50;page++) {
      const next=await accountApi.history("","name",page,signal);
      found.push(...next.items);
      if (!next.has_more) break;
    }
    return found;
  },[]);
  return useLoaded(load,sessionLost);
}

export const profileText=(one:Profile)=>`${one.name} (sinh ${one.birth_date})`;
