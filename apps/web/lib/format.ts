/** Dates and numbers the way every page of the site writes them. */
const clock=new Intl.DateTimeFormat("vi-VN",{timeZone:"Asia/Ho_Chi_Minh",dateStyle:"short",timeStyle:"short"});
export const when=(value:string)=>Number.isNaN(Date.parse(value))?value:clock.format(new Date(value));
export const today=(now=new Date())=>new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Ho_Chi_Minh"}).format(now);
export const number=(value:number)=>value.toLocaleString("vi-VN");
const calendar=new Intl.DateTimeFormat("vi-VN",{timeZone:"Asia/Ho_Chi_Minh",day:"2-digit",month:"2-digit",year:"numeric"});
export const day=(value:string)=>Number.isNaN(Date.parse(value))?value:calendar.format(new Date(value));
