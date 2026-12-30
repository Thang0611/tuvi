import {notFound} from "next/navigation";
import {AdminPanel} from "../admin-panel";
import {PublicShell} from "../public-shell";

export const metadata={title:"Quản trị · Tử Vi AI"};

export default function AdminPage() {
  if (process.env.NEXT_PUBLIC_ADMIN_ENABLED!=="1") notFound();
  return <PublicShell>
    <section className="account-page">
      <h1>Quản trị</h1>
      <AdminPanel/>
    </section>
  </PublicShell>;
}
