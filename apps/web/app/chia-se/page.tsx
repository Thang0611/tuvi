import {notFound} from "next/navigation";
import {PublicShell} from "../public-shell";
import {SharedPage} from "./shared-page";

export const metadata={title:"Lá số được chia sẻ · Tử Vi AI",robots:{index:false,follow:false},referrer:"no-referrer" as const};
export default function Page() {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell><SharedPage/></PublicShell>;
}
