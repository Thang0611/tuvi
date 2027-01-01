import {notFound} from "next/navigation";
import {PublicShell} from "../public-shell";
import {TemplateLibrary} from "./library";
import "../shop.css";

export const metadata={title:"Mẫu báo cáo · Tử Vi AI"};

/** Where no reports are made the API knows no templates, and the page says so. */
export default function TemplatesPage() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <div className="shop">
      <h1>Mẫu báo cáo</h1>
      <p>So mục lục, số lá số và hệ cần dùng. Bạn chọn mẫu khi làm báo cáo trong hồ sơ, không tính thêm tiền.</p>
      <TemplateLibrary/>
    </div>
  </PublicShell>;
}
