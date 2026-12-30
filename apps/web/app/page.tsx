import { PublicShell } from "./public-shell";
import { BirthForm } from "./birth-form";
import { Sky } from "./symbols";

export const metadata = {title:"Đối chiếu ngày sinh · Tử Vi AI"};

export default function Home() {
  return <PublicShell><BirthForm><div className="arch"><Sky /></div></BirthForm></PublicShell>;
}
