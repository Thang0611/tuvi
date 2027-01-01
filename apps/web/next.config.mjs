import { resolve } from "node:path";
import process from "node:process";

// Only our own code runs and only our own server is called. Without this, a proxy on the way may add a
// counter that reads the address, and a shared link holds its secret there. Inline scripts are how the
// framework hands over its data. The development server needs more than this.
const own = process.env.NODE_ENV === "production"
  ? "; default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'"
  : "";
const root = resolve(import.meta.dirname, "../..");
export default {
  output: "standalone",
  outputFileTracingRoot: root,
  turbopack: { root },
  poweredByHeader: false,
  devIndicators: false,
  async headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "X-Frame-Options", value: "DENY" },
        { key: "Referrer-Policy", value: "no-referrer" },
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'" + own },
        { key: "X-Robots-Tag", value: "noindex, nofollow" },
      ],
    }];
  },
};
