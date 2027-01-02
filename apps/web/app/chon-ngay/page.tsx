import {PublicLink,PublicShell} from "../public-shell";
import "../tools.css";
import "./chon-ngay.css";
import {PageHead} from "../page-head";
import {DayChooser} from "./day-chooser";

export const metadata={title:"Chọn và so sánh ngày · Tử Vi AI",description:"Tìm ngày cho một việc trong tối đa 62 ngày và đặt hai đến ba ngày cạnh nhau."};

export default function Choose() {
  return <PublicShell><article className="tool">
    <PageHead icon="check_day" title="Chọn ngày" gives={["Ngày ít điều kỵ đứng trước","Lý do nên và kỵ của từng ngày","Đặt ba ngày cạnh nhau"]}>Chọn việc và khoảng ngày, tối đa 62 ngày.
      Ngày nào hợp, ngày nào nên tránh, trang nói rõ vì sao. Xem cả tháng ở <PublicLink href="/lich">lịch âm dương</PublicLink>.</PageHead>
    <DayChooser/>
    <p className="tool-note">Đây là lịch dân gian để tham khảo. Các điều nên và kỵ chưa được người am hiểu kiểm lại, và không phải luận cả lá số.</p>
  </article></PublicShell>;
}
