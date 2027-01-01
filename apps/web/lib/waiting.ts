/** Waiting for the server: when to ask again, and what to say while it does not answer. */

/** Milliseconds until the next question. After twenty of them the pauses grow, and after every failure they double. */
export const nextPause=(first:number,asked:number,missed:number)=>
  Math.min(first*1.1**Math.max(0,asked-20)*2**missed,30000);
/** Asking again changes nothing about these. */
export const isFinal=(status:number)=>[402,403,404].includes(status);
export const retryText=(status:number)=>
  `${status===0?"Mất kết nối":"Máy chủ chưa trả lời được"}, máy đang thử lại.`;
