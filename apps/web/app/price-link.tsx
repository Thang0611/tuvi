"use client";

import {useEffect,useRef,useState} from "react";

/** The footer names the published page on prices. Where something is for sale, the shop knows the prices of today. It is
 *  asked only once the footer is in sight, so no page waits for it or carries its code. */
export function PriceLink({children}:{children:React.ReactNode}) {
  const [open,setOpen]=useState(false);
  const link=useRef<HTMLAnchorElement>(null);
  useEffect(()=>{
    const controller=new AbortController();
    const seen=new IntersectionObserver(([entry])=>{
      if (!entry?.isIntersecting) return;
      seen.disconnect();
      void import("../lib/shop").then(async({isTrading,shopApi})=>setOpen(isTrading(await shopApi.products(controller.signal))))
        .catch(()=>{});
    });
    seen.observe(link.current!);
    return ()=>{
      seen.disconnect();
      controller.abort();
    };
  },[]);
  return <a ref={link} href={open?"/bang-gia":"/thong-tin/bang-gia"}>{children}</a>;
}
