"use client";

import {useEffect,useRef} from "react";
import {Icon} from "./symbols";

/**
 * A tray over the page for one palace or for the facts of the chart. It is a real dialog: the keyboard stays inside,
 * Escape and the back gesture of Android close it, and the page behind keeps its place.
 * children hold the heading with the ID in title. foot stays in sight while the rest scrolls.
 */
export function ChartSheet({title,closed,foot,children}:{
  title:string;closed:()=>void;foot?:React.ReactNode;children:React.ReactNode;
}) {
  const box=useRef<HTMLDialogElement>(null);
  useEffect(()=>{
    const sheet=box.current!;
    sheet.showModal();
    sheet.querySelector<HTMLElement>("h2")?.focus();
    return ()=>sheet.close();
  },[]);
  // The page behind is out of reach until the tray has closed, so closed comes after that and may move the focus.
  return <dialog ref={box} className="chart-sheet" aria-labelledby={title} onClose={event=>{
    // The browser says so a moment later. By then another tray may stand in this one's place.
    if (event.currentTarget.isConnected && !event.currentTarget.open) closed();
  }}
    onClick={event=>{if (event.target===box.current) box.current.close();}}>
    <div className="sheet-body">
      <button type="button" className="plain sheet-close" data-close-detail="" onClick={()=>box.current?.close()}>
        <Icon name="close"/>Đóng</button>
      {children}
    </div>
    {foot && <div className="sheet-foot">{foot}</div>}
  </dialog>;
}
