import {notFound} from "next/navigation";
import {PageHead} from "../page-head";
import {PublicShell} from "../public-shell";
import {TemplateLibrary} from "./library";
import "../shop.css";

export const metadata={title:"Mẫu báo cáo · Tử Vi AI"};

/** Where no reports are made the API knows no templates, and the page says so. */
export default function TemplatesPage() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <div className="shop">
      <PageHead icon="page" title="Mẫu báo cáo">Báo cáo PDF gom lá số và các bài đã mở vào một tệp để giữ hoặc in. So mục lục rồi chọn mẫu khi làm
        báo cáo trong hồ sơ, không tính thêm tiền.</PageHead>
      <TemplateLibrary/>
    </div>
  </PublicShell>;
}
