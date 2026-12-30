import {notFound} from "next/navigation";
import {AccountPanel} from "../account-panel";
import {PublicShell} from "../public-shell";

export const metadata={title:"Hồ sơ của bạn · Tử Vi AI"};

export default function AccountPage() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <h1>Hồ sơ của bạn</h1>
      <AccountPanel/>
    </section>
  </PublicShell>;
}
