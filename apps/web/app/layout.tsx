import type { Metadata } from "next";
import "./style.css";

export const metadata: Metadata = {
  title: "Trạng thái hệ thống · Tử Vi AI",
  robots: { index: false, follow: false },
};

export default function Layout({ children }: { children: React.ReactNode }) {
  return <html lang="vi"><body>{children}</body></html>;
}
