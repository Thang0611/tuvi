"use client";

import {useEffect,useRef} from "react";
import "./chat.css";

/** People who listen. The numbers and the hours are written down here and nowhere else. */
const emergency=<a href="tel:115">115</a>;
const hotline={name:"Ngày Mai",call:<a href="tel:0963061414">096 306 1414</a>,
  hours:"13:00 đến 20:30, thứ Tư đến Chủ nhật"};

/** One quiet line for wherever somebody may have asked for help and no machine noticed. Most readers did not, so it
 *  says "if" and is never announced. */
export function Listeners({className}:{className?:string}) {
  return <p className={className} data-listeners="">Nếu bạn đang thấy quá sức: gọi {emergency} khi có nguy hiểm, hoặc đường
    dây {hotline.name} {hotline.call} ({hotline.hours}).</p>;
}

/** For somebody who may be in danger, or who only wrote something that reads like it. So it says "if", gives no advice
 *  from a machine, and names people who listen. lead: why nobody here answers now. No list, because style.css lays out
 *  every li as a row of columns, which would tear these sentences apart. */
export function Help({as:Title="h3",lead,focus=false,children}:{
  as?:"h3"|"h5";lead:string;focus?:boolean;children?:React.ReactNode;
}) {
  const title=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    // Whoever is already writing something else keeps the box.
    if (focus && document.activeElement?.tagName!=="TEXTAREA") title.current?.focus();
  },[focus]);
  return <div className="chat-help" data-chat-help="">
    <Title tabIndex={-1} ref={title}>Có người sẵn sàng nghe bạn</Title>
    <p>{lead} Nếu bạn đang thấy quá sức hay có ý nghĩ làm đau mình, xin đừng ở một mình với nó.</p>
    <p>Nếu đang có nguy hiểm, hãy gọi ngay {emergency}.</p>
    <p>Đường dây nóng {hotline.name} {hotline.call} nghe máy từ {hotline.hours}.</p>
    <p>Nói với một người bạn tin cậy cũng giúp được nhiều. Bạn có thể nhờ họ ở cạnh lúc này.</p>
    {children}
  </div>;
}
