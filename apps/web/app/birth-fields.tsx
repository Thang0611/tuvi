import type {Sent} from "../lib/birth";

const hours=[["ty_early","Tý sớm (00:00–00:59)"],["suu","Sửu (01:00–02:59)"],["dan","Dần (03:00–04:59)"],["mao","Mão (05:00–06:59)"],
  ["thin","Thìn (07:00–08:59)"],["ti","Tỵ (09:00–10:59)"],["ngo","Ngọ (11:00–12:59)"],["mui","Mùi (13:00–14:59)"],["than","Thân (15:00–16:59)"],
  ["dau","Dậu (17:00–18:59)"],["tuat","Tuất (19:00–20:59)"],["hoi","Hợi (21:00–22:59)"],["ty_late","Tý muộn (23:00–23:59)"]] as const;

/** The birth of one person for the tools. What is typed stays in the page. prefix keeps two people apart. */
export function BirthFields({value,change,prefix="",wrong}:{value:Sent;change:(next:Sent)=>void;prefix?:string;wrong?:string}) {
  const set=(part:Partial<Sent>)=>change({...value,...part});
  const bad=(...names:string[])=>wrong && names.includes(wrong)?true:undefined;
  const number=(key:"day"|"month"|"year",label:string,min:number,max:number,like:string)=><label>{label}
    <input type="number" inputMode="numeric" required min={min} max={max} id={prefix+key} value={value[key]} aria-invalid={bad("date","lunar")} placeholder={like}
      onChange={event=>set({[key]:event.currentTarget.value})}/></label>;
  return <>
    <label>Loại lịch<select value={value.calendar} onChange={event=>set({calendar:event.currentTarget.value as Sent["calendar"],leap:false})}>
      <option value="solar">Dương lịch</option><option value="lunar">Âm lịch</option></select></label>
    {number("day","Ngày sinh",1,31,"DD")}{number("month","Tháng sinh",1,12,"MM")}{number("year","Năm sinh",1900,2100,"YYYY")}
    {value.calendar==="lunar" && <label><input type="checkbox" checked={value.leap} onChange={event=>set({leap:event.currentTarget.checked})}/> Tháng nhuận</label>}
    <label>Giờ sinh<select required value={value.hour} aria-invalid={bad("time")} onChange={event=>set({hour:event.currentTarget.value})}>
      <option value="">Chọn…</option>{hours.map(([key,name])=><option key={key} value={key}>{name}</option>)}</select></label>
    <label>Giới tính<select required value={value.sex} aria-invalid={bad("sex")} onChange={event=>set({sex:event.currentTarget.value as Sent["sex"]})}>
      <option value="">Chọn…</option><option value="female">Nữ</option><option value="male">Nam</option></select></label>
  </>;
}
