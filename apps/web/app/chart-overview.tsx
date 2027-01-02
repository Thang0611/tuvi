"use client";

import type {Line} from "../lib/overview";
import "./chart-overview.css";

/** The reader keeps their place: the title takes the focus and the page moves to it. A title in a part that is out of sight
 *  brings that part up first. */
export function goTo(id:string) {
  const title=document.getElementById(id);
  // A part that is first made when it is opened has no title yet. Its name is the first half of the title's.
  const pane=title?title.closest<HTMLElement>("[data-pane][hidden]")?.dataset.pane:id.replace(/-title$/,"");
  const arrive=()=>{
    const there=document.getElementById(id);
    there?.focus({preventScroll:true});
    there?.scrollIntoView();
  };
  if (!pane) return arrive();
  document.querySelector<HTMLElement>(`[data-tab="${pane}"]`)?.click();
  // The part is there once the page has been drawn again.
  requestAnimationFrame(arrive);
}

export function Lines({items}:{items:Line[]}) {
  return <ul>{items.map(item=><li key={item.facts.join()} data-facts={item.facts.join(" ")}>{item.text}</li>)}</ul>;
}
