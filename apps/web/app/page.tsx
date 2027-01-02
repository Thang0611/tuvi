import { PublicLink, PublicShell } from "./public-shell";
import { BirthForm } from "./birth-form";
import { Art, type Drawing } from "./home-art";
import { Offers } from "./home-parts";
import { Sample } from "./home-sample";
import { Icon, type IconName } from "./symbols";
import "./home.css";

export const metadata = {title:"Tử Vi AI · Lá số của bạn, kể bằng lời thường",
  description:"Lập lá số Tử Vi miễn phí và đọc bản đồ 12 cung, năm xem, Bát Tự bằng lời thường: bạn mạnh ở đâu, hay vướng ở đâu, nên làm gì."};

const accounts = process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED === "1";
type Way = React.ComponentProps<typeof PublicLink>["href"] | "#birth";
const gains:{art:Drawing;name:string;free:boolean;about:string;href:Way;go:string}[] = [
  {art:"map",name:"Bản đồ 12 cung",free:true,about:"Con người, công việc, tiền, tình cảm, nhà cửa… mỗi cung một câu trả lời, kèm ví dụ và việc nên làm.",href:"#birth",go:"Lập lá số"},
  {art:"year",name:"Năm xem",free:true,about:"Chuyện chính của năm, cung nào mở, cung nào cần canh, và mười hai tháng âm.",href:"/van-han",go:"Xem năm của bạn"},
  {art:"pillars",name:"Bát Tự",free:true,about:"Tám chữ từ cùng ngày giờ sinh: bạn thuộc hành gì, thừa gì, thiếu gì.",href:"/bat-tu",go:"Xem Bát Tự"},
  {art:"essay",name:"Bài luận riêng",free:false,about:"AI nối các ý của một cung thành bài liền mạch: trọng tâm, lý do, khi nào khác đi, nên làm gì.",href:"#birth",go:"Bắt đầu từ lá số"},
  {art:"chat",name:"Hỏi đáp",free:false,about:"Hỏi điều bạn đang phân vân. Câu trả lời dựa trên chính lá số của bạn.",href:"#birth",go:"Bắt đầu từ lá số"},
  {art:"report",name:"Báo cáo PDF",free:false,about:"Gom lá số và các bài đã mở vào một tệp để giữ hoặc in.",href:"/mau-bao-cao",go:"Xem báo cáo mẫu"},
];
const tools:{href:Way;icon:IconName;name:string;about:string}[] = [
  {href:"/lich",icon:"calendar",name:"Lịch âm dương",about:"Can Chi, tiết khí, giờ tốt từng ngày"},
  {href:"/chon-ngay",icon:"check_day",name:"Chọn ngày",about:"Lọc ngày cho một việc rồi so nhau"},
  {href:"/gieo-que",icon:"coin",name:"Gieo quẻ",about:"Ba đồng xu, sáu lần gieo"},
  {href:"/que",icon:"hexagram",name:"64 quẻ",about:"Tra theo tên, số hoặc hình"},
  {href:"/sao",icon:"star",name:"Các sao",about:"Mỗi sao nói gì, đứng đâu thì sáng"},
  {href:"/kien-thuc",icon:"book",name:"Bài đọc ngắn",about:"Cung, hạn và lịch cho người mới"},
];

function Gains() {
  return <section className="home-part" aria-labelledby="gains-title">
    <h2 id="gains-title">Nhập ngày sinh một lần, đọc được sáu phần</h2>
    <ul className="home-gains">{gains.map(({art,name,free,about,href,go})=><li key={name}>
      <Art name={art}/>
      <div><h3>{name} <span data-free={free}>{free?"Miễn phí":"Mở thêm"}</span></h3><p>{about}</p>
        {href==="#birth"?<a href={href}>{go}</a>:<PublicLink href={href}>{go}</PublicLink>}</div>
    </li>)}</ul>
  </section>;
}

function Answers() {
  return <section className="home-part home-answers" aria-labelledby="answers-title">
    <h2 id="answers-title">Trước khi bạn bắt đầu</h2>
    <div>
      <details><summary>Không nhớ rõ giờ sinh thì sao?</summary><p>Chọn “Khung giờ” và bấm khoảng hai tiếng mà người nhà còn nhớ. Lá số
        cần giờ để biết cung Mệnh ở đâu, nên nếu chưa biết chút nào thì trang chỉ đổi được ngày âm dương.</p></details>
      <details><summary>Ai viết những lời này?</summary><p>Bản đồ, năm xem và Bát Tự do máy ghép từ các luận điểm của Tử Vi AI, theo đúng
        vị trí sao của bạn. Bài luận và câu trả lời do AI viết. Chưa có chuyên gia Tử Vi nào duyệt từng bài, nên hãy đọc để tham khảo.</p></details>
      <details><summary>Ngày sinh của tôi được giữ ở đâu?</summary><p>Khi chưa có tài khoản, máy chủ giữ bản nháp đã mã hóa tối đa 24 giờ và
        bạn xóa được ngay. {accounts && "Muốn giữ lâu hơn, bạn tự bấm lưu vào tài khoản."}</p></details>
      <details><summary>Lá số có nói trước được chuyện sẽ xảy ra không?</summary><p>Không. Lá số giúp bạn gọi tên nét mạnh, chỗ hay vướng và lúc
        nên cẩn thận. Quyết định vẫn là của bạn.</p></details>
    </div>
  </section>;
}

export default function Home() {
  return <PublicShell><BirthForm>
    <Sample/>
    <Gains/>
    <Offers/>
    <section className="home-part" aria-labelledby="home-tools">
      <h2 id="home-tools">Công cụ dùng hằng ngày</h2>
      <ul className="home-tools">{tools.map(({href,icon,name,about})=><li key={href}><PublicLink href={href as never}>
        <Icon name={icon}/><span><b>{name}</b><small>{about}</small></span></PublicLink></li>)}</ul>
    </section>
    <Answers/>
  </BirthForm></PublicShell>;
}
