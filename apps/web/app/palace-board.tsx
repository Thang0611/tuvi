"use client";

import {palaceWords,type PalaceId} from "../lib/chart-map";
import {placeOf} from "../lib/year";
import "./palace-board.css";

export type Cell={id:PalaceId;name:string;branch:string;title:string};

/** The twelve palaces where they stand on a chart, each with what it is about and the first thing it says. children is the middle. */
export function PalaceBoard({cells,open,pick,label,children}:{
  cells:readonly Cell[];open:PalaceId|null;pick:(palace:PalaceId)=>void;label:string;children:React.ReactNode;
}) {
  return <div className="palace-board" role="group" aria-label={label}>
    {cells.map(({id,name,branch,title})=>{
      const place=placeOf(branch);
      return <button key={id} type="button" data-board-palace={id} aria-pressed={open===id}
        style={place?{gridColumn:place[0],gridRow:place[1]}:undefined} onClick={()=>pick(id)}>
        <b>{name}</b><span>{palaceWords[id].about}</span><em>{title}</em>
      </button>;
    })}
    <div className="palace-middle">{children}</div>
  </div>;
}
