"use client";

import {useCallback,useEffect,useState} from "react";
import {AccountRequestError} from "../lib/accounts";
import {AccountError} from "./account-access";

/** Runs a request and sends an expired code back to the code screen. */
export type Guarded=<T>(request:Promise<T>)=>Promise<T>;

/** Loads on mount and again on demand. The previous data stays visible while loading. */
export function useAdminData<T>(load:(signal:AbortSignal)=>Promise<T>,sessionLost:()=>void) {
  const [data,setData]=useState<T|null>(null);
  const [error,setError]=useState("");
  const [version,setVersion]=useState(0);
  const reload=useCallback(()=>setVersion(value=>value+1),[]);
  useEffect(()=>{
    const controller=new AbortController();
    load(controller.signal).then(value=>{
      if (controller.signal.aborted) return;
      setData(value);
      setError("");
    }).catch(failure=>{
      if (controller.signal.aborted) return;
      if (failure instanceof AccountRequestError && failure.status===401) sessionLost();
      else setError(failure instanceof AccountRequestError?failure.message:"Chưa tải được dữ liệu. Hãy thử lại.");
    });
    return ()=>controller.abort();
  },[load,sessionLost,version]);
  return {data,setData,error,reload};
}

export function LoadState({ready,error,reload}:{ready:boolean;error:string;reload:()=>void}) {
  return <>
    {!ready && !error && <p role="status">Đang tải…</p>}
    {error && <>
      <AccountError message={error}/>
      <button className="plain" type="button" onClick={reload}>Tải lại</button>
    </>}
  </>;
}
