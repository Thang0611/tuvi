import {notFound} from "next/navigation";
import {PageHead} from "../page-head";
import {PublicShell} from "../public-shell";
import {ComparePage} from "./compare-page";

export const metadata={title:"So sánh hai người hoặc nhóm · Tử Vi AI",robots:{index:false,follow:false}};
export default function Page() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <PageHead icon="user" title="So sánh hai người hoặc nhóm">Đặt lá số của hai người cạnh nhau khi cả hai cùng đồng ý.</PageHead>
      <ComparePage/>
    </section>
  </PublicShell>;
}
