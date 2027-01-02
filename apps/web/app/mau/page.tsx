import { Sample } from "../home-sample";
import "../home.css";
import { PublicShell } from "../public-shell";
import { PublishedContent } from "../published-content";

export const metadata = {title:"Lá số minh họa · Tử Vi AI"};

export default function ExamplePage() {
  return <PublicShell><PublishedContent slug={null} /><Sample /></PublicShell>;
}
