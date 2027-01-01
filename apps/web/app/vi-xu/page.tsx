import {ShopShell} from "../shop-shell";
import {WalletPanel} from "../shop-wallet";

export const metadata={title:"Ví xu · Tử Vi AI"};

export default function WalletPage() {
  return <ShopShell title="Ví xu" here="/vi-xu"><WalletPanel/></ShopShell>;
}
