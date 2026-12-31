/** Dates and numbers the way every page of the site writes them. */
const clock=new Intl.DateTimeFormat("vi-VN",{timeZone:"Asia/Ho_Chi_Minh",dateStyle:"short",timeStyle:"short"});
export const when=(value:string)=>Number.isNaN(Date.parse(value))?value:clock.format(new Date(value));
export const today=(now=new Date())=>new Intl.DateTimeFormat("en-CA",{timeZone:"Asia/Ho_Chi_Minh"}).format(now);
export const number=(value:number)=>value.toLocaleString("vi-VN");
