import { topics, type Topic } from "../lib/content";
import { Brand } from "./symbols";
import "./public.css";

// The edge forwards HTML navigation without Next's RSC request headers.
type Destination = "/" | "/mau" | "/ho-so" | "/ho-tro" | `/thong-tin/${Topic}`;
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
        <PublicLink href="/thong-tin/huong-dan">Hướng dẫn</PublicLink>
        <PublicLink href="/ho-tro">Hỗ trợ</PublicLink>
        <PublicLink href="/thong-tin/lien-he">Liên hệ</PublicLink>
      </nav>
    </div></header>
    <main className="public-width" id="noi-dung" tabIndex={-1}>{children}</main>
    <footer className="public-width">
      <nav aria-label="Thông tin và chính sách">
        {Object.entries(topics).map(([slug,title]) => slug !== "huong-dan" && slug !== "lien-he" &&
          <a key={slug} href={"/thong-tin/"+slug}>{title}</a>)}
      </nav>
    </footer>
  </div>;
}
