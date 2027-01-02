import {notFound} from "next/navigation";
import {AccountPanel} from "../account-panel";
import {PageHead} from "../page-head";
import {PublicShell} from "../public-shell";

export const metadata={title:"Lá số của tôi · Tử Vi AI"};

export default function AccountPage() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <PageHead icon="user" title="Lá số của tôi">Mọi lá số bạn đã lưu, kèm bài luận, hỏi đáp và báo cáo. Chỉ bạn xem được.</PageHead>
      <AccountPanel/>
    </section>
  </PublicShell>;
}
