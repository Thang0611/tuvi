import {Icon,Sky,type IconName} from "./symbols";
import "./page-head.css";

/** The top of a page: what it is, in one sentence, and on a wide screen what somebody takes away from it. */
export function PageHead({icon,title,children,gives=[],titleRef}:{
  icon:IconName;title:string;children?:React.ReactNode;gives?:readonly string[];titleRef?:React.Ref<HTMLHeadingElement>;
}) {
  return <div className="page-head">
    <div className="page-sky" aria-hidden="true"><Sky/></div>
    <div><h1 ref={titleRef} tabIndex={titleRef?-1:undefined}><Icon name={icon}/>{title}</h1>{children && <p>{children}</p>}</div>
    {gives.length>0 && <ul className="page-gives" aria-label="Bạn sẽ có">{gives.map(item=><li key={item}><Icon name="check"/>{item}</li>)}</ul>}
  </div>;
}
