import {PublicLink,PublicShell} from "../public-shell";
import "../tools.css";
import "./lich.css";
import {MonthCalendar} from "./month-calendar";

export const metadata={title:"Lịch tháng · Tử Vi AI",description:"Lịch âm dương theo tháng: Can Chi, tiết khí, ngày và giờ hoàng đạo."};

export default function Calendar() {
  return <PublicShell><article className="tool">
    <h1>Lịch tháng</h1>
    <p className="tool-note">Đây là lịch dân gian để tham khảo. Các cách tính ngày tốt xấu chưa được người am hiểu kiểm lại.</p>
    <MonthCalendar/>
    <p>Cần chọn ngày cho một việc? <PublicLink href="/chon-ngay">Tìm và so sánh ngày</PublicLink>.</p>
  </article></PublicShell>;
}
