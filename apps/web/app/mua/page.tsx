import {BuyPanel} from "../shop-buy";
import {ShopShell} from "../shop-shell";

export const metadata={title:"Đặt mua · Tử Vi AI"};

export default function BuyPage() {
  return <ShopShell title="Đặt mua" here="/mua"><BuyPanel/></ShopShell>;
}
