/** The birth of one person as the tools take it. */
export type Sent={calendar:"solar"|"lunar";day:string;month:string;year:string;leap:boolean;hour:string;sex:""|"female"|"male"};
export const emptyBirth:Sent={calendar:"solar",day:"",month:"",year:"",leap:false,hour:"",sex:""};

export function birthBody({calendar,day,month,year,leap,hour,sex}:Sent) {
  const two=(value:string)=>value.trim().padStart(2,"0");
  const shared={zone:"Asia/Ho_Chi_Minh",sex,time:{kind:"branch",branch:hour}};
  return calendar==="solar"
    ?{...shared,calendar,date:`${year.trim().padStart(4,"0")}-${two(month)}-${two(day)}`,is_leap_month:false}
    :{...shared,calendar,lunar:{year:Number(year),month:Number(month),day:Number(day),is_leap_month:leap}};
}
/** 2027-02-06 as 06/02/2027, without a clock or a time zone in between. */
export const plainDate=(iso:string)=>iso.split("-").reverse().join("/");
