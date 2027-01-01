import {OrdersPanel} from "../shop-orders";
import {ShopShell} from "../shop-shell";

export const metadata={title:"Đơn hàng · Tử Vi AI"};

export default function OrdersPage() {
  return <ShopShell title="Đơn hàng" here="/don-hang"><OrdersPanel/></ShopShell>;
}
