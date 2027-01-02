import { topics, type Topic } from "../lib/content";
import { PriceLink } from "./price-link";
import { SiteNav } from "./site-nav";
import { Brand } from "./symbols";
import "./public.css";

// The edge forwards HTML navigation without Next's RSC request headers.
type Destination = "/" | "/#birth" | `/?cung=${string}#birth` | "/#bai-mau" | "/huong-dan" | "/mau-bao-cao" | "/cong-cu" | "/lich" | "/chon-ngay" | "/bat-tu" | "/gieo-que" | "/que" | `/que/${number}` | "/sao" |
  `/sao/${string}` | "/van-han" | "/kien-thuc" | `/kien-thuc/${string}` | "/mau" | "/ho-so" | "/ho-tro" | `/thong-tin/${Topic}` |
  "/bang-gia" | `/mua${string}` | "/don-hang" | `/don-hang/${string}` | "/vi-xu" | `/gio${string}` | `/ho-so?${string}` | `/bao-cao/${string}`;
export function PublicLink({href, children, ...props}:React.ComponentProps<"a"> & {href:Destination}) {
  return <a href={href} {...props}>{children}</a>;
}

const accounts = process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED === "1";

// Every page is one click away from here. Each link stands in one place only, so the topics are not repeated above.
const tools:[string,string][] = [["/van-han","Năm xem và vận hạn"],["/bat-tu","Bát Tự"],["/lich","Lịch âm dương"],["/chon-ngay","Chọn ngày"],
  ["/gieo-que","Gieo quẻ"]];
const reads:[string,string][] = [["/que","64 quẻ"],["/sao","Các sao"],["/kien-thuc","Bài đọc ngắn"],["/huong-dan","Cách dùng từng bước"]];
const help:Topic[] = ["huong-dan","cau-hoi","lien-he"];
const about:Topic[] = ["gioi-thieu","don-vi","bang-gia"];
const rules:Topic[] = ["dieu-khoan","rieng-tu","giao-nhan","hoan-tien"];

function Group({id,title,children}:{id:string;title:string;children:React.ReactNode}) {
  return <div><p id={"foot-"+id}>{title}</p><ul aria-labelledby={"foot-"+id}>{children}</ul></div>;
}
function TopicLink({slug}:{slug:Topic}) {
  return <li>{slug==="bang-gia" && accounts?<PriceLink>{topics[slug]}</PriceLink>:<a href={"/thong-tin/"+slug}>{topics[slug]}</a>}</li>;
}
const plain=([href,name]:[string,string])=><li key={href}><a href={href}>{name}</a></li>;

export function PublicShell({children}: {children:React.ReactNode}) {
  return <div className="public">
    <a className="skip" href="#noi-dung">Đến nội dung chính</a>
    <header><div className="public-width">
      <PublicLink href="/" aria-label="Tử Vi AI · Trang chủ"><Brand /></PublicLink>
      <SiteNav accounts={accounts}/>
    </div></header>
    <main className="public-width" id="noi-dung" tabIndex={-1}>{children}</main>
    <footer>
      <nav className="public-width" aria-label="Chân trang">
        <Group id="tools" title="Công cụ miễn phí">{tools.map(plain)}</Group>
        <Group id="reads" title="Tra cứu">{reads.map(plain)}</Group>
        <Group id="help" title="Trợ giúp">
          {help.map(slug=><TopicLink key={slug} slug={slug}/>)}
          <li><PublicLink href="/ho-tro">Hỗ trợ</PublicLink></li>
        </Group>
        <Group id="about" title="Về Tử Vi AI">{about.map(slug=><TopicLink key={slug} slug={slug}/>)}</Group>
        <Group id="rules" title="Chính sách">{rules.map(slug=><TopicLink key={slug} slug={slug}/>)}</Group>
      </nav>
      <p className="public-width">Tử Vi là một cách nhìn lại mình, để tham khảo. Trang không thay lời khuyên y tế, pháp lý hay tài chính.</p>
    </footer>
  </div>;
}
