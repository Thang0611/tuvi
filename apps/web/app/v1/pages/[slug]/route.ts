import { relayContent } from "../../../../lib/content";

export async function GET(_request: Request, {params}: {params:Promise<{slug:string}>}) {
  return relayContent((await params).slug);
}
