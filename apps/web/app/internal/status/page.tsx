import { Brand, Sky } from "../../symbols";
import Console from "./console";

export default function StatusPage() {
  return <Console illustration={<div className="illustration"><Sky/><Brand/></div>} />;
}
