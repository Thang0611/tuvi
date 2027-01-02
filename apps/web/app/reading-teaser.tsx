"use client";

import {accountsEnabled} from "../lib/accounts";
import {topicNames} from "../lib/readings";
import {PublicLink} from "./public-shell";

/** In the place of the articles on a chart that is not saved: what they are, and the way to them. */
export function ReadingTeaser() {
  return <section className="overview" aria-labelledby="teaser-title" data-reading-teaser="">
    <h2 id="teaser-title" tabIndex={-1}>Bài luận cho riêng lá số này</h2>
    <p>Bản đồ cho bạn từng ý. Bài luận nối các ý ấy thành một bài liền mạch: điều gì là trọng tâm, vì sao, khi nào thì khác đi,
      và nên làm gì. AI viết từ dữ kiện trong lá số của bạn. Bạn chọn một cung, hoặc một chuyên đề:{" "}
      {Object.values(topicNames).join(", ")}.</p>
    <p><PublicLink href="/#bai-mau" target="_blank" rel="noopener noreferrer">Đọc bài luận mẫu</PublicLink></p>
    {accountsEnabled?<>
      <p>Bài luận nằm trong tài khoản, nên bạn cần lưu lá số trước.</p>
      <div><button type="button" className="primary" onClick={()=>{
        const save=document.getElementById("claim-access");
        if (save?.getAttribute("aria-expanded")==="false") save.click();
        save?.focus({preventScroll:true});
        save?.scrollIntoView({block:"center"});
      }}>Lưu lá số để đọc bài luận</button></div>
    </>:<p>Phần này sắp mở.</p>}
  </section>;
}
