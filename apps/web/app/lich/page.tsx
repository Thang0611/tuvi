import {PublicLink,PublicShell} from "../public-shell";
import "../tools.css";
import "./lich.css";
import {PageHead} from "../page-head";
import {MonthCalendar} from "./month-calendar";

export const metadata={title:"Lịch tháng · Tử Vi AI",description:"Lịch âm dương theo tháng: Can Chi, tiết khí, ngày và giờ hoàng đạo."};

export default function Calendar() {
  return <PublicShell><article className="tool">
    <PageHead icon="calendar" title="Lịch âm dương">Bấm một ngày để xem ngày âm, Can Chi, giờ hoàng đạo và điều kiêng. Cần ngày cho một việc cụ thể
      thì sang <PublicLink href="/chon-ngay">Chọn ngày</PublicLink>.</PageHead>
    <MonthCalendar/>
    <p className="tool-note">Đây là lịch dân gian để tham khảo. Các cách tính ngày tốt xấu chưa được người am hiểu kiểm lại.</p>
  </article></PublicShell>;
}
