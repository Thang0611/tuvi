import { topics, type Topic } from "../lib/content";
import { PriceLink } from "./price-link";
import { Brand } from "./symbols";
import "./public.css";

// The edge forwards HTML navigation without Next's RSC request headers.
type Destination = "/" | "/cong-cu" | "/lich" | "/chon-ngay" | "/bat-tu" | "/gieo-que" | "/que" | `/que/${number}` | "/sao" |
  `/sao/${string}` | "/van-han" | "/kien-thuc" | `/kien-thuc/${string}` | "/mau" | "/ho-so" | "/ho-tro" | `/thong-tin/${Topic}` |
  "/bang-gia" | `/mua${string}` | "/don-hang" | `/don-hang/${string}` | "/vi-xu" | `/gio${string}` | `/ho-so?${string}` | `/bao-cao/${string}`;
export function PublicLink({href, children, ...props}:React.ComponentProps<"a"> & {href:Destination}) {
  return <a href={href} {...props}>{children}</a>;
}

export function PublicShell({children}: {children:React.ReactNode}) {
  return <div className="public">
    <a className="skip" href="#noi-dung">Đến nội dung chính</a>
    <header><div className="public-width">
      <PublicLink href="/" aria-label="Tử Vi AI · Trang chủ"><Brand /></PublicLink>
      <nav aria-label="Điều hướng chính">
        {process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED==="1" && <PublicLink href="/ho-so">Hồ sơ</PublicLink>}
        <PublicLink href="/cong-cu">Công cụ</PublicLink>
        <PublicLink href="/thong-tin/huong-dan">Hướng dẫn</PublicLink>
        <PublicLink href="/ho-tro">Hỗ trợ</PublicLink>
        <PublicLink href="/thong-tin/lien-he">Liên hệ</PublicLink>
      </nav>
    </div></header>
    <main className="public-width" id="noi-dung" tabIndex={-1}>{children}</main>
    <footer className="public-width">
      <nav aria-label="Thông tin và chính sách">
        {Object.entries(topics).map(([slug,title]) => slug !== "huong-dan" && slug !== "lien-he" &&
          (slug === "bang-gia" && process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED === "1" ? <PriceLink key={slug}>{title}</PriceLink> :
            <a key={slug} href={"/thong-tin/"+slug}>{title}</a>))}
      </nav>
    </footer>
  </div>;
}
