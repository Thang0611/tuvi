import type {Shared} from "../lib/shares";
import {day} from "../lib/format";

/** The same view for the owner's preview and for whoever opens the link, so neither differs from the other. */
export function ShareView({shared}:{shared:Shared}) {
  return <div data-share-view="">
    <p><strong>{shared.name??"Không ghi tên"}</strong>{shared.birth_date && <> · sinh ngày {day(shared.birth_date)}</>}</p>
    <ul className="share-palaces">
      {shared.palaces.map(palace=><li key={palace.id}>
        <strong>{palace.name}{palace.body && " (an Thân)"}</strong> <span>{palace.branch}</span>
        <p>{palace.stars.length===0?"Không có chính tinh":
          palace.stars.map(star=>star.brightness?`${star.name} (${star.brightness})`:star.name).join(", ")}</p>
      </li>)}
    </ul>
  </div>;
}
