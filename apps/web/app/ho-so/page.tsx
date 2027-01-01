import {notFound} from "next/navigation";
import {AccountPanel} from "../account-panel";
import {PublicShell} from "../public-shell";

export const metadata={title:"Lá số của tôi · Tử Vi AI"};

export default function AccountPage() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <h1>Lá số của tôi</h1>
      <AccountPanel/>
    </section>
  </PublicShell>;
}
