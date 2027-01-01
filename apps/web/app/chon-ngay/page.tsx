import {PublicLink,PublicShell} from "../public-shell";
import "../tools.css";
import "./chon-ngay.css";
import {DayChooser} from "./day-chooser";

export const metadata={title:"Chọn và so sánh ngày · Tử Vi AI",description:"Tìm ngày cho một việc trong tối đa 62 ngày và đặt hai đến ba ngày cạnh nhau."};

export default function Choose() {
  return <PublicShell><article className="tool">
    <h1>Chọn và so sánh ngày</h1>
    <p>Chọn việc và khoảng ngày, tối đa 62 ngày. Mỗi ngày kèm lý do ủng hộ và cản trở. Xem cả tháng ở <PublicLink href="/lich">lịch tháng</PublicLink>.</p>
    <p className="tool-note">Đây là lịch dân gian để tham khảo. Điểm chỉ là tổng các mục nêu kèm, chưa được người am hiểu kiểm lại, và không phải luận cả lá số.</p>
    <DayChooser/>
  </article></PublicShell>;
}
