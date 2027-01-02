"use client";

import {usePathname} from "next/navigation";
import {useEffect,useRef,useState} from "react";
import {birthForm} from "../lib/places";
import {Icon} from "./symbols";

const tools=["/cong-cu","/lich","/chon-ngay","/gieo-que","/que","/sao","/kien-thuc"];
const under=(path:string,home:string)=>path===home || path.startsWith(home+"/");

/** One list of links. On a wide screen it is the row beside the name, on a small one it opens under the button. */
export function SiteNav({accounts}:{accounts:boolean}) {
  const path=usePathname();
  const [open,setOpen]=useState(false);
  const button=useRef<HTMLButtonElement>(null);
  const bar=useRef<HTMLDivElement>(null);
  useEffect(()=>{
    if (!open) return;
    const leave=(event:PointerEvent)=>{
      if (!bar.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown",leave);
    return ()=>document.removeEventListener("pointerdown",leave);
  },[open]);

  const items:[string,string,boolean][]=[
    ["/van-han","Năm xem",under(path,"/van-han")],
    ["/bat-tu","Bát Tự",under(path,"/bat-tu")],
    ["/cong-cu","Công cụ",tools.some(tool=>under(path,tool))],
    ...accounts?[["/bang-gia","Bảng giá",under(path,"/bang-gia")] as [string,string,boolean]]:[],
    ["/huong-dan","Cách dùng",under(path,"/huong-dan")],
  ];
  return <div className="site-bar" ref={bar} onKeyDown={event=>{
    if (event.key!=="Escape" || !open) return;
    setOpen(false);
    button.current?.focus();
  }}>
    <button type="button" className="site-menu" ref={button} aria-expanded={open} aria-controls="site-nav"
      onClick={()=>setOpen(!open)}><Icon name={open?"close":"menu"}/>Menu</button>
    <nav id="site-nav" aria-label="Điều hướng chính" data-open={open || undefined}>
      <ul>
        {items.map(([href,name,here])=><li key={href}>
          <a href={href} aria-current={here?path===href?"page":"true":undefined}>{name}</a></li>)}
        <li><a className="site-start" href={birthForm} onClick={()=>setOpen(false)}>Lập lá số</a></li>
      </ul>
    </nav>
    {accounts && <a className="site-mine" href="/ho-so" aria-current={under(path,"/ho-so")?"page":undefined}>
      <Icon name="user"/>Lá số của tôi</a>}
  </div>;
}
