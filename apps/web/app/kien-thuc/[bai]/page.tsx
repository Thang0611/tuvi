import {notFound} from "next/navigation";
import {articles,findArticle} from "../../../lib/articles";
import {PublicLink,PublicShell} from "../../public-shell";
import "../../tools.css";

type Props={params:Promise<{bai:string}>};
export const dynamicParams=false;
export const generateStaticParams=()=>articles.map(({slug})=>({bai:slug}));
export async function generateMetadata({params}:Props) {
  const found=findArticle((await params).bai);
  return found?{title:found.title+" · Tử Vi AI",description:found.about}:{};
}
export default async function Page({params}:Props) {
  const found=findArticle((await params).bai);
  if (!found) notFound();
  return <PublicShell><article className="tool reading">
    <p><PublicLink href="/kien-thuc">‹ Tất cả bài đọc</PublicLink></p>
    <h1>{found.title}</h1>
    <p className="read-about">{found.about}</p>
    {found.parts.map(part=><section key={part.title}><h2>{part.title}</h2>{part.text.map((text,i)=><p key={i}>{text}</p>)}</section>)}
    <p><PublicLink href={found.tool.href} className="primary">{found.tool.text}</PublicLink></p>
    <h2>Đọc tiếp</h2>
    <ul>{found.near.map(slug=>{const next=findArticle(slug)!; return <li key={slug}><PublicLink href={`/kien-thuc/${slug}`}>{next.title}</PublicLink></li>;})}</ul>
  </article></PublicShell>;
}
