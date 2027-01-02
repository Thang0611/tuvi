// Small drawings of what each part looks like. Decorative: the words beside them say it all. No chart or personal data.
const open="#bfe0cf",watch="#f4cfb1",calm="#eceae1",deep="#103e44",gold="#d9b56b";
const cells=[[0,0],[1,0],[2,0],[3,0],[3,1],[3,2],[3,3],[2,3],[1,3],[0,3],[0,2],[0,1]] as const;
const rest={fill:"#c9d3cd",rx:1.5} as const;

function Board({tones,children}:{tones:readonly string[];children?:React.ReactNode}) {
  return <>{cells.map(([x,y],i)=><rect key={i} x={24+x*18.5} y={9+y*18.5} width="17" height="17" rx="2.5" fill={tones[i]}
    stroke="#9db3a9" strokeWidth=".5"/>)}<rect x="42.5" y="27.5" width="35.5" height="35.5" rx="3" fill={deep}/>{children}</>;
}
function Lines({x,y,widths}:{x:number;y:number;widths:readonly number[]}) {
  return <>{widths.map((width,i)=><rect key={i} {...rest} x={x} y={y+i*7} width={width} height="3"/>)}</>;
}

const drawings={
  map:<Board tones={cells.map((_,i)=>i===1?gold:"#fffefa")}>
    <path d="M52 18 60.5 63 88 45" fill="none" stroke="#2b7a5d" strokeWidth="1.2" strokeDasharray="3 2"/>
    <path d="M60 36q.7 8.5 9 9-8.3.5-9 9-.7-8.5-9-9 8.3-.5 9-9" fill="#f3dca8"/>
  </Board>,
  year:<Board tones={[open,calm,watch,calm,open,watch,calm,open,calm,calm,watch,open]}>
    <text x="60.3" y="49.5" textAnchor="middle" fontSize="12" fontWeight="700" fill="#f3dca8">năm</text>
  </Board>,
  pillars:<>{[["#3f8a55","#c4513c"],["#b98336","#3b7bb0"],["#3b7bb0","#b98336"],["#a89a6c","#3f8a55"]].map(([top,foot],i)=><g key={i}>
    <rect x={16+i*23} y="10" width="19" height="25" rx="3" fill={top}/><rect x={16+i*23} y="38" width="19" height="25" rx="3" fill={foot}/></g>)}
    <rect x="16" y="71" width="88" height="5" rx="2.5" fill={calm}/><rect x="16" y="71" width="31" height="5" rx="2.5" fill="#3f8a55"/>
    <rect x="47" y="71" width="26" height="5" fill="#b98336"/></>,
  essay:<><rect x="26" y="7" width="68" height="76" rx="4" fill="#fffefa" stroke="#9db3a9"/><rect x="34" y="16" width="40" height="5" rx="2" fill={deep}/>
    <Lines x={34} y={27} widths={[52,48,52,30]}/><rect x="34" y="57" width="2.5" height="17" fill={gold}/><Lines x={40} y={58} widths={[44,40,28]}/></>,
  chat:<><path d="M18 14a5 5 0 0 1 5-5h54a5 5 0 0 1 5 5v14a5 5 0 0 1-5 5H31l-8 7v-7a5 5 0 0 1-5-5z" fill="#fffefa" stroke="#9db3a9"/>
    <Lines x={26} y={17} widths={[46,30]}/>
    <path d="M38 50a5 5 0 0 1 5-5h54a5 5 0 0 1 5 5v22a5 5 0 0 1-5 5v7l-8-7H43a5 5 0 0 1-5-5z" fill={deep}/>
    {[46,40,24].map((width,i)=><rect key={i} x="46" y={53+i*7} width={width} height="3" rx="1.5" fill={i?"#8fb3ab":"#f3dca8"}/>)}</>,
  report:<><rect x="36" y="5" width="58" height="74" rx="3" fill={calm} stroke="#9db3a9"/><rect x="28" y="11" width="58" height="74" rx="3" fill="#fffefa" stroke="#9db3a9"/>
    <rect x="28" y="11" width="58" height="22" rx="3" fill={deep}/><path d="M57 15q.5 6.5 7 7-6.5.5-7 7-.5-6.5-7-7 6.5-.5 7-7" fill="#f3dca8"/>
    <Lines x={35} y={41} widths={[44,40,44,24]}/></>,
} as const;
export type Drawing=keyof typeof drawings;

export function Art({name}:{name:Drawing}) {
  return <svg className="home-art" viewBox="0 0 120 90" aria-hidden="true">{drawings[name]}</svg>;
}
