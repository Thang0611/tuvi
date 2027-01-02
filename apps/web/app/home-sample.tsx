"use client";

import {useRef,useState} from "react";
import {palaceWords,type PalaceId} from "../lib/chart-map";
import {sample} from "../lib/sample";
import {useStart} from "./birth-start";
import {PalaceBoard} from "./palace-board";
import {Icon} from "./symbols";

/** A made-up chart to press: a question or a palace, and the first thing it says. Nothing is asked of anybody before this. */
export function Sample() {
  const start=useStart();
  const [open,setOpen]=useState<PalaceId>(sample.asked[0]);
  const title=useRef<HTMLHeadingElement>(null);
  const palace=sample.palaces.find(item=>item.id===open)!;
  const pick=(id:PalaceId)=>{
    setOpen(id);
    requestAnimationFrame(()=>title.current?.scrollIntoView({block:"nearest"}));
  };
  return <section className="home-part home-sample" id="bai-mau" aria-labelledby="sample-title">
    <h2 id="sample-title">Bấm thử một câu hỏi</h2>
    <p>Mỗi câu hỏi có một cung trả lời. Đây là lá số của một người không có thật, để bạn xem lời đọc ra sao trước khi nhập ngày sinh.</p>
    <div className="home-asks" role="group" aria-label="Câu hỏi hay gặp">{sample.asked.map(id=><button key={id} type="button"
      aria-pressed={open===id} onClick={()=>pick(id)}>{palaceWords[id].ask}</button>)}</div>
    <div className="home-demo">
      <PalaceBoard cells={sample.palaces} open={open} pick={pick} label="Mười hai cung của lá số mẫu">
        <strong>Lá số mẫu</strong><span>12 cung, 12 mặt của đời sống</span>
      </PalaceBoard>
      <article aria-live="polite" data-sample={open}>
        <p className="home-kicker">Cung {palace.name} · {palaceWords[open].ask}</p>
        <h3 ref={title}>{palace.title}</h3>
        <p>{palace.text}</p>
        <p className="home-scene"><strong>Ví dụ:</strong> {palace.example}</p>
        <p className="home-tip"><strong>Bạn có thể làm:</strong> {palace.tip}</p>
        <a className="primary" {...start?{href:"#birth",onClick:()=>start(open)}:{href:`/?cung=${open}#birth`}}>Xem cung {palace.name} của bạn<Icon name="arrow"/></a>
      </article>
    </div>
  </section>;
}
