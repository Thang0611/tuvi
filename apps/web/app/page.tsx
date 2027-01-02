import { PublicLink, PublicShell } from "./public-shell";
import { BirthForm } from "./birth-form";
import { Offers } from "./home-parts";
import { Sample } from "./home-sample";
import { Sky } from "./symbols";
import "./home.css";

export const metadata = {title:"Tử Vi AI · Lá số của bạn kể gì về công việc, tình cảm và áp lực",
  description:"Lập lá số Tử Vi miễn phí và đọc bản đồ 12 cung bằng lời thường: bạn mạnh ở đâu, hay vướng ở đâu, nên làm gì."};

const tools = [
  ["/van-han","Vận hạn"],["/bat-tu","Bát Tự"],["/lich","Lịch tháng"],["/chon-ngay","Chọn ngày"],
  ["/gieo-que","Gieo quẻ"],["/que","64 quẻ"],["/sao","Các sao"],["/kien-thuc","Kiến thức"],
] as const;

// What people ask, next to the palace that answers.
const questions=[
  ["Việc gì làm tôi lên tay, việc gì làm tôi cùn đi?","Quan Lộc"],
  ["Tôi hợp kiểu người nào, và hai người hay vướng nhau ở đâu?","Phu Thê"],
  ["Tiền đến với tôi bằng lối nào, và thường rơi ở chỗ nào?","Tài Bạch"],
  ["Khi bị dồn, tôi căng ở đâu trước và lấy lại sức bằng cách gì?","Tật Ách"],
  ["Ai đang thật sự đứng về phía tôi?","Nô Bộc"],
] as const;

function Questions() {
  return <section className="home-part" aria-labelledby="questions-title">
    <h2 id="questions-title">Năm câu lá số trả lời được ngay</h2>
    <ul className="home-questions">{questions.map(([question,palace])=><li key={palace}>
      <span>{question}</span><small>Cung {palace}</small>
    </li>)}</ul>
    <p><a href="#calendar">Lập lá số để xem câu trả lời của bạn</a></p>
  </section>;
}

export default function Home() {
  return <PublicShell><BirthForm aside={<div className="arch"><Sky /></div>}>
    <Questions/>
    <Sample/>
    <Offers/>
    <section className="home-part" aria-labelledby="home-tools">
      <h2 id="home-tools">Công cụ miễn phí</h2>
      <ul className="home-tools">{tools.map(([href,name])=><li key={href}><PublicLink href={href}>{name}</PublicLink></li>)}</ul>
    </section>
  </BirthForm></PublicShell>;
}
