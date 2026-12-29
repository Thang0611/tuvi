import { relay } from "../../../../lib/gateway";

export function GET(request: Request) {
  return relay(request, "/v1/internal/status");
}
