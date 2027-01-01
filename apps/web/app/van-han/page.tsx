import {PublicShell} from "../public-shell";
import {LuckTool} from "./luck-tool";

export const metadata={title:"Vận hạn theo năm và tháng · Tử Vi AI",description:"Đại vận mười năm, hạn từng năm, từng tháng âm và từng ngày theo lá số Tử Vi."};
export default function Page() {
  return <PublicShell><LuckTool/></PublicShell>;
}
