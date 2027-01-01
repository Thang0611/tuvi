"use client";

import {useCallback} from "react";
import {reportApi,sectionName,type contentGroups} from "../lib/reports";
import {useLoaded} from "./loaded";
import "./report.css";

const nobody=()=>{};
/** board is null where no reports are made. */
export const loadReports=async(profile:string,signal:AbortSignal)=>({board:await reportApi.board(profile,signal)});

/** What is in the file and why the rest is not. */
export function ContentGroups({groups}:{groups:ReturnType<typeof contentGroups>}) {
  return <dl className="report-groups">{groups.map(({key,label,items})=><div key={key} data-report-group={key}>
    <dt>{label}:{"\u00a0"}{items.length}</dt>
    <dd>{items.map(sectionName).join(", ")}</dd>
  </div>)}</dl>;
}

/** On an order that was paid: the chart has a report to offer. Only the API knows whether reports are made here. */
export function ReportHint({profile}:{profile:string}) {
  const load=useCallback((signal:AbortSignal)=>loadReports(profile,signal),[profile]);
  const {data}=useLoaded(load,nobody);
  return data?.board?.available?<p className="shop-small">Kèm theo là một báo cáo PDF, không tính thêm tiền. Bạn làm ở phần Báo cáo PDF
    của lá số.</p>:null;
}
