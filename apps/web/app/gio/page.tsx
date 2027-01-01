import {BasketPanel} from "../shop-basket";
import {ShopShell} from "../shop-shell";

export const metadata={title:"Mua nhiều phần · Tử Vi AI"};

export default function BasketPage() {
  return <ShopShell title="Mua nhiều phần" here="/gio"><BasketPanel/></ShopShell>;
}
