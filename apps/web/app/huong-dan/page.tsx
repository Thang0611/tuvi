import {palaceIds,palaceWords} from "../../lib/chart-map";
import {Art,type Drawing} from "../home-art";
import {PageHead} from "../page-head";
import {PublicLink,PublicShell} from "../public-shell";
import "../tools.css";
import "../home.css";
import "./huong-dan.css";

export const metadata={title:"Cách dùng · Tử Vi AI",description:"Từng bước: nhập ngày giờ sinh, đọc bản đồ 12 cung, xem năm, Bát Tự, bài luận và hỏi đáp."};

const accounts=process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED==="1";
const steps:{art:Drawing;tab:string;title:string;does:string;tip:string}[]=[
  {art:"map",tab:"Bản đồ",title:"Bấm một cung, đọc một câu trả lời",does:"Trang mở phần này trước. Mỗi cung là một mặt của đời sống. Bấm vào thì có lời đọc, một cảnh đời thường và việc bạn làm được.",
    tip:"Bấm “Vì sao luận như vậy?” để thấy câu ấy dựa vào sao nào."},
  {art:"year",tab:"Năm xem",title:"Màu xanh là mở, màu cam là cần canh",does:"Bảng mười hai cung của một năm. Cung viền vàng là chuyện chính. Dưới bảng có mười hai tháng âm và nền mười năm.",
    tip:"Bấm mũi tên cạnh số năm để sang năm trước hoặc năm sau."},
  {art:"pillars",tab:"Bát Tự",title:"Tám chữ và năm hành",does:"Một cách xem khác từ cùng ngày giờ sinh. Chữ viền vàng là bạn. Thanh màu cho biết hành nào nhiều, hành nào ít.",
    tip:"Hai cách xem độc lập. Khác nhau không có nghĩa là một bên sai."},
  {art:"essay",tab:"Bài luận",title:"Một cung thành một bài đầy đủ",does:"Sau khi lưu lá số, bạn xin bài cho từng cung hoặc chuyên đề. AI viết từ dữ kiện của chính lá số đó.",
    tip:"Cuối bài có câu hỏi gợi ý để bạn nghĩ tiếp."},
  {art:"chat",tab:"Hỏi đáp",title:"Hỏi bằng lời của bạn",does:"Viết điều đang phân vân, như nói với một người quen. Câu trả lời bám vào lá số đang mở.",
    tip:"Hỏi một việc cụ thể thì câu trả lời rõ hơn hỏi chung chung."},
  {art:"report",tab:"Thêm",title:"Giữ lại và chia sẻ",does:"Lưu lá số thành ảnh, làm báo cáo PDF, hoặc gửi cho người thân một liên kết chỉ có phần bạn chọn.",
    tip:"Liên kết chia sẻ có hạn, và bạn thu lại được bất cứ lúc nào."},
];
const shown=accounts?steps:steps.filter(({art})=>!["essay","chat","report"].includes(art));
const words:[string,string][]=[
  ["Cung","Một trong mười hai ô của lá số, mỗi ô một mặt của đời sống."],
  ["Chính tinh","Mười bốn sao chính. Sao đóng ở cung nào thì cho nét chính của cung ấy."],
  ["Phụ tinh","Các sao còn lại, thêm vào hoặc bớt đi nét của chính tinh."],
  ["Miếu, Vượng, Đắc, Bình, Hãm","Độ sáng của sao, từ sáng nhất đến kém nhất. Cùng một sao, sáng và kém thì lời khác nhau."],
  ["Lộc, Quyền, Khoa, Kỵ","Bốn dấu gắn vào sao theo năm sinh: nguồn lợi, sức nắm việc, tiếng tốt và chỗ vướng."],
  ["Vô chính diệu","Cung không có chính tinh. Khi đó đọc theo sao ở cung đối diện."],
  ["Đại vận","Chặng mười năm. Mỗi chặng đứng ở một cung, làm nền cho các năm trong đó."],
  ["Nhật Chủ","Trong Bát Tự, chữ đại diện cho chính bạn."],
];

export default function Guide() {
  return <PublicShell><article className="tool">
    <PageHead icon="book" title="Cách dùng" gives={["Nhập ngày giờ sinh một lần","Đọc ngay, không cần tài khoản","Đi sâu khi bạn muốn"]}>
      Ba phút là đủ để biết bấm vào đâu và đọc ra sao. Chưa có lá số thì <PublicLink href="/#birth">lập một lá số</PublicLink> rồi mở trang này bên cạnh.</PageHead>

    <section aria-labelledby="guide-start">
      <h2 id="guide-start">1. Nhập ngày giờ sinh</h2>
      <ul className="guide-facts">
        <li><b>Ngày</b>Dương lịch hay âm lịch đều được. Trang hiện lại cả hai để bạn đối chiếu trước khi lập.</li>
        <li><b>Giờ</b>Nhớ đúng thì nhập giờ phút. Nhớ khoảng thì chọn “Khung giờ”. Không biết giờ thì chưa lập được lá số.</li>
        <li><b>Sinh lúc nửa đêm</b>Từ 23 giờ được tính sang ngày âm hôm sau, trang tự làm việc này.</li>
      </ul>
    </section>

    <section aria-labelledby="guide-read">
      <h2 id="guide-read">2. Đọc từng phần của lá số</h2>
      <p>Trên đầu lá số có một hàng nút. Mỗi nút là một phần dưới đây.</p>
      <ol className="guide-steps">{shown.map(({art,tab,title,does,tip})=><li key={tab}>
        <Art name={art}/>
        <div><span>{tab}</span><h3>{title}</h3><p>{does}</p><p className="guide-tip">{tip}</p></div>
      </li>)}</ol>
    </section>

    <section aria-labelledby="guide-ask">
      <h2 id="guide-ask">3. Bắt đầu từ câu bạn muốn hỏi</h2>
      <p>Chọn một câu. Lập lá số xong, trang mở ngay cung trả lời câu đó.</p>
      <ul className="guide-asks">{palaceIds.map(id=><li key={id}><PublicLink href={`/?cung=${id}#birth`}>
        <b>{palaceWords[id].ask}</b><small>Cung {palaceWords[id].name}, {palaceWords[id].about}</small></PublicLink></li>)}</ul>
    </section>

    <section aria-labelledby="guide-words">
      <h2 id="guide-words">Vài từ hay gặp</h2>
      <dl className="guide-words">{words.map(([name,means])=><div key={name}><dt>{name}</dt><dd>{means}</dd></div>)}</dl>
      <p>Muốn hiểu kỹ hơn thì đọc các <PublicLink className="guide-in" href="/kien-thuc">bài đọc ngắn</PublicLink> hoặc tra <PublicLink className="guide-in" href="/sao">từng sao</PublicLink>.</p>
    </section>

    <p className="tool-note">Lá số giúp bạn nhìn lại mình, không nói trước chuyện sẽ xảy ra và không thay lời khuyên y tế, pháp lý hay tài chính. Cách an sao và
      lời đọc chưa được chuyên gia đối chứng.</p>
  </article></PublicShell>;
}
