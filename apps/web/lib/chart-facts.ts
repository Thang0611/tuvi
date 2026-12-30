// Labels and groupings for facts the API returned. Nothing here places a star or derives a
// chart value: these helpers only sort, name and look up what is already in the response.
import {branchNames,heavenLabels,type Chart,type Flight,type Hoa,type Landing,type Palace,type Star} from "./chart.ts";
import {kinds,pad} from "./preview.ts";

export type Row={label:string;text:string};

export const notice="Bản phát triển: quy tắc an sao chưa được chuyên gia đối chứng. Thấy sai, hãy báo lại kèm ngày giờ sinh.";
// ASCII keys for styling. The Vietnamese names stay the visible text.
export const hoaKeys={"Lộc":"loc","Quyền":"quyen","Khoa":"khoa","Kỵ":"ky"} as const;
export const ringLabels={thai_tue:"Vòng Thái Tuế",bac_si:"Vòng Bác Sĩ"} as const;
export const directions={forward:"Thuận",reverse:"Nghịch"} as const;
const sexes={male:"Nam",female:"Nữ"} as const;
// Named choices of the rule set. An unknown value is shown as sent.
const choices:Record<string,Record<string,string>>={
  tu_hoa:{vn:"Bảng Việt Nam",trung_chau:"Bảng Trung Châu"},
  hoa_linh:{vn:"Theo giới tính và âm dương năm sinh",forward:"Cùng đếm thuận"},
  late_ty:{next_day:"Tính sang ngày hôm sau"},
  leap_month:{same_month:"Theo tháng cùng số"},
};
const choice=(key:string,value:string) => choices[key]?.[value] ?? value;

export function groupStars(palace:Palace) {
  const plain=palace.stars.filter(s=>s.kind==="minor" && !s.ring);
  return {
    major:palace.stars.filter(s=>s.kind==="major"),
    good:plain.filter(s=>s.nature==="good"),
    bad:plain.filter(s=>s.nature==="bad"),
    thai_tue:palace.stars.filter(s=>s.kind==="minor" && s.ring==="thai_tue"),
    bac_si:palace.stars.filter(s=>s.kind==="minor" && s.ring==="bac_si"),
  };
}

/** "Phá Quân (Hãm) · Hóa Lộc". Brightness and transformation only when the API gave them. */
export function starText(star:Pick<Star,"name"|"brightness"> & {hoa?:Hoa|null}) {
  return star.name+(star.brightness?` (${star.brightness})`:"")+(star.hoa?` · Hóa ${star.hoa}`:"");
}

export function palaceName(chart:Chart,id:string) {
  return chart.palaces.find(p=>p.id===id)?.name ?? id;
}

/** "Hóa Lộc → Quan Lộc (Liêm Trinh)", or "Tự Hóa Lộc (Liêm Trinh)" when the palace transforms itself. */
export function flightText(chart:Chart,palace:Palace,flight:Flight) {
  return flight.to===palace.id ? `Tự Hóa ${flight.type} (${flight.star})` :
    `Hóa ${flight.type} → ${palaceName(chart,flight.to)} (${flight.star})`;
}

/** Transformations other palaces fly into this one. */
export function incomingFlights(chart:Chart,id:string) {
  return chart.palaces.flatMap(from=>from.id===id ? [] :
    from.flights.filter(flight=>flight.to===id).map(flight=>({from,flight})));
}

export function landingText(chart:Chart,item:Landing) {
  return `${item.star} (${palaceName(chart,item.palace_id)})`;
}

export function lunarText(lunar:Chart["birth"]["lunar"]) {
  return `${pad(lunar.day)}/${pad(lunar.month)}/${lunar.year}${lunar.is_leap_month?" nhuận":""}`;
}

// What the person typed. The object is free-form in the contract, so read it defensively.
function enteredText(input:Record<string,unknown>) {
  const time=input.time as {kind?:unknown;local?:unknown}|undefined;
  const parts=[
    input.calendar==="lunar"?"Âm lịch":input.calendar==="solar"?"Dương lịch":null,
    typeof time?.local==="string" && /^\d{2}:\d{2}$/.test(time.local)?time.local:null,
  ].filter(Boolean);
  return parts.join(" · ");
}

// Entered birth data, the four pillars and the placement basis identify a person.
// The reader shows them on screen. The export leaves all three out unless asked.
export function birthRows(chart:Chart):Row[] {
  const {birth,basis}=chart;
  const entered=enteredText(birth.input);
  return [
    {label:"Dương lịch",text:birth.solar},
    {label:"Âm lịch",text:lunarText(birth.lunar)},
    {label:"Giờ sinh",text:`${birth.hour_branch} · ${kinds[birth.time_precision]}`},
    {label:"Giới tính",text:sexes[basis.sex]},
    ...(entered?[{label:"Đã nhập",text:entered}]:[]),
  ];
}
export function pillarRows(chart:Chart):Row[] {
  const {year,month,day,hour}=chart.birth.pillars;
  return [{label:"Trụ năm",text:year},{label:"Trụ tháng",text:month},{label:"Trụ ngày",text:day},{label:"Trụ giờ",text:hour}];
}
export function basisRows(chart:Chart):Row[] {
  const {birth,basis}=chart;
  return [
    {label:"An sao theo",text:`Ngày ${basis.day} tháng ${basis.month} năm ${basis.lunar_year} âm lịch · giờ ${branchNames[basis.hour]}`},
    ...birth.notes.map(text=>({label:"Ghi chú",text})),
  ];
}
export function identityRows(chart:Chart):Row[] {
  return [...birthRows(chart),...pillarRows(chart),...basisRows(chart)];
}

export function heavenRows(chart:Chart):Row[] {
  return [
    ...Object.entries(heavenLabels).map(([key,label])=>({label,text:chart.heaven[key as keyof typeof heavenLabels]})),
    {label:"Chiều đại vận",text:directions[chart.heaven.direction]},
  ];
}

export function originRows(chart:Chart):Row[] {
  return [
    {label:"Cung Lai Nhân",text:palaceName(chart,chart.tu_hoa.origin)},
    {label:"Bảng tứ hóa",text:choice("tu_hoa",chart.tu_hoa.table)},
  ];
}
export function natalRows(chart:Chart):Row[] {
  return [
    ...chart.tu_hoa.natal.map(item=>({label:`Hóa ${item.type}`,text:landingText(chart,item)})),
    ...originRows(chart),
  ];
}

export function ruleRows(chart:Chart):Row[] {
  const {options,birth:{conventions}}=chart;
  return [
    {label:"Tùy chọn tứ hóa",text:choice("tu_hoa",options.tu_hoa)},
    {label:"Hỏa Tinh, Linh Tinh",text:choice("hoa_linh",options.hoa_linh)},
    {label:"Múi giờ",text:conventions.zone},
    {label:"Giờ Tý muộn",text:choice("late_ty",conventions.late_ty)},
    {label:"Tháng nhuận",text:choice("leap_month",conventions.leap_month)},
    {label:"Quy tắc",text:chart.rules_version},
    {label:"Lịch",text:chart.calendar_version},
  ];
}
