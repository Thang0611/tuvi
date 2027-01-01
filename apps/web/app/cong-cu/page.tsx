import {PublicLink,PublicShell} from "../public-shell";
import "../tools.css";

export const metadata={title:"Công cụ · Tử Vi AI",description:"Lịch âm dương, chọn ngày, Bát Tự, gieo quẻ và tra sao. Miễn phí, không cần tài khoản."};

const tools=[
  ["/","Lập lá số Tử Vi","An sao đủ 12 cung từ ngày giờ sinh, xem đại vận, tiểu hạn và lưu tinh."],
  ["/van-han","Vận hạn theo năm và tháng","Mười năm đại vận, từng năm và từng tháng âm của một lá số."],
  ["/bat-tu","Bát Tự (Tứ Trụ)","Bốn trụ theo tiết khí, ngũ hành, Thập Thần, Tàng Can và đại vận."],
  ["/lich","Lịch tháng","Ngày âm dương, Can Chi, tiết khí, giờ và ngày hoàng đạo."],
  ["/chon-ngay","Chọn và so sánh ngày","Lọc ngày cho một việc, đặt hai đến ba ngày cạnh nhau."],
  ["/gieo-que","Gieo quẻ","Ba đồng xu, sáu lần gieo, quẻ chủ và quẻ biến."],
  ["/que","Tra 64 quẻ","Tìm theo tên, số hoặc hình quẻ."],
  ["/sao","Tra các sao","Nhóm, cách an và độ sáng của từng sao trong Tử Vi."],
  ["/kien-thuc","Thư viện kiến thức","Bài đọc ngắn về cung, sao, hạn và lịch."],
] as const;

export default function Tools() {
  return <PublicShell><article className="tool">
    <h1>Công cụ</h1>
    <p>Miễn phí và không cần tài khoản. Trang không lưu những gì bạn nhập ở đây.</p>
    <ul className="tool-cards">{tools.map(([href,name,about])=><li key={href}>
      <PublicLink href={href}>{name}</PublicLink><p>{about}</p></li>)}</ul>
  </article></PublicShell>;
}
