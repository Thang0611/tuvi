import {notFound} from "next/navigation";
import {hasId} from "../../../lib/accounts";
import {OrderPanel} from "../../shop-orders";
import {ShopShell} from "../../shop-shell";

export const metadata={title:"Chi tiết đơn hàng · Tử Vi AI"};

export default async function OrderPage({params}:{params:Promise<{id:string}>}) {
  const {id}=await params;
  if (!hasId(id)) notFound();
  return <ShopShell title="Chi tiết đơn hàng" here="/don-hang"><OrderPanel id={id}/></ShopShell>;
}
