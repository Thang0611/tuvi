import {PublicShell} from "../public-shell";
import {PageHead} from "../page-head";
import {BatTuTool} from "./bat-tu-tool";
import {EightSigns} from "./bat-tu-result";
import sample from "../../lib/samples/pillars.json";
import "../tools.css";
import "../year.css";
import "./bat-tu.css";

export const metadata={title:"Bát Tự (Tứ Trụ) · Tử Vi AI",
  description:"Lập bốn trụ theo tiết khí, xem ngũ hành, Thập Thần, Tàng Can và đại vận."};

function Sample() {
  return <section aria-labelledby="bat-tu-sample">
    <h2 id="bat-tu-sample">Ví dụ từ một ngày sinh không có thật</h2>
    <div className="bat-tu-sample">
      <EightSigns pillars={sample.pillars as never} elements={sample.elements as never}/>
      <div className="year">
        <div className="year-lead"><h3>{sample.told.title}</h3><p>{sample.told.text}</p><p className="year-lead-example">{sample.told.example}</p></div>
        <div className="year-natal"><p><strong>Năm nay: {sample.now.title}.</strong> {sample.now.text} {sample.now.tip}</p></div>
      </div>
    </div>
    <h2>Bát Tự khác Tử Vi ở đâu?</h2>
    <p>Tử Vi dùng lịch âm để xếp các sao vào 12 cung, mỗi cung một mặt của đời sống. Bát Tự dùng tiết khí, tức vị trí mặt trời, và xét năm hành
      của tám chữ. Hai cách xem độc lập, trang không trộn kết quả của nhau.</p>
    <p className="tool-note">Để tham khảo. Quy tắc chưa được chuyên gia đối chứng.</p>
  </section>;
}

export default function BatTuPage() {
  return <PublicShell><article className="tool bat-tu">
    <PageHead icon="pillars" title="Bát Tự (Tứ Trụ)" gives={["Bạn thuộc hành nào, tính nết ra sao","Năm hành thừa gì, thiếu gì","Năm xem và chặng mười năm"]}>
      Năm, tháng, ngày, giờ sinh cho bạn tám chữ. Tám chữ ấy nói bạn là lửa hay nước, đang dư gì và nên bù gì.</PageHead>
    <BatTuTool sample={<Sample/>}/>
  </article></PublicShell>;
}
