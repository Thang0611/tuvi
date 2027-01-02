import {notFound} from "next/navigation";
import {PageHead} from "./page-head";
import {PublicShell} from "./public-shell";
import {ShopLinks,TestNote,type ShopPlace} from "./shop-parts";

/** The frame of the pages that belong to an account. */
export function ShopShell({title,here,children}:{title:string;here:ShopPlace;children:React.ReactNode}) {
  if (process.env.NEXT_PUBLIC_ACCOUNTS_ENABLED!=="1") notFound();
  return <PublicShell>
    <div className="shop">
      <PageHead icon="coin" title={title}/>
      <ShopLinks here={here}/>
      <TestNote/>
      {children}
    </div>
  </PublicShell>;
}
