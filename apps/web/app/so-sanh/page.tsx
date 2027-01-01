import {notFound} from "next/navigation";
import {PublicShell} from "../public-shell";
import {ComparePage} from "./compare-page";

export const metadata={title:"So sánh hai người hoặc nhóm · Tử Vi AI",robots:{index:false,follow:false}};
export default function Page() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <h1>So sánh hai người hoặc nhóm</h1>
      <ComparePage/>
    </section>
  </PublicShell>;
}
