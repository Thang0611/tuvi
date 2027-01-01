import {PublicShell} from "../public-shell";
import {BatTuTool} from "./bat-tu-tool";
import "../tools.css";
import "./bat-tu.css";

export const metadata={title:"Bát Tự (Tứ Trụ) · Tử Vi AI",
  description:"Lập bốn trụ theo tiết khí, xem ngũ hành, Thập Thần, Tàng Can và đại vận."};

export default function BatTuPage() {
  return <PublicShell><article className="tool bat-tu">
    <h1>Bát Tự (Tứ Trụ)</h1>
    <p>Bát Tự là tám chữ lấy từ năm, tháng, ngày và giờ sinh. Mỗi mốc là một trụ, gồm một chữ trời (Thiên can)
      và một chữ đất (Địa chi).</p>
    <p>Khác với Tử Vi: Tử Vi dùng lịch âm để an các sao vào 12 cung. Bát Tự dùng tiết khí (vị trí mặt trời)
      và xét ngũ hành của tám chữ. Hai cách xem độc lập, trang này không trộn kết quả của nhau.</p>
    <p className="tool-note">Để tham khảo. Quy tắc chưa được chuyên gia đối chứng.</p>
    <BatTuTool/>
  </article></PublicShell>;
}
