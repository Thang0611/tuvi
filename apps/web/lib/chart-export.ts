import {heavenLabels,type Chart} from "./chart.ts";

export type ExportIdentity = {nickname?: string; birth?: string};
export const exportFilename = "tu-vi-la-so-mau.png";

export function buildExport(
  chart: Chart,
  options: {showName?: boolean; showBirth?: boolean},
  identity: ExportIdentity = {},
  annotations: Record<string,string[]> = {},
) {
  const heaven = [
    ...(options.showName && identity.nickname ? [{label:"Biệt danh", text:identity.nickname}] : []),
    ...(options.showBirth && identity.birth ? [{label:"Ngày giờ sinh", text:identity.birth}] : []),
    ...(options.showBirth ? [{label:"Tuổi theo mẫu", text:`${chart.heaven.age} tuổi`}] : []),
    ...Object.entries(heavenLabels).map(([key,label])=>({
      label,text:chart.heaven[key as keyof typeof heavenLabels],
    })),
  ];
  return {
    year:chart.target_year,
    heaven,
    palaces:chart.palaces.map(palace=>({
      id:palace.id,
      name:`${palace.branch} · ${palace.name}`,
      entries:[
        ...(palace.body?["Cung Thân"]:[]),
        ...palace.stars.map(star=>`${star.kind==="transit"?"Lưu tinh: ":""}${star.name} (${star.brightness})`),
        ...palace.markers,
        ...(annotations[palace.id]??[]),
      ],
    })),
  };
}

export type ExportModel = ReturnType<typeof buildExport>;

export function exportText(model: ExportModel) {
  return [
    `Lá số mẫu tổng hợp · Năm ${model.year}`,
    ...model.heaven.map(row=>`${row.label}: ${row.text}`),
    ...model.palaces.map(palace=>[palace.name,...palace.entries].join("\n")),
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
