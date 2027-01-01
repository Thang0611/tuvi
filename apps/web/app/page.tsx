import { PublicLink, PublicShell } from "./public-shell";
import { BirthForm } from "./birth-form";
import { Offers } from "./home-parts";
import { Sky } from "./symbols";
import "./home.css";

export const metadata = {title:"Tử Vi AI · Lập lá số và đọc bài luận có dẫn sách",
  description:"Lập lá số Tử Vi 12 cung miễn phí. Bài luận cho riêng lá số của bạn, mỗi ý kèm câu sách làm căn cứ."};

const book="Tử vi đẩu số tân biên, Vân Đằng Thái Thứ Lang";
const tools = [
  ["/van-han","Vận hạn"],["/bat-tu","Bát Tự"],["/lich","Lịch tháng"],["/chon-ngay","Chọn ngày"],
  ["/gieo-que","Gieo quẻ"],["/que","64 quẻ"],["/sao","Các sao"],["/kien-thuc","Kiến thức"],
] as const;

/** One claim of an article that the model wrote for a made-up birth, word for word, with the quotations it stands on. */
function Sample() {
  return <section className="home-part home-sample" id="bai-mau" aria-labelledby="sample-title">
    <h2 id="sample-title">Bài luận trông như thế này</h2>
    <p>Một đoạn trong bài “Quản lý tiền” do AI viết cho một lá số giả. Bài đầy đủ có nhiều đoạn như vậy và một lời tóm tắt.</p>
    <div className="home-article">
      <div>
        <h3>Khéo giữ, khó quyết chi</h3>
        <p>Bạn có xu hướng rất dè sẻn và khá khéo giữ tiền của. Mặt khác, bạn có thể thiếu dứt khoát và hay thay đổi ý kiến.</p>
        <p>Khi còn phân vân về một khoản chi, bạn có thể nghiêng về giữ tiền hơn là quyết định ngay. Điều đó giúp tiền chưa vội
          ra khỏi tay, nhưng nếu cứ đổi ý, cả khoản chi cần thiết cũng có thể bị trì hoãn.</p>
        <p><strong>Có thể thử:</strong> Trước khi bỏ qua một khoản chi đã tính, bạn có thể ghi lý do và xem khoản đó còn phục vụ
          đúng nhu cầu ban đầu không.</p>
      </div>
      <div className="home-basis">
        <h4>Căn cứ trong sách</h4>
        <blockquote>“Hà tiện, khéo giữ của.”</blockquote>
        <p>{book}, trang 195</p>
        <blockquote>“Đồng miếu, vượng hay đắc địa là người thông minh, có tính khoan hòa, nhân hậu, từ thiện, nhưng không quả quyết,
          không bền chí, hay thay đổi ý kiến, công việc…”</blockquote>
        <p>{book}, trang 62</p>
      </div>
    </div>
  </section>;
}

export default function Home() {
  return <PublicShell><BirthForm aside={<div className="arch"><Sky /></div>}>
    <Offers/>
    <Sample/>
    <section className="home-part" aria-labelledby="home-tools">
      <h2 id="home-tools">Công cụ miễn phí</h2>
      <ul className="home-tools">{tools.map(([href,name])=><li key={href}><PublicLink href={href}>{name}</PublicLink></li>)}</ul>
    </section>
  </BirthForm></PublicShell>;
}
