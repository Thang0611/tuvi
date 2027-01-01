import {notFound} from "next/navigation";
import {hasId} from "../../../lib/accounts";
import {PublicShell} from "../../public-shell";
import {ReportPanel} from "../../report-page";

export const metadata={title:"Báo cáo PDF · Tử Vi AI"};

/** The link of the mail leads here. Without REPORTS_ENABLED the API knows no report, and the page says so. */
export default async function ReportPage({params}:{params:Promise<{id:string}>}) {
  const {id}=await params;
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1" || !hasId(id)) notFound();
  return <PublicShell>
    <div className="shop">
      <h1>Báo cáo PDF</h1>
      <ReportPanel id={id}/>
    </div>
  </PublicShell>;
}
