import {PageHead} from "../page-head";
import {PublicLink,PublicShell} from "../public-shell";
import {Icon,type IconName} from "../symbols";
import "../tools.css";

export const metadata={title:"Công cụ · Tử Vi AI",description:"Lá số, năm xem, Bát Tự, lịch âm dương, chọn ngày, gieo quẻ và tra sao. Miễn phí, không cần tài khoản."};

type Way=React.ComponentProps<typeof PublicLink>["href"];
const groups:[string,[Way,IconName,string,string][]][]=[
  ["Về chính bạn",[
    ["/#birth","board","Lá số Tử Vi","Đủ 12 cung từ ngày giờ sinh, mỗi cung một câu trả lời bằng lời thường."],
    ["/van-han","sun","Năm xem","Chuyện chính của một năm, cung nào mở, cung nào cần canh, từng tháng và từng ngày."],
    ["/bat-tu","pillars","Bát Tự (Tứ Trụ)","Tám chữ, năm hành thừa thiếu, chặng mười năm."],
  ]],
  ["Dùng hằng ngày",[
    ["/lich","calendar","Lịch âm dương","Ngày âm, Can Chi, tiết khí, giờ hoàng đạo của từng ngày."],
    ["/chon-ngay","check_day","Chọn ngày","Chọn việc và khoảng ngày, xem điều nên và điều kỵ, đặt ba ngày cạnh nhau."],
    ["/gieo-que","coin","Gieo quẻ","Ba đồng xu, sáu lần gieo, quẻ chủ và quẻ biến."],
  ]],
  ["Tra cứu và học",[
    ["/que","hexagram","64 quẻ","Tìm theo tên, số hoặc hình quẻ."],
    ["/sao","star","Các sao","Mỗi sao nói gì ở từng cung, đứng đâu thì sáng."],
    ["/kien-thuc","book","Bài đọc ngắn","Cung, sao, hạn và lịch cho người mới."],
  ]],
];

export default function Tools() {
  return <PublicShell><article className="tool">
    <PageHead icon="search" title="Công cụ">Miễn phí và không cần tài khoản. Trang không lưu những gì bạn nhập ở đây.</PageHead>
    {groups.map(([name,tools])=><section key={name} aria-label={name}>
      <h2>{name}</h2>
      <ul className="tool-doors">{tools.map(([href,icon,title,about])=><li key={href}><PublicLink href={href}>
        <Icon name={icon}/><span><b>{title}</b><small>{about}</small></span></PublicLink></li>)}</ul>
    </section>)}
  </article></PublicShell>;
}
