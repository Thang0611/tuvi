import type {Chart} from "./chart.ts";
import {identityRows,flightText,groupStars,heavenRows,landingText,natalRows,notice,ringLabels,ruleRows,starText,
  type Row} from "./chart-facts.ts";
import type {PeriodView} from "./periods.ts";

export type ExportIdentity = {nickname?: string; birth?: string};
export type ExportOptions = {showName?: boolean; showBirth?: boolean; rings?: boolean; flights?: boolean};
export type ExportLayers = Partial<Pick<PeriodView,"annotations"|"transit"|"hoa"|"year">>;
export const exportFilename = "tu-vi-la-so.png";

/** Everything the exported image and text contain. Entered birth data, the four pillars,
 *  the placement basis and the age identify a person, so they need showBirth. */
export function buildExport(
  chart: Chart,
  options: ExportOptions = {},
  identity: ExportIdentity = {},
  layers: ExportLayers = {},
) {
  const {annotations={},transit={},hoa={},year=null}=layers;
  const heaven:Row[] = [
    ...(options.showName && identity.nickname ? [{label:"Biệt danh", text:identity.nickname}] : []),
    ...(options.showBirth ? [
      ...(identity.birth ? [{label:"Ngày giờ sinh", text:identity.birth}] : []),
      ...identityRows(chart),
      {label:"Tuổi năm xem", text:`${chart.heaven.age} tuổi`},
    ] : []),
    ...heavenRows(chart),
    ...natalRows(chart),
    ...(year ? [{label:"Năm xem", text:`${chart.target_year} · ${year.can_chi}`}] : []),
    ...(year?.hoa.map(item=>({label:`Lưu Hóa ${item.type}`, text:landingText(chart,item)})) ?? []),
    ...ruleRows(chart),
  ];
  return {
    title:`Lá số tử vi · Năm ${chart.target_year}`,
    year:chart.target_year,
    notice:chart.status==="unverified" ? notice : null,
    heaven,
    palaces:chart.palaces.map(palace=>{
      const stars=groupStars(palace);
      const rings=options.rings===false ? [] : (["thai_tue","bac_si"] as const).flatMap(ring=>
        stars[ring].length ? [`${ringLabels[ring]}: ${stars[ring].map(starText).join(", ")}`] : []);
      const marks=palace.markers.filter(marker=>marker!=="Vô chính diệu");
      return {
        id:palace.id,
        name:`${palace.name} · ${palace.stem} ${palace.branch}`,
        head:[
          ...(palace.body?["Cung Thân"]:[]),
          `Đại vận của cung: ${palace.major_period.start_age}–${palace.major_period.end_age} tuổi`,
        ],
        major:stars.major.length ? stars.major.map(starText) : ["Vô chính diệu"],
        good:stars.good.map(starText),
        bad:stars.bad.map(starText),
        rest:[
          ...rings,
          ...(marks.length?[marks.join(" · ")]:[]),
          `Tràng sinh: ${palace.life_stage}`,
          ...(transit[palace.id]??[]).map(star=>`Lưu tinh: ${starText(star)}`),
          ...(hoa[palace.id]??[]).map(item=>`Lưu Hóa ${item.type}: ${item.star}`),
          ...(annotations[palace.id]??[]),
          ...(options.flights ? palace.flights.map(flight=>`Phi hóa: ${flightText(chart,palace,flight)}`) : []),
        ],
      };
    }),
  };
}

export type ExportModel = ReturnType<typeof buildExport>;

export function exportText(model: ExportModel) {
  const list=(label:string,items:string[]) => items.length ? [`${label}: ${items.join(", ")}`] : [];
  return [
    [model.title,...(model.notice?[model.notice]:[])].join("\n"),
    model.heaven.map(row=>`${row.label}: ${row.text}`).join("\n"),
    ...model.palaces.map(palace=>[
      palace.name,
      ...palace.head,
      ...list("Chính tinh",palace.major),
      ...list("Phụ tinh cát",palace.good),
      ...list("Phụ tinh hung",palace.bad),
      ...palace.rest,
    ].join("\n")),
  ].join("\n\n");
}

export async function exportPng(svg: SVGSVGElement): Promise<Blob> {
  const width=svg.viewBox.baseVal.width;
  const height=svg.viewBox.baseVal.height;
  const url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(svg)],{
    type:"image/svg+xml;charset=utf-8",
  }));
  try {
    const image=new Image();
    image.src=url;
    await image.decode();
    const canvas=document.createElement("canvas");
    canvas.width=width*2;
    canvas.height=height*2;
    const context=canvas.getContext("2d");
    if (!context) throw new Error("Canvas unavailable");
    context.drawImage(image,0,0,canvas.width,canvas.height);
    return await new Promise<Blob>((resolve,reject)=>{
      canvas.toBlob(blob=>blob?resolve(blob):reject(new Error("PNG unavailable")),"image/png");
    });
  } finally {
    URL.revokeObjectURL(url);
  }
}
