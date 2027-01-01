import {notFound} from "next/navigation";
import {PublicShell} from "../public-shell";
import {InvitePage} from "./invite-page";

export const metadata={title:"Lời mời so sánh lá số · Tử Vi AI",robots:{index:false,follow:false},referrer:"no-referrer" as const};
export default function Page() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <h1>Lời mời so sánh lá số</h1>
      <InvitePage/>
    </section>
  </PublicShell>;
}
