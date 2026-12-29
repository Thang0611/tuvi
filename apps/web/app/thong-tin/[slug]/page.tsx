import { notFound } from "next/navigation";
import { isTopic, topics } from "../../../lib/content";
import { PublicShell } from "../../public-shell";
import { PublishedContent } from "../../published-content";

type Props = {params:Promise<{slug:string}>};

export async function generateMetadata({params}:Props) {
  const {slug} = await params;
  return {title:(isTopic(slug) ? topics[slug] : "Không tìm thấy trang") + " · Tử Vi AI"};
}

export default async function Information({params}:Props) {
  const {slug} = await params;
  if (!isTopic(slug)) notFound();
  return <PublicShell><PublishedContent key={slug} slug={slug} /></PublicShell>;
}
