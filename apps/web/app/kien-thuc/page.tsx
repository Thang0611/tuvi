import {PublicShell} from "../public-shell";
import {Library} from "./library";

export const metadata={title:"Thư viện kiến thức · Tử Vi AI",description:"Bài đọc ngắn về lá số, các sao, vận hạn và lịch âm."};
export default function Page() {
  return <PublicShell><Library/></PublicShell>;
}
