import {notFound} from "next/navigation";
import {PublicShell} from "../../public-shell";
import {GoogleReturn} from "./google-return";

export const metadata={title:"Đăng nhập bằng Google · Tử Vi AI",robots:{index:false},referrer:"no-referrer" as const};

export default function GooglePage() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <h1>Đăng nhập bằng Google</h1>
      <GoogleReturn/>
    </section>
  </PublicShell>;
}
