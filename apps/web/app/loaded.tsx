"use client";

import {useCallback,useEffect,useRef,useState,useSyncExternalStore} from "react";
import {AccountRequestError} from "../lib/accounts";
import {isFinal,nextPause} from "../lib/waiting";
import {keepPlace} from "./account-access";

/** Runs a request and sends an expired code back to the code screen. */
export type Guarded=<T>(request:Promise<T>)=>Promise<T>;
/** A change refused because the page is out of date also brings the page up to date. */
export const refreshing=(guarded:Guarded,refresh:()=>void):Guarded=>request=>guarded(request).catch(failure=>{
  if (failure instanceof AccountRequestError && failure.status===409) refresh();
  throw failure;
});
type Load<T>=(signal:AbortSignal)=>Promise<T>;
type Failure={status:number;message:string};
type State<T>={
  data:T|null;
  /** The load that brought data. */
  source:Load<T>|null;
  /** Why the last answer brought none. */
  failure:Failure|null;
  asked:number;
  missed:number;
  /** The load that was answered last, or null while somebody who asked for a fresh copy waits for it. */
  answered:Load<T>|null;
};

const never=()=>()=>{};
/** False in the page as the server sent it. On a slow phone it is there long before anything answers a key, and the
 *  browser would send a form by itself, to an address that takes none. A send button that is disabled stops that. */
export const useMounted=()=>useSyncExternalStore(never,()=>true,()=>false);

/** For data that only coming back to the page may have made old. */
export const onReturn=()=>0;

/** Loads on mount, when load changes and again on demand. What was there stays visible meanwhile, and current says
 *  whether it still answers the question.
 *
 *  again makes the data follow the server: how many milliseconds until the next question, or 0 when only coming back to
 *  the page calls for one. initial is data that needs no first question. */
export function useLoaded<T>(load:Load<T>,sessionLost:()=>void,again?:(data:T)=>number,initial:T|null=null) {
  const first=initial===null?null:load;
  const [state,setState]=useState<State<T>>({data:initial,source:first,failure:null,asked:0,missed:0,answered:first});
  const [turn,setTurn]=useState(initial===null?1:0);
  const flight=useRef<AbortController|null>(null);

  useEffect(()=>{
    if (!turn) return;
    const controller=new AbortController();
    flight.current=controller;
    const settle=(change:(last:State<T>)=>State<T>)=>{
      flight.current=null;
      setState(change);
    };
    load(controller.signal).then(data=>{
      if (controller.signal.aborted) return;
      settle(({asked})=>({data,source:load,failure:null,asked:asked+1,missed:0,answered:load}));
    }).catch(error=>{
      if (controller.signal.aborted) return;
      const known=error instanceof AccountRequestError;
      if (known && error.status===401) return sessionLost();
      const failure={status:known?error.status:0,message:known?error.message:"Chưa tải được dữ liệu. Hãy thử lại."};
      settle(last=>({...last,failure,asked:last.asked+1,missed:last.missed+1,answered:load}));
    });
    return ()=>controller.abort();
  },[load,sessionLost,turn]);

  const ask=useCallback((change:Partial<State<T>>)=>{
    setState(last=>({...last,asked:0,missed:0,...change}));
    setTurn(value=>value+1);
  },[]);
  /** For somebody who pressed a button and waits. */
  const reload=useCallback(()=>ask({failure:null,answered:null}),[ask]);
  /** For the page itself, which has reason to think the data changed. */
  const refresh=useCallback(()=>ask({}),[ask]);
  /** Newer than any question still on its way. */
  const setData=useCallback((data:T)=>{
    flight.current?.abort();
    flight.current=null;
    setState({data,source:load,failure:null,asked:0,missed:0,answered:load});
  },[load]);

  useEffect(()=>{
    const {data,failure,asked,missed}=state;
    const pause=data!==null && again && !(failure && isFinal(failure.status))?again(data):0;
    if (!pause) return;
    // A question on its way is never cut short by the next one. Nobody looks at a hidden page.
    const timer=setTimeout(()=>{
      if (!flight.current && !document.hidden) setTurn(value=>value+1);
    },nextPause(pause,asked,missed));
    return ()=>clearTimeout(timer);
  },[state,again]);
  const follows=again!==undefined;
  useEffect(()=>{
    if (!follows) return;
    const seen=()=>{
      if (!document.hidden) refresh();
    };
    document.addEventListener("visibilitychange",seen);
    return ()=>document.removeEventListener("visibilitychange",seen);
  },[follows,refresh]);

  const loading=state.answered!==load;
  // What went wrong with an earlier question says nothing about this one.
  const failure=loading?null:state.failure;
  return {data:state.data,current:state.source===load,setData,failure,error:failure?.message??"",loading,reload,refresh};
}

export function Refresh({loading,reload}:{loading:boolean;reload:()=>void}) {
  return <button className="plain" type="button" onClick={reload}>{loading?"Đang tải…":"Làm mới"}</button>;
}

/** Says what a button did. It is on the page before there is anything to say: an announcement area that arrives together
 *  with its text may stay silent. */
export function Notice({text}:{text:string}) {
  return <p role="status" className={text?undefined:"sr"}>{text}</p>;
}

/** Says that something is on its way or did not come. It never takes the focus: the reader may be busy elsewhere. */
export function LoadState({ready,error,loading=!ready,reload}:{
  ready:boolean;error:string;loading?:boolean;reload:()=>void;
}) {
  const place=useRef<(()=>void)|null>(null);
  useEffect(()=>{
    if (!error) place.current?.();
  },[error]);
  return <>
    {loading && !error && <p role="status">Đang tải…</p>}
    {error && <>
      <p role="alert" className="error">{ready && "Chưa cập nhật được, phần dưới là lần tải trước. "}{error}</p>
      <button className="plain" type="button" onClick={()=>{
        place.current=keepPlace();
        reload();
      }}>Tải lại</button>
    </>}
  </>;
}
