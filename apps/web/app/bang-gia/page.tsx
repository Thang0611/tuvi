import {PublicShell} from "../public-shell";
import {Prices} from "../shop-prices";

export const metadata={title:"Bảng giá · Tử Vi AI"};

export default function PricesPage() {
  return <PublicShell>
    <div className="shop">
      <h1>Bảng giá</h1>
      <Prices/>
    </div>
  </PublicShell>;
}
